"""OpenAI Responses API adapter. SDK types stay inside this module."""

import logging
from collections.abc import Awaitable
from typing import Literal, TypeVar

from openai import (
    APIConnectionError,
    APIError,
    APIResponseValidationError,
    APIStatusError,
    APITimeoutError,
    AsyncOpenAI,
    DefaultAsyncHttpx2Client,
)
from openai.types.responses import (
    InputTokenCountResponse,
    Response,
    ResponseError,
    ResponseFormatTextJSONSchemaConfigParam,
    ResponseOutputMessage,
    ResponseOutputRefusal,
    ResponseOutputText,
    ResponseReasoningItem,
    ResponseUsage,
)
from pydantic import SecretStr, ValidationError

from app.llm.contracts import (
    FailureCode,
    PreparedRequest,
    ProviderFailure,
    ProviderReply,
    TokenUsage,
)

_ResponseT = TypeVar("_ResponseT")


def create_openai_client(api_key: SecretStr, timeout_seconds: float) -> AsyncOpenAI:
    """Use the official endpoint and keep SDK wire diagnostics out of application logs."""
    for namespace in ("openai", "httpx2", "httpcore2"):
        logging.getLogger(namespace).setLevel(logging.CRITICAL + 1)
    return AsyncOpenAI(
        api_key=api_key.get_secret_value(),
        base_url="https://api.openai.com/v1",
        max_retries=0,
        timeout=timeout_seconds,
        http_client=DefaultAsyncHttpx2Client(
            timeout=timeout_seconds, trust_env=False, follow_redirects=False
        ),
    )


def _format(request: PreparedRequest) -> ResponseFormatTextJSONSchemaConfigParam:
    return {
        "type": "json_schema",
        "name": request.schema_name,
        "schema": request.schema,
        "strict": True,
    }


def _status_error(error: APIStatusError) -> FailureCode:
    if error.status_code in (401, 403):
        return FailureCode.AUTHENTICATION
    if error.status_code == 408:
        return FailureCode.TIMEOUT
    if error.status_code == 429 and error.code != "insufficient_quota":
        return FailureCode.RATE_LIMIT
    if error.status_code >= 500:
        return FailureCode.UNAVAILABLE
    if error.code == "context_length_exceeded":
        return FailureCode.INPUT_LIMIT
    return FailureCode.REQUEST_REJECTED


async def _send(operation: Awaitable[_ResponseT]) -> _ResponseT:
    try:
        return await operation
    except APITimeoutError:
        raise ProviderFailure(FailureCode.TIMEOUT) from None
    except APIConnectionError:
        raise ProviderFailure(FailureCode.UNAVAILABLE) from None
    except APIStatusError as error:
        raise ProviderFailure(_status_error(error)) from None
    except (APIResponseValidationError, ValidationError, ValueError):
        raise ProviderFailure(FailureCode.INVALID_RESPONSE) from None
    except APIError:
        raise ProviderFailure(FailureCode.REQUEST_REJECTED) from None


def _usage(value: ResponseUsage | None) -> TokenUsage | None:
    if value is None:
        return None
    if not isinstance(value, ResponseUsage):
        raise ProviderFailure(FailureCode.INVALID_RESPONSE)
    try:
        usage = TokenUsage.model_validate(
            {
                "input_tokens": getattr(value, "input_tokens", None),
                "output_tokens": getattr(value, "output_tokens", None),
            }
        )
    except ValidationError:
        raise ProviderFailure(FailureCode.INVALID_RESPONSE) from None
    total = getattr(value, "total_tokens", None)
    if type(total) is not int or total != usage.total_tokens:
        raise ProviderFailure(FailureCode.INVALID_RESPONSE)
    return usage


def _payload(response: Response) -> ProviderReply:
    if not isinstance(response, Response):
        raise ProviderFailure(FailureCode.INVALID_RESPONSE)
    usage = _usage(response.usage)
    if response.status == "failed" and isinstance(response.error, ResponseError):
        categories = {
            "server_error": FailureCode.UNAVAILABLE,
            "rate_limit_exceeded": FailureCode.RATE_LIMIT,
        }
        error_code = getattr(response.error, "code", None)
        code = categories.get(error_code) if isinstance(error_code, str) else None
        raise ProviderFailure(code or FailureCode.REQUEST_REJECTED, usage=usage)
    if response.status in ("queued", "in_progress", "incomplete", "cancelled"):
        raise ProviderFailure(FailureCode.INCOMPLETE, usage=usage)
    output = getattr(response, "output", None)
    if response.status != "completed" or response.error is not None or not isinstance(output, list):
        raise ProviderFailure(FailureCode.INVALID_RESPONSE, usage=usage)

    texts: list[str] = []
    for item in output:
        if isinstance(item, ResponseReasoningItem):
            continue
        if (
            not isinstance(item, ResponseOutputMessage)
            or getattr(item, "role", None) != "assistant"
        ):
            raise ProviderFailure(FailureCode.INVALID_RESPONSE, usage=usage)
        if getattr(item, "status", None) != "completed":
            raise ProviderFailure(FailureCode.INCOMPLETE, usage=usage)
        content = getattr(item, "content", None)
        if not isinstance(content, list):
            raise ProviderFailure(FailureCode.INVALID_RESPONSE, usage=usage)
        for part in content:
            if isinstance(part, ResponseOutputRefusal):
                raise ProviderFailure(FailureCode.REFUSAL, usage=usage)
            if not isinstance(part, ResponseOutputText):
                raise ProviderFailure(FailureCode.INVALID_RESPONSE, usage=usage)
            text = getattr(part, "text", None)
            if not isinstance(text, str):
                raise ProviderFailure(FailureCode.INVALID_RESPONSE, usage=usage)
            texts.append(text)
    if len(texts) != 1 or not texts[0].strip():
        raise ProviderFailure(FailureCode.INVALID_RESPONSE, usage=usage)
    return ProviderReply(texts[0], usage)


class OpenAIProvider:
    """Use the same instructions, data and response schema for count and generation."""

    name: Literal["openai"] = "openai"

    def __init__(self, client: AsyncOpenAI, model: str) -> None:
        self._client = client
        self.model = model

    async def count_input(self, request: PreparedRequest) -> int:
        count = await _send(
            self._client.responses.input_tokens.count(
                model=self.model,
                instructions=request.instructions,
                input=request.user_data,
                text={"format": _format(request)},
                tools=[],
                tool_choice="none",
            )
        )
        if not isinstance(count, InputTokenCountResponse):
            raise ProviderFailure(FailureCode.INVALID_RESPONSE)
        input_tokens = getattr(count, "input_tokens", None)
        if type(input_tokens) is not int:
            raise ProviderFailure(FailureCode.INVALID_RESPONSE)
        return input_tokens

    async def complete(self, request: PreparedRequest, max_output_tokens: int) -> ProviderReply:
        response = await _send(
            self._client.responses.create(
                model=self.model,
                instructions=request.instructions,
                input=request.user_data,
                text={"format": _format(request)},
                tools=[],
                tool_choice="none",
                max_output_tokens=max_output_tokens,
                truncation="disabled",
                store=False,
            )
        )
        return _payload(response)
