"""Validated settings loaded from the backend environment."""

from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Annotated, Literal, Self
from urllib.parse import urlsplit
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, SecretStr, StringConstraints, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).resolve().parents[2] / ".env"
PostgresIdentifier = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{0,62}$")]


class RepositoryGrant(BaseModel):
    """An operator binds a GitHub identity to one project and explicit local users."""

    model_config = ConfigDict(frozen=True, extra="forbid", hide_input_in_errors=True)
    workspace_id: UUID
    project_id: UUID
    repository_id: int = Field(strict=True, gt=0, le=2**63 - 1)
    repository: str = Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9-]{0,38}/[a-zA-Z0-9_.-]{1,100}$")
    user_ids: frozenset[UUID] = Field(min_length=1)

    @model_validator(mode="after")
    def safe_path(self) -> Self:
        if self.repository.split("/")[1] in {".", ".."}:
            raise ValueError("Invalid repository name")
        return self


class InstallationToken(BaseModel):
    """Operator-issued, short-lived installation credential bound to a single repository."""

    model_config = ConfigDict(frozen=True, extra="forbid", hide_input_in_errors=True)
    installation_id: int = Field(gt=0)
    repository_id: int = Field(gt=0)
    project_id: UUID
    workspace_id: UUID
    expires_at: datetime
    token: SecretStr = Field(exclude=True, repr=False)

    @model_validator(mode="after")
    def restricted(self) -> Self:
        now = datetime.now(UTC)
        value = self.token.get_secret_value()
        if (
            not self.expires_at.tzinfo
            or not now < self.expires_at <= now + timedelta(hours=1)
            or not value.startswith("ghs_")
            or not value.isascii()
            or not value.isprintable()
            or " " in value
            or len(value) < 20
        ):
            raise ValueError("Require an unexpired GitHub App installation token")
        return self


class Settings(BaseSettings):
    """Configure an Orchestrix application instance."""

    model_config = SettingsConfigDict(
        env_prefix="ORCHESTRIX_",
        env_file=ENV_FILE,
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
    metrics_token: SecretStr | None = Field(default=None, min_length=32, repr=False, exclude=True)
    database_sslmode: Literal["disable", "verify-full"] = "disable"
    auth_registration_enabled: bool = False
    auth_recovery_enabled: bool = False
    auth_mail_key: SecretStr | None = Field(default=None, min_length=16, repr=False, exclude=True)
    auth_mail_from: str | None = Field(
        default=None, pattern=r"^[a-zA-Z0-9._+-]+@[a-zA-Z0-9.-]+[.][a-zA-Z]{2,}$"
    )
    google_oauth_enabled: bool = False
    google_oauth_allowed_emails: frozenset[str] = Field(
        default_factory=frozenset, repr=False, exclude=True
    )
    google_oauth_client_id: str | None = Field(default=None, max_length=256)
    google_oauth_client_secret: SecretStr | None = Field(
        default=None, min_length=16, max_length=256, repr=False, exclude=True
    )
    google_oauth_redirect_uri: str | None = Field(default=None, max_length=512)
    portfolio_demo: bool = False
    saas_enabled: bool = False
    account_capacity: int = Field(default=10, ge=1, le=1000)
    api_per_minute: int = Field(default=180, ge=1, le=3000)
    request_bytes: int = Field(default=262144, ge=1024, le=1048576)
    max_concurrent: int = Field(default=4, ge=1, le=16)
    database_pool_size: int = Field(default=4, ge=1, le=16)
    workspaces_per_owner: int = Field(default=3, ge=1, le=100)
    members_per_workspace: int = Field(default=10, ge=1, le=500)
    projects_per_workspace: int = Field(default=10, ge=1, le=100)
    tasks_per_project: int = Field(default=200, ge=1, le=2000)
    evidence_bytes_per_project: int = Field(default=2000000, ge=1024, le=50000000)
    workflows_per_user: int = Field(default=30, ge=1, le=500)
    workflows_per_workspace: int = Field(default=100, ge=1, le=5000)
    platform_admins: frozenset[UUID] = frozenset()
    adoption_accounts: frozenset[UUID] = frozenset()
    excluded_accounts: frozenset[UUID] = frozenset()
    auth_allow_insecure_local_cookies: bool = False
    auth_csrf_secret: SecretStr | None = None
    auth_trusted_origins: tuple[str, ...] = ("http://127.0.0.1:8000", "http://localhost:8000")
    auth_idle_seconds: Annotated[int, Field(gt=0, le=86400)] = 1800
    auth_absolute_seconds: Annotated[int, Field(gt=0, le=604800)] = 28800
    auth_rate_window_seconds: Annotated[int, Field(gt=0, le=3600)] = 60
    auth_login_limit: Annotated[int, Field(gt=0, le=1000)] = 10
    auth_registration_limit: Annotated[int, Field(gt=0, le=1000)] = 5
    auth_global_limit: Annotated[int, Field(gt=0, le=10000)] = 120
    semantic_model_dir: Path | None = None
    github_grants: tuple[RepositoryGrant, ...] = ()
    github_installations: tuple[InstallationToken, ...] = Field(
        default=(), repr=False, exclude=True
    )
    github_token: SecretStr | None = Field(default=None, repr=False, exclude=True)
    github_timeout_seconds: float = Field(default=5, ge=1, le=15)

    @model_validator(mode="after")
    def validate_github(self) -> Self:
        grants = self.github_grants
        if self.portfolio_demo and (
            self.database_name != "orchestrix_demo"
            or self.github_token is not None
            or grants
            or self.auth_registration_enabled
            or self.planning_evidence_mode != "keyword"
            or self.semantic_model_dir is not None
        ):
            raise ValueError("Portfolio mode requires an isolated offline demo database")
        if len({g.project_id for g in grants}) != len(grants) or len(
            {g.repository_id for g in grants}
        ) != len(grants):
            raise ValueError("Each GitHub project and repository must have a unique grant")
        if self.github_installations:
            allowed = {(g.workspace_id, g.project_id, g.repository_id) for g in grants}
            if (
                not self.saas_enabled
                or self.github_token
                or len(self.github_installations) != len(grants)
                or {
                    (i.workspace_id, i.project_id, i.repository_id)
                    for i in self.github_installations
                }
                != allowed
                or len({i.token.get_secret_value() for i in self.github_installations})
                != len(grants)
            ):
                raise ValueError("Installation grants must match their scoped projects")
        if self.github_token is not None:
            token = self.github_token.get_secret_value()
            if (
                self.environment != "local"
                or not grants
                or not token.startswith("github_pat_")
                or not token.isascii()
                or not token.isprintable()
                or " " in token
                or len(token) <= 11
            ):
                raise ValueError("GitHub requires a local fine-grained credential and grants")
        return self

    planning_evidence_mode: Literal["keyword", "semantic", "hybrid"] = "keyword"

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

    @model_validator(mode="after")
    def validate_auth(self) -> Self:
        """Validate session policy and require explicit hosted security settings."""
        if self.portfolio_demo and (self.auth_recovery_enabled or self.auth_mail_key):
            raise ValueError("Portfolio email access is disabled")
        if self.portfolio_demo and self.google_oauth_enabled:
            raise ValueError("Portfolio Google sign-in is disabled")
        if self.google_oauth_enabled:
            if (
                not self.google_oauth_client_id
                or not self.google_oauth_client_id.strip()
                or not self.google_oauth_client_secret
                or not self.google_oauth_client_secret.get_secret_value().strip()
                or not self.google_oauth_redirect_uri
            ):
                raise ValueError("Google OAuth requires client ID, secret and redirect URI")
            parsed_redirect = urlsplit(self.google_oauth_redirect_uri)
            redirect_loopback = parsed_redirect.hostname in {"localhost", "127.0.0.1", "::1"}
            if (
                parsed_redirect.scheme not in {"https", "http"}
                or not parsed_redirect.hostname
                or parsed_redirect.username is not None
                or parsed_redirect.path != "/api/v1/auth/google/callback"
                or f"{parsed_redirect.scheme}://{parsed_redirect.netloc}"
                not in self.auth_trusted_origins
                or parsed_redirect.query
                or parsed_redirect.fragment
                or (
                    parsed_redirect.scheme == "http"
                    and (self.environment == "production" or not redirect_loopback)
                )
            ):
                raise ValueError("Google OAuth redirect URI must be exact HTTPS or local loopback")
        if bool(self.auth_mail_key) != bool(self.auth_mail_from):
            raise ValueError("Configure both the mail sender and the sending key")
        if self.auth_mail_key and (
            self.environment == "testing"
            or not self.auth_mail_key.get_secret_value().isascii()
            or any(
                c.isspace() or not c.isprintable() for c in self.auth_mail_key.get_secret_value()
            )
        ):
            raise ValueError("Use a valid sending key outside the test environment only")
        if self.auth_idle_seconds > self.auth_absolute_seconds:
            raise ValueError("Idle timeout must fit within the absolute session lifetime")
        if self.auth_csrf_secret is not None and len(self.auth_csrf_secret.get_secret_value()) < 32:
            raise ValueError("CSRF signing secret must have at least 32 characters")
        production = self.environment == "production"
        if self.saas_enabled:
            if self.portfolio_demo or self.database_name == "orchestrix_demo":
                raise ValueError("SaaS requires a separate database")
            if production and (
                len(self.auth_trusted_origins) != 1
                or self.log_level == "DEBUG"
                or (
                    (self.auth_registration_enabled or self.auth_recovery_enabled)
                    and not self.auth_mail_key
                )
                or (self.auth_registration_enabled and not self.auth_recovery_enabled)
            ):
                raise ValueError("SaaS requires a single HTTPS origin and configured email access")
        if production and (
            (self.auth_registration_enabled and not self.saas_enabled)
            or self.auth_allow_insecure_local_cookies
            or self.auth_csrf_secret is None
        ):
            raise ValueError("Hosted authentication requires secure cookies and a CSRF secret")
        if not self.auth_trusted_origins:
            raise ValueError("At least one trusted browser origin is required")
        for origin in self.auth_trusted_origins:
            parsed = urlsplit(origin)
            loopback = parsed.hostname in {"localhost", "127.0.0.1", "::1"}
            port = parsed.port
            if (
                parsed.scheme not in {"https", "http"}
                or not parsed.hostname
                or parsed.username is not None
                or origin != f"{parsed.scheme}://{parsed.netloc}"
                or "*" in parsed.netloc
                or port == 0
                or (parsed.scheme == "http" and (production or not loopback))
                or (self.auth_allow_insecure_local_cookies and not loopback)
            ):
                raise ValueError("Use exact HTTPS or local loopback browser origins")
        return self
