"""Provider selection and the deterministic, offline adapter."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from json import dumps
from typing import Literal

from app.llm.config import LLMSettings
from app.llm.contracts import (
    FailureCode,
    PreparedRequest,
    ProviderFailure,
    ProviderReply,
    StructuredOutput,
    TokenUsage,
)
from app.llm.prompts import ProviderCheckOutput
from app.llm.service import LLMService


class MockProvider:
    """Return a fixed fixture and synthetic usage derived from UTF-8 lengths."""

    name: Literal["mock"] = "mock"

    def __init__(self, model: str = "mock-v1", *, fixture: StructuredOutput | None = None) -> None:
        self.model = model
        self._text = (
            fixture if fixture is not None else ProviderCheckOutput(status="ok")
        ).model_dump_json()

    @staticmethod
    def _input_size(request: PreparedRequest) -> int:
        return len(
            (
                request.instructions + request.user_data + dumps(request.schema, sort_keys=True)
            ).encode("utf-8")
        )

    async def count_input(self, request: PreparedRequest) -> int:
        return self._input_size(request)

    async def complete(self, request: PreparedRequest, max_output_tokens: int) -> ProviderReply:
        used = TokenUsage(
            input_tokens=self._input_size(request), output_tokens=len(self._text.encode("utf-8"))
        )
        if used.output_tokens > max_output_tokens:
            raise ProviderFailure(FailureCode.INCOMPLETE)
        return ProviderReply(self._text, used)


@asynccontextmanager
async def open_llm(settings: LLMSettings) -> AsyncIterator[LLMService]:
    """Create the provider for one bounded run without defaulting to a live client."""
    if settings.provider != "mock":
        raise ProviderFailure(FailureCode.DISABLED)
    yield LLMService(MockProvider(settings.model or "mock-v1"), settings)
