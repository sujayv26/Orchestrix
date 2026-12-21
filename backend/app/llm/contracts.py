"""Typed inputs, outputs and normalized failures for model providers."""

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Annotated, Generic, Literal, Protocol, TypeVar
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, StringConstraints


class StructuredOutput(BaseModel):
    """Output schemas are declared by application code and validated before use."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True, hide_input_in_errors=True)


OutputT = TypeVar("OutputT", bound=StructuredOutput)


@dataclass(frozen=True, slots=True)
class PromptTemplate:
    name: str
    version: int
    instructions: str


class CompletionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)

    template: PromptTemplate = Field(repr=False)
    user_input: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=16_000)
    ] = Field(repr=False)
    project_context: Annotated[str, Field(max_length=48_000)] = Field(default="", repr=False)
    correlation_id: UUID = Field(default_factory=uuid4)


@dataclass(frozen=True, slots=True)
class PreparedRequest:
    instructions: str = field(repr=False)
    user_data: str = field(repr=False)
    schema_name: str
    schema: dict[str, object] = field(repr=False)


class TokenUsage(BaseModel):
    model_config = ConfigDict(strict=True, frozen=True, hide_input_in_errors=True)

    input_tokens: Annotated[int, Field(ge=0)]
    output_tokens: Annotated[int, Field(ge=0)]

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens


@dataclass(frozen=True, slots=True)
class ProviderReply:
    text: str = field(repr=False)
    usage: TokenUsage | None


@dataclass(frozen=True, slots=True)
class CompletionResult(Generic[OutputT]):
    value: OutputT = field(repr=False)
    provider: str
    model: str
    usage: TokenUsage | None
    correlation_id: UUID


class FailureCode(StrEnum):
    DISABLED = "provider_disabled"
    AUTHENTICATION = "provider_authentication"
    RATE_LIMIT = "provider_rate_limit"
    UNAVAILABLE = "provider_unavailable"
    TIMEOUT = "provider_timeout"
    REQUEST_REJECTED = "provider_request_rejected"
    INVALID_RESPONSE = "invalid_response"
    INCOMPLETE = "incomplete_response"
    REFUSAL = "provider_refusal"
    INPUT_LIMIT = "input_token_limit"
    USAGE_LIMIT = "usage_limit"


class ProviderFailure(Exception):
    """Expose a bounded error code and optional usage, never a provider payload."""

    def __init__(self, code: FailureCode, *, usage: TokenUsage | None = None) -> None:
        super().__init__(code.value)
        self.code = code
        self.usage = usage


class ModelProvider(Protocol):
    @property
    def name(self) -> Literal["mock", "openai"]: ...

    @property
    def model(self) -> str: ...

    async def count_input(self, request: PreparedRequest) -> int: ...

    async def complete(self, request: PreparedRequest, max_output_tokens: int) -> ProviderReply: ...
