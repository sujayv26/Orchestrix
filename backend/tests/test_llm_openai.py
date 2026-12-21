"""Test the pinned OpenAI SDK through an HTTPX2 mock transport."""

from collections.abc import Callable
from json import loads
from typing import Any

import httpx2
import pytest
from openai import DefaultAsyncHttpx2Client
from pydantic import SecretStr

from app.core.logging import JsonFormatter
from app.llm import openai_provider
from app.llm.config import LLMSettings
from app.llm.contracts import CompletionRequest, FailureCode, ProviderFailure
from app.llm.prompts import PROVIDER_CHECK_V1, ProviderCheckOutput
from app.llm.providers import open_llm

_CREDENTIAL = "synthetic-wire-fixture-no-real-key"
_MODEL = "approved-model-fixture"
_REQUEST = CompletionRequest(
    template=PROVIDER_CHECK_V1,
    user_input="Synthetic user input.",
    project_context="Synthetic confidential project marker.",
)
_COUNT_PATH = "/v1/responses/input_tokens"
_CREATE_PATH = "/v1/responses"


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


def _live_settings(
    *,
    live_enabled: bool = True,
    max_calls: int = 4,
    token_budget: int = 1024,
    max_input_tokens: int = 2048,
    retry_attempts: int = 0,
) -> LLMSettings:
    return LLMSettings(
        _env_file=None,
        environment="local",
        provider="openai",
        live_enabled=live_enabled,
        api_key=SecretStr(_CREDENTIAL),
        model=_MODEL,
        max_calls=max_calls,
        token_budget=token_budget,
        max_input_tokens=max_input_tokens,
        max_output_tokens=64,
        retry_attempts=retry_attempts,
    )


def _set_transport(
    monkeypatch: pytest.MonkeyPatch, handler: Callable[[httpx2.Request], httpx2.Response]
) -> None:
    def client(*, timeout: float, trust_env: bool, follow_redirects: bool) -> httpx2.AsyncClient:
        assert 0.1 <= timeout <= 120
        assert not trust_env and not follow_redirects
        return DefaultAsyncHttpx2Client(
            timeout=timeout,
            trust_env=trust_env,
            follow_redirects=follow_redirects,
            transport=httpx2.MockTransport(handler),
        )

    monkeypatch.setattr(openai_provider, "DefaultAsyncHttpx2Client", client)


def _count(tokens: int = 120) -> httpx2.Response:
    return httpx2.Response(200, json={"object": "response.input_tokens", "input_tokens": tokens})


def _output_text(text: str = '{"status":"ok"}') -> dict[str, Any]:
    return {"type": "output_text", "text": text, "annotations": []}


def _message(*parts: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": "msg_synthetic",
        "type": "message",
        "role": "assistant",
        "status": "completed",
        "content": list(parts),
    }


def _response(**overrides: Any) -> httpx2.Response:
    payload = {
        "id": "resp_synthetic",
        "object": "response",
        "created_at": 0,
        "model": _MODEL,
        "status": "completed",
        "error": None,
        "incomplete_details": None,
        "tools": [],
        "tool_choice": "none",
        "parallel_tool_calls": False,
        "output": [_message(_output_text())],
        "usage": {
            "input_tokens": 120,
            "input_tokens_details": {"cached_tokens": 0},
            "output_tokens": 11,
            "output_tokens_details": {"reasoning_tokens": 0},
            "total_tokens": 131,
        },
    }
    return httpx2.Response(200, json=payload | overrides)


@pytest.mark.anyio
async def test_opted_in_sdk_counts_and_generates_the_same_structured_request(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sent: list[tuple[str, dict[str, Any]]] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        assert request.method == "POST" and request.url.host == "api.openai.com"
        assert request.headers["Authorization"] == "Bearer " + _CREDENTIAL
        sent.append((request.url.path, loads(request.content)))
        return _count() if request.url.path == _COUNT_PATH else _response()

    _set_transport(monkeypatch, handler)
    monkeypatch.setenv("OPENAI_BASE_URL", "https://unapproved.example/v1")
    async with open_llm(_live_settings(), allow_live=True) as llm:
        result = await llm.generate(_REQUEST, ProviderCheckOutput)

    assert (result.provider, result.model, result.value.status) == ("openai", _MODEL, "ok")
    assert result.correlation_id == _REQUEST.correlation_id
    assert result.usage is not None and result.usage.total_tokens == 131
    assert [path for path, _ in sent] == [_COUNT_PATH, _CREATE_PATH]
    metering, completion = [body for _, body in sent]
    for field in ("model", "instructions", "input", "text", "tools", "tool_choice"):
        assert metering[field] == completion[field]
    assert completion["tools"] == [] and completion["tool_choice"] == "none"
    assert completion["store"] is False and completion["truncation"] == "disabled"
    assert completion["max_output_tokens"] == 64 and "max_output_tokens" not in metering
    assert completion["text"]["format"] == {
        "type": "json_schema",
        "name": "ProviderCheckOutput",
        "schema": ProviderCheckOutput.model_json_schema(),
        "strict": True,
    }
    assert loads(completion["input"]) == {
        "user_input": _REQUEST.user_input,
        "project_context": _REQUEST.project_context,
    }


@pytest.mark.anyio
async def test_live_gate_never_constructs_a_client_without_both_opt_ins(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def forbidden(*_args: object, **_kwargs: object) -> Any:
        pytest.fail("The OpenAI SDK client must not be constructed")

    monkeypatch.setattr(openai_provider, "create_openai_client", forbidden)
    for settings, flag in (
        (_live_settings(), False),
        (_live_settings(live_enabled=False), True),
        (_live_settings().model_copy(update={"environment": "testing"}), True),
        (_live_settings().model_copy(update={"token_budget": None}), True),
        (LLMSettings(_env_file=None), True),
    ):
        with pytest.raises(ProviderFailure) as error:
            async with open_llm(settings, allow_live=flag):
                pytest.fail("Expected the live gate to deny access")
        assert error.value.code == FailureCode.DISABLED


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("overrides", "code"),
    [
        (
            {"status": "incomplete", "incomplete_details": {"reason": "max_output_tokens"}},
            FailureCode.INCOMPLETE,
        ),
        (
            {"output": [_message({"type": "refusal", "refusal": "synthetic refusal"})]},
            FailureCode.REFUSAL,
        ),
        ({"output": [_message(_output_text("not structured"))]}, FailureCode.INVALID_RESPONSE),
        (
            {"output": [_message(_output_text('{"status":"ok","approve":true}'))]},
            FailureCode.INVALID_RESPONSE,
        ),
        ({"output": []}, FailureCode.INVALID_RESPONSE),
        (
            {"output": [{"type": "function_call", "name": "apply", "arguments": "{}"}]},
            FailureCode.INVALID_RESPONSE,
        ),
        ({"output": [_message({"type": "output_text"})]}, FailureCode.INVALID_RESPONSE),
        ({"usage": {"input_tokens": 120}}, FailureCode.INVALID_RESPONSE),
        ({"status": None}, FailureCode.INVALID_RESPONSE),
        (
            {"status": "failed", "error": {"code": "server_error", "message": "synthetic outage"}},
            FailureCode.UNAVAILABLE,
        ),
    ],
)
async def test_invalid_incomplete_refused_and_failed_responses_are_normalized(
    monkeypatch: pytest.MonkeyPatch, overrides: dict[str, Any], code: FailureCode
) -> None:
    _set_transport(
        monkeypatch,
        lambda request: _count() if request.url.path == _COUNT_PATH else _response(**overrides),
    )
    async with open_llm(_live_settings(), allow_live=True) as llm:
        with pytest.raises(ProviderFailure) as error:
            await llm.generate(_REQUEST, ProviderCheckOutput)
    assert error.value.code == code
    assert str(error.value) == code.value


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("status", "kind", "failure"),
    [
        (401, "invalid_api_key", FailureCode.AUTHENTICATION),
        (403, "permission_denied", FailureCode.AUTHENTICATION),
        (408, "timeout", FailureCode.TIMEOUT),
        (429, "rate_limit_exceeded", FailureCode.RATE_LIMIT),
        (429, "insufficient_quota", FailureCode.REQUEST_REJECTED),
        (503, "server_error", FailureCode.UNAVAILABLE),
        (400, "context_length_exceeded", FailureCode.INPUT_LIMIT),
    ],
)
async def test_sdk_error_classes_are_safe_and_do_not_retry_by_default(
    monkeypatch: pytest.MonkeyPatch, status: int, kind: str, failure: FailureCode
) -> None:
    paths: list[str] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        paths.append(request.url.path)
        if request.url.path == _COUNT_PATH:
            return _count()
        return httpx2.Response(status, json={"error": {"code": kind, "message": _CREDENTIAL}})

    _set_transport(monkeypatch, handler)
    async with open_llm(_live_settings(), allow_live=True) as llm:
        with pytest.raises(ProviderFailure) as error:
            await llm.generate(_REQUEST, ProviderCheckOutput)
    assert error.value.code == failure and _CREDENTIAL not in str(error.value)
    assert paths == [_COUNT_PATH, _CREATE_PATH]


@pytest.mark.anyio
async def test_sdk_timeout_and_recognized_retry_share_the_call_cap(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    paths: list[str] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        paths.append(request.url.path)
        if request.url.path == _COUNT_PATH:
            return _count()
        if len(paths) == 2:
            raise httpx2.ReadTimeout("arbitrary confidential transport detail", request=request)
        return _response()

    _set_transport(monkeypatch, handler)
    async with open_llm(_live_settings(retry_attempts=1, max_calls=3), allow_live=True) as llm:
        result = await llm.generate(_REQUEST, ProviderCheckOutput)
        assert result.value.status == "ok"
        with pytest.raises(ProviderFailure) as exhausted:
            await llm.generate(_REQUEST, ProviderCheckOutput)
    assert exhausted.value.code == FailureCode.USAGE_LIMIT
    assert paths == [_COUNT_PATH, _CREATE_PATH, _CREATE_PATH]


@pytest.mark.anyio
async def test_count_preflight_blocks_generation_and_configured_request_budget(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    paths: list[str] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        paths.append(request.url.path)
        assert request.url.path == _COUNT_PATH, "Generation must not reach the transport"
        return _count(300)

    _set_transport(monkeypatch, handler)
    for settings, code in (
        (_live_settings(max_input_tokens=299), FailureCode.INPUT_LIMIT),
        (_live_settings(token_budget=363), FailureCode.USAGE_LIMIT),
    ):
        async with open_llm(settings, allow_live=True) as llm:
            with pytest.raises(ProviderFailure) as error:
                await llm.generate(_REQUEST, ProviderCheckOutput)
        assert error.value.code == code
    assert paths == [_COUNT_PATH, _COUNT_PATH]


@pytest.mark.anyio
async def test_live_adapter_logs_redact_input_key_and_raw_refusal(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    raw_refusal = "sensitive-provider-refusal-marker"
    _set_transport(
        monkeypatch,
        lambda request: (
            _count()
            if request.url.path == _COUNT_PATH
            else _response(output=[_message({"type": "refusal", "refusal": raw_refusal})])
        ),
    )
    for namespace in ("openai", "httpx2", "httpcore2"):
        caplog.set_level("DEBUG", logger=namespace)
    with caplog.at_level("INFO", logger="orchestrix"):
        async with open_llm(_live_settings(), allow_live=True) as llm:
            with pytest.raises(ProviderFailure):
                await llm.generate(_REQUEST, ProviderCheckOutput)
    (entry,) = caplog.records
    log = loads(JsonFormatter().format(entry))
    assert log["error_code"] == "provider_refusal" and log["outcome"] == "failure"
    assert log["provider"] == "openai" and log["model"] == _MODEL
    assert log["correlation_id"] == str(_REQUEST.correlation_id)
    assert log["input_tokens"] == 120 and log["output_tokens"] == 11
    for secret in (_CREDENTIAL, _REQUEST.project_context, raw_refusal):
        assert secret not in caplog.text and secret not in str(log)
