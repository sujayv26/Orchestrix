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
    ],
)
def test_settings_reject_invalid_environment_values(
    monkeypatch: pytest.MonkeyPatch, key: str, value: str
) -> None:
    monkeypatch.setenv(key, value)

    with pytest.raises(ValidationError):
        Settings(_env_file=None)
