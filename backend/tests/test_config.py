"""Settings validation and local environment configuration checks."""

import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_environment_overrides_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ORCHESTRIX_APP_NAME", " Local Orchestrix ")
    monkeypatch.setenv("ORCHESTRIX_ENVIRONMENT", "testing")
    monkeypatch.setenv("ORCHESTRIX_LOG_LEVEL", "WARNING")

    settings = Settings(_env_file=None)

    assert settings.app_name == "Local Orchestrix"
    assert settings.environment == "testing"
    assert settings.log_level == "WARNING"


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("ORCHESTRIX_APP_NAME", " "),
        ("ORCHESTRIX_ENVIRONMENT", "invalid"),
        ("ORCHESTRIX_LOG_LEVEL", "invalid"),
        ("ORCHESTRIX_DATABASE_HOST", "localhost,other.example"),
        ("ORCHESTRIX_DATABASE_PORT", "65536"),
        ("ORCHESTRIX_DATABASE_NAME", "invalid name"),
        ("ORCHESTRIX_DATABASE_SSLMODE", "prefer"),
    ],
)
def test_settings_reject_invalid_environment_values(
    monkeypatch: pytest.MonkeyPatch, key: str, value: str
) -> None:
    monkeypatch.setenv(key, value)

    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_production_requires_verified_database_tls(monkeypatch: pytest.MonkeyPatch) -> None:
    synthetic_secret = "synthetic-value-for-validation"
    monkeypatch.setenv("ORCHESTRIX_DATABASE_PASSWORD", synthetic_secret)
    monkeypatch.setenv("ORCHESTRIX_DATABASE_SSLMODE", "disable")

    with pytest.raises(ValidationError, match="verified TLS") as error:
        Settings(environment="production", _env_file=None)
    assert synthetic_secret not in str(error.value)

    monkeypatch.setenv("ORCHESTRIX_DATABASE_SSLMODE", "verify-full")
    monkeypatch.setenv("ORCHESTRIX_AUTH_CSRF_SECRET", "synthetic-csrf-key-for-testing-settings")
    monkeypatch.setenv("ORCHESTRIX_AUTH_TRUSTED_ORIGINS", '["https://test.example.com"]')
    settings = Settings(environment="production", _env_file=None)
    assert synthetic_secret not in repr(settings)


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("ORCHESTRIX_AUTH_REGISTRATION_ENABLED", "true"),
        ("ORCHESTRIX_AUTH_ALLOW_INSECURE_LOCAL_COOKIES", "true"),
        ("ORCHESTRIX_AUTH_TRUSTED_ORIGINS", '["http://localhost:8000"]'),
        ("ORCHESTRIX_AUTH_TRUSTED_ORIGINS", '["https://*.example.com"]'),
    ],
)
def test_hosted_auth_rejects_unsafe_configuration(
    monkeypatch: pytest.MonkeyPatch, key: str, value: str
) -> None:
    monkeypatch.setenv("ORCHESTRIX_DATABASE_PASSWORD", "synthetic-config-only")
    monkeypatch.setenv("ORCHESTRIX_DATABASE_SSLMODE", "verify-full")
    monkeypatch.setenv("ORCHESTRIX_AUTH_CSRF_SECRET", "synthetic-key-only-for-the-config-test")
    monkeypatch.setenv("ORCHESTRIX_AUTH_TRUSTED_ORIGINS", '["https://app.example.com"]')
    monkeypatch.setenv(key, value)
    with pytest.raises(ValidationError):
        Settings(environment="production", _env_file=None)
