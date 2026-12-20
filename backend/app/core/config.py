"""Validated settings loaded from the backend environment."""

from pathlib import Path
from typing import Annotated, Literal, Self

from pydantic import Field, SecretStr, StringConstraints, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PostgresIdentifier = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{0,62}$")]


class Settings(BaseSettings):
    """Configure an Orchestrix application instance."""

    model_config = SettingsConfigDict(
        env_prefix="ORCHESTRIX_",
        env_file=Path(__file__).resolve().parents[2] / ".env",
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="ignore",
        frozen=True,
        hide_input_in_errors=True,
    )

    app_name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)
    ] = "Orchestrix API"
    environment: Literal["local", "testing", "production"] = "local"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    database_host: Annotated[
        str, StringConstraints(min_length=1, max_length=253, pattern=r"^[A-Za-z0-9_.:-]+$")
    ] = "127.0.0.1"
    database_port: Annotated[int, Field(ge=1, le=65535)] = 5432
    database_name: PostgresIdentifier = "orchestrix_dev"
    database_user: PostgresIdentifier = "orchestrix_dev"
    database_password: SecretStr | None = None
    database_sslmode: Literal["disable", "verify-full"] = "disable"

    @model_validator(mode="after")
    def validate_database(self) -> Self:
        """Reject invalid secrets and require verified TLS in production."""
        if self.database_password is not None:
            password = self.database_password.get_secret_value()
            if not password.strip() or "\x00" in password:
                raise ValueError("Database password must be nonblank and usable by PostgreSQL")
        if self.environment == "production" and (
            self.database_password is None or self.database_sslmode != "verify-full"
        ):
            raise ValueError("Production requires database credentials and verified TLS")
        return self
