"""Validate model settings independently so manual API startup can continue."""

from typing import Annotated, Literal, Self

from pydantic import Field, SecretStr, StringConstraints, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.config import ENV_FILE

ModelIdentifier = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")]


class LLMSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="ORCHESTRIX_LLM_",
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="ignore",
        frozen=True,
        hide_input_in_errors=True,
        populate_by_name=True,
    )

    environment: Literal["local", "testing", "production"] = Field(
        "local", validation_alias="ORCHESTRIX_ENVIRONMENT"
    )
    provider: Literal["mock", "openai"] = "mock"
    api_key: SecretStr | None = None
    model: ModelIdentifier | None = None
    live_enabled: bool = False
    timeout_seconds: Annotated[float, Field(ge=0.1, le=120)] = 20
    max_input_tokens: Annotated[int, Field(ge=1, le=65_536)] = 2048
    max_output_tokens: Annotated[int, Field(ge=16, le=4096)] = 256
    retry_attempts: Annotated[int, Field(ge=0, le=3)] = 0
    max_calls: Annotated[int, Field(ge=2, le=1000)] | None = None
    token_budget: Annotated[int, Field(ge=17, le=10_000_000)] | None = None

    @model_validator(mode="after")
    def validate_provider(self) -> Self:
        """Require an explicit model and budget before a live provider can run."""
        key = self.api_key.get_secret_value() if self.api_key is not None else None
        if key is not None and (not key or any(not 33 <= ord(char) <= 126 for char in key)):
            raise ValueError("The LLM API key must be a nonblank, single-line credential")
        if self.model is not None and (self.model.lower().startswith("sk-") or self.model == key):
            raise ValueError("The LLM model must be a model identifier")
        if self.token_budget is not None and self.token_budget <= self.max_output_tokens:
            raise ValueError("The LLM token budget must cover output and at least one input token")
        if self.live_enabled and (
            self.environment == "testing"
            or self.provider != "openai"
            or key is None
            or self.model is None
            or self.max_calls is None
            or self.token_budget is None
        ):
            raise ValueError("Live LLM access requires OpenAI, a key, a model and explicit limits")
        return self
