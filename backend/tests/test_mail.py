"""Verify the HTTPS adapter offline, including its failure boundary."""

from secrets import token_urlsafe

import httpx
import pytest
from pydantic import SecretStr, ValidationError

from app.account_access import mailer
from app.core.config import Settings


def test_delivery_disabled_and_incompatible_configuration() -> None:
    assert mailer(Settings(_env_file=None)) is None
    with pytest.raises(ValidationError):
        Settings(_env_file=None, auth_mail_key=SecretStr(token_urlsafe(32)))
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            portfolio_demo=True,
            database_name="orchestrix_demo",
            auth_recovery_enabled=True,
        )
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            environment="testing",
            auth_mail_key=SecretStr(token_urlsafe(32)),
            auth_mail_from="auth@example.test",
        )


def test_delivery_failure_does_not_log_content(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    key = token_urlsafe(32)
    code = token_urlsafe(32)
    config = Settings(
        _env_file=None,
        environment="local",
        auth_mail_key=SecretStr(key),
        auth_mail_from="accounts@example.test",
    )
    send = mailer(config)
    assert send is not None

    def fail(self: httpx.Client, url: str, **kwargs: object) -> httpx.Response:
        assert url == "https://api.resend.com/emails" and code in str(kwargs["json"])
        raise httpx.ConnectError("unavailable")

    monkeypatch.setattr(httpx.Client, "post", fail)
    send("person@example.test", "register", code)
    assert "security.email_delivery_failed" in caplog.text
    assert all(item not in caplog.text for item in (key, code, "person@example.test"))
