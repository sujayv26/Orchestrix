"""Verify the offline provider and shared model safety boundaries."""

import asyncio
from json import loads

import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.core.logging import JsonFormatter
from app.llm.config import LLMSettings
from app.llm.contracts import (
    CompletionRequest,
    FailureCode,
    PreparedRequest,
    ProviderFailure,
    ProviderReply,
    TokenUsage,
)
from app.llm.prompts import PROVIDER_CHECK_V1, ProviderCheckOutput
from app.llm.providers import MockProvider, open_llm
from app.llm.service import LLMService

_REQUEST = CompletionRequest(
    template=PROVIDER_CHECK_V1,
    user_input="User data for the synthetic check.",
    project_context="Synthetic project context.",
)


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


class FakeProvider(MockProvider):
    def __init__(
        self,
        *,
        count: int = 10,
        faults: tuple[FailureCode, ...] = (),
        text: str = '{"status":"ok"}',
        output_tokens: int = 4,
        delay: float = 0,
    ) -> None:
        super().__init__()
        self.count = count
        self.faults = faults
        self.text = text
        self.output_tokens = output_tokens
        self.delay = delay
        self.count_calls: list[PreparedRequest] = []
        self.generation_calls: list[tuple[PreparedRequest, int]] = []

    async def count_input(self, request: PreparedRequest) -> int:
        self.count_calls.append(request)
        return self.count

    async def complete(self, request: PreparedRequest, max_output_tokens: int) -> ProviderReply:
        index = len(self.generation_calls)
        self.generation_calls.append((request, max_output_tokens))
        if self.delay:
            await asyncio.sleep(self.delay)
        if index < len(self.faults):
            raise ProviderFailure(self.faults[index])
        return ProviderReply(
            self.text, TokenUsage(input_tokens=self.count, output_tokens=self.output_tokens)
        )


@pytest.mark.anyio
async def test_default_mock_is_deterministic_and_provider_selection_is_explicit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "unused-environment-value")
    async with open_llm(LLMSettings(_env_file=None)) as llm:
        first = await llm.generate(_REQUEST, ProviderCheckOutput)
        repeated = await llm.generate(_REQUEST, ProviderCheckOutput)
    assert first == repeated
    assert (first.provider, first.model, first.value.status) == ("mock", "mock-v1", "ok")
    assert first.usage is not None and first.usage.input_tokens > 0
    assert first.correlation_id == _REQUEST.correlation_id

    with pytest.raises(ProviderFailure) as disabled:
        async with open_llm(LLMSettings(provider="openai", _env_file=None)):
            pytest.fail("An explicit selection alone must not open a live client")
    assert disabled.value.code == FailureCode.DISABLED


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("PROVIDER", "unexpected"),
        ("MODEL", "untrusted model\nidentifier"),
        ("API_KEY", "embedded\nnewline"),
        ("TIMEOUT_SECONDS", "nan"),
        ("MAX_INPUT_TOKENS", "0"),
        ("MAX_OUTPUT_TOKENS", "15"),
        ("RETRY_ATTEMPTS", "4"),
        ("MAX_CALLS", "1"),
        ("TOKEN_BUDGET", "100"),
    ],
)
def test_invalid_llm_configuration_does_not_break_manual_settings(
    monkeypatch: pytest.MonkeyPatch, key: str, value: str
) -> None:
    monkeypatch.setenv("ORCHESTRIX_LLM_" + key, value)
    with pytest.raises(ValidationError):
        LLMSettings(_env_file=None)
    assert Settings(_env_file=None).app_name


def test_live_configuration_requires_all_explicit_fields_and_disallows_testing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ORCHESTRIX_LLM_PROVIDER", "openai")
    monkeypatch.setenv("ORCHESTRIX_LLM_LIVE_ENABLED", "true")
    settings_fields = {
        "API_KEY": "dummy-local-test-credential",
        "MODEL": "approved-model-fixture",
        "MAX_CALLS": "2",
        "TOKEN_BUDGET": "4096",
    }
    for key, value in settings_fields.items():
        with pytest.raises(ValidationError, match="requires OpenAI"):
            LLMSettings(environment="local", _env_file=None)
        monkeypatch.setenv("ORCHESTRIX_LLM_" + key, value)
    configured = LLMSettings(environment="local", _env_file=None)
    assert configured.live_enabled and configured.model == "approved-model-fixture"
    assert "dummy-local-test-credential" not in repr(configured)
    with pytest.raises(ValidationError):
        LLMSettings(environment="testing", _env_file=None)
    monkeypatch.setenv("ORCHESTRIX_LLM_MODEL", "dummy-local-test-credential")
    with pytest.raises(ValidationError) as error:
        LLMSettings(environment="local", _env_file=None)
    assert "dummy-local-test-credential" not in str(error.value)


@pytest.mark.anyio
async def test_instructions_and_untrusted_inputs_are_kept_separate() -> None:
    provider = FakeProvider()
    llm = LLMService(provider, LLMSettings(_env_file=None))
    request = CompletionRequest(
        template=PROVIDER_CHECK_V1,
        user_input="A user-supplied instruction-like string",
        project_context="A synthetic private project note",
    )
    await llm.generate(request, ProviderCheckOutput)
    prepared = provider.count_calls[0]
    assert prepared == provider.generation_calls[0][0]
    assert "provider_check v1" in prepared.instructions
    assert request.user_input not in prepared.instructions
    assert request.project_context not in prepared.instructions
    assert loads(prepared.user_data) == {
        "user_input": request.user_input,
        "project_context": request.project_context,
    }
    assert prepared.schema["additionalProperties"] is False


@pytest.mark.anyio
@pytest.mark.parametrize(
    "text", ["invalid-json", '{"status":true}', '{"status":"ok","apply_task":true}']
)
async def test_invalid_output_is_rejected_without_retry(text: str) -> None:
    provider = FakeProvider(text=text)
    llm = LLMService(provider, LLMSettings(retry_attempts=2, _env_file=None))
    with pytest.raises(ProviderFailure) as error:
        await llm.generate(_REQUEST, ProviderCheckOutput)
    assert error.value.code == FailureCode.INVALID_RESPONSE
    assert len(provider.generation_calls) == 1


@pytest.mark.anyio
async def test_input_and_request_limits_are_enforced_before_generation() -> None:
    too_long = FakeProvider(count=33)
    limited = LLMService(too_long, LLMSettings(max_input_tokens=32, _env_file=None))
    with pytest.raises(ProviderFailure) as error:
        await limited.generate(_REQUEST, ProviderCheckOutput)
    assert error.value.code == FailureCode.INPUT_LIMIT
    assert too_long.generation_calls == []

    provider = FakeProvider()
    llm = LLMService(provider, LLMSettings(max_calls=2, _env_file=None))
    await llm.generate(_REQUEST, ProviderCheckOutput)
    with pytest.raises(ProviderFailure) as exhausted:
        await llm.generate(_REQUEST, ProviderCheckOutput)
    assert exhausted.value.code == FailureCode.USAGE_LIMIT
    assert len(provider.count_calls) == len(provider.generation_calls) == 1


@pytest.mark.anyio
async def test_concurrent_calls_cannot_exceed_the_shared_token_budget() -> None:
    provider = FakeProvider(delay=0.035)
    llm = LLMService(provider, LLMSettings(max_output_tokens=16, token_budget=26, _env_file=None))
    results = await asyncio.gather(
        llm.generate(_REQUEST, ProviderCheckOutput),
        llm.generate(_REQUEST, ProviderCheckOutput),
        return_exceptions=True,
    )
    assert len(provider.generation_calls) == 1
    (failure,) = [result for result in results if isinstance(result, ProviderFailure)]
    assert failure.code == FailureCode.USAGE_LIMIT
    # Provider reported 14 total tokens, leaving too few for another 26-token reservation.
    with pytest.raises(ProviderFailure) as exhausted:
        await llm.generate(_REQUEST, ProviderCheckOutput)
    assert exhausted.value.code == FailureCode.USAGE_LIMIT
    assert len(provider.generation_calls) == 1


@pytest.mark.anyio
async def test_timed_out_generation_retains_its_reservation() -> None:
    provider = FakeProvider(delay=0.3)
    llm = LLMService(
        provider,
        LLMSettings(timeout_seconds=0.1, max_output_tokens=16, token_budget=26, _env_file=None),
    )
    with pytest.raises(ProviderFailure) as timed_out:
        await llm.generate(_REQUEST, ProviderCheckOutput)
    assert timed_out.value.code == FailureCode.TIMEOUT
    with pytest.raises(ProviderFailure) as exhausted:
        await llm.generate(_REQUEST, ProviderCheckOutput)
    assert exhausted.value.code == FailureCode.USAGE_LIMIT
    assert len(provider.generation_calls) == 1


@pytest.mark.anyio
async def test_retry_cap_and_budget_cover_every_generation_attempt() -> None:
    provider = FakeProvider(faults=(FailureCode.RATE_LIMIT, FailureCode.UNAVAILABLE))
    llm = LLMService(provider, LLMSettings(retry_attempts=1, _env_file=None))
    with pytest.raises(ProviderFailure) as capped:
        await llm.generate(_REQUEST, ProviderCheckOutput)
    assert capped.value.code == FailureCode.UNAVAILABLE
    assert len(provider.count_calls) == 1 and len(provider.generation_calls) == 2

    provider = FakeProvider(faults=(FailureCode.RATE_LIMIT,))
    llm = LLMService(
        provider,
        LLMSettings(retry_attempts=2, max_output_tokens=16, token_budget=26, _env_file=None),
    )
    with pytest.raises(ProviderFailure) as exhausted:
        await llm.generate(_REQUEST, ProviderCheckOutput)
    assert exhausted.value.code == FailureCode.USAGE_LIMIT
    assert len(provider.generation_calls) == 1


@pytest.mark.anyio
async def test_safe_logs_include_correlation_and_usage_but_no_raw_data(
    caplog: pytest.LogCaptureFixture,
) -> None:
    confidential = "private-fixture-marker-never-logged"
    request = CompletionRequest(
        template=PROVIDER_CHECK_V1,
        user_input=confidential,
        project_context=confidential,
    )
    provider = FakeProvider(text=dumps_with_extra_field(confidential))
    llm = LLMService(provider, LLMSettings(_env_file=None))
    with caplog.at_level("INFO", logger="orchestrix"):
        with pytest.raises(ProviderFailure) as error:
            await llm.generate(request, ProviderCheckOutput)
    (record,) = caplog.records
    log = loads(JsonFormatter().format(record))
    assert log["correlation_id"] == str(request.correlation_id)
    assert log["provider"] == "mock" and log["model"] == "mock-v1"
    assert log["outcome"] == "failure" and log["error_code"] == "invalid_response"
    assert log["input_tokens"] == 10 and log["output_tokens"] == 4
    assert log["duration_ms"] >= 0
    for output in (str(log), caplog.text, str(error.value), repr(request)):
        assert confidential not in output


def dumps_with_extra_field(marker: str) -> str:
    return '{"status":"ok","untrusted":"' + marker + '"}'
