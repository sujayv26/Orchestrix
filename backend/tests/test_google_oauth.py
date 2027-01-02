"""Unit tests for Google OAuth PKCE, claim validation, and settings."""

from time import time
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

import httpx
import pytest
from fastapi import HTTPException
from pydantic import SecretStr, ValidationError
from starlette.requests import Request

from app.api.browser_security import BrowserSecurity
from app.api.errors import APIError
from app.core.config import Settings
from app.google_oauth import (
    Pending,
    Reauthentication,
    authorization_url,
    exchange_code,
    new_attempt,
    pkce_challenge,
    verify_id_token,
)
from tests.google_provider import GoogleProvider


def _google_settings(**overrides: object) -> Settings:
    base: dict[str, object] = {
        "google_oauth_enabled": True,
        "auth_trusted_origins": ("https://example.com",),
        "google_oauth_client_id": "test-client.apps.googleusercontent.com",
        "google_oauth_client_secret": SecretStr("test-google-client-secret-123456"),
        "google_oauth_redirect_uri": "https://example.com/api/v1/auth/google/callback",
    }
    base.update(overrides)
    return Settings.model_validate(base)


provider = GoogleProvider()


def test_google_oauth_settings_validation() -> None:
    settings = _google_settings()
    assert settings.google_oauth_enabled is True

    with pytest.raises(ValidationError):
        _google_settings(google_oauth_client_secret=None)
    with pytest.raises(ValidationError):
        _google_settings(google_oauth_redirect_uri="https://other.test/api/v1/auth/google/callback")
    with pytest.raises(ValidationError):
        _google_settings(google_oauth_redirect_uri="https://example.com/wrong")

    with pytest.raises(ValidationError):
        _google_settings(portfolio_demo=True, database_name="orchestrix_demo")

    with pytest.raises(ValidationError):
        _google_settings(
            environment="production",
            database_password=SecretStr("db-secret-value"),
            database_sslmode="verify-full",
            auth_csrf_secret=SecretStr("a" * 32),
            google_oauth_redirect_uri="http://127.0.0.1:8000/api/v1/auth/google/callback",
        )


def test_attempt_roundtrip_and_expiry() -> None:
    attempt = new_attempt()
    pending = Pending[str]()
    pending.put(attempt.state, attempt.nonce, attempt.expires_at)
    assert pending.get(attempt.state, consume=True) == attempt.nonce
    assert pending.get(attempt.state, consume=True) is None
    pending.put(attempt.state, attempt.nonce, int(time()) - 10)
    assert pending.get(attempt.state) is None


def test_authorization_url_uses_pkce_and_oidc_scopes() -> None:
    settings = _google_settings()
    attempt = new_attempt()
    url = authorization_url(settings, attempt)
    parsed = urlsplit(url)
    query = parse_qs(parsed.query)
    assert parsed.scheme == "https"
    assert parsed.netloc == "accounts.google.com"
    assert query["client_id"] == [settings.google_oauth_client_id]
    assert query["redirect_uri"] == [settings.google_oauth_redirect_uri]
    assert query["response_type"] == ["code"]
    assert query["scope"] == ["openid email profile"]
    assert query["state"] == [attempt.state]
    assert query["nonce"] == [attempt.nonce]
    assert query["code_challenge"] == [pkce_challenge(attempt.code_verifier)]
    assert query["code_challenge_method"] == ["S256"]


def test_verify_id_token_valid_and_invalid_claims() -> None:
    settings = _google_settings()
    attempt = new_attempt()
    valid_claims: dict[str, object] = {
        "iss": "https://accounts.google.com",
        "aud": settings.google_oauth_client_id,
        "exp": int(time()) + 300,
        "nonce": attempt.nonce,
        "sub": "10987654321",
        "email": "Alice@Example.com",
        "email_verified": True,
        "name": "Alice Example",
    }

    def verify(token: str) -> None:
        with httpx.Client(transport=httpx.MockTransport(provider.certificates)) as client:
            verify_id_token(token, settings, attempt, client)

    with httpx.Client(transport=httpx.MockTransport(provider.certificates)) as client:
        identity = verify_id_token(provider.sign(valid_claims), settings, attempt, client)
        assert identity.needs_email
        assert not verify_id_token(
            provider.sign({**valid_claims, "hd": "example.com"}), settings, attempt, client
        ).needs_email
    with pytest.raises(APIError):
        verify(GoogleProvider().sign(valid_claims))
    assert identity.sub == "10987654321"
    assert identity.email == "alice@example.com"
    assert identity.full_name == "Alice Example"

    invalid: list[tuple[dict[str, object], str]] = [
        ({"iss": "https://evil.example"}, "INVALID_OAUTH_TOKEN"),
        ({"azp": "other-client"}, "INVALID_OAUTH_TOKEN"),
        ({"sub": ""}, "INVALID_OAUTH_TOKEN"),
        ({"iat": int(time()) + 200}, "INVALID_OAUTH_TOKEN"),
        ({"aud": "other-client"}, "INVALID_OAUTH_TOKEN"),
        ({"nonce": "wrong-nonce"}, "INVALID_OAUTH_TOKEN"),
        ({"exp": int(time()) - 120}, "INVALID_OAUTH_TOKEN"),
        ({"email_verified": False}, "EMAIL_NOT_VERIFIED"),
    ]
    for bad_update, expected_code in invalid:
        claims = {**valid_claims, **bad_update}
        with pytest.raises(APIError) as exc:
            verify(provider.sign(claims))
        assert exc.value.code == expected_code


def test_exchange_code_with_mock_transport() -> None:
    settings = _google_settings()
    attempt = new_attempt()
    token = provider.sign(
        {
            "iss": "accounts.google.com",
            "aud": settings.google_oauth_client_id,
            "exp": int(time()) + 300,
            "nonce": attempt.nonce,
            "sub": "sub-123",
            "email": "bob@example.com",
            "email_verified": True,
            "name": "Bob",
        }
    )

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "GET":
            return provider.certificates(request)
        assert str(request.url) == "https://oauth2.googleapis.com/token"
        body = request.content.decode()
        assert f"code_verifier={attempt.code_verifier}" in body
        assert "code=auth-code-xyz" in body
        return httpx.Response(200, json={"id_token": token})

    identity = exchange_code(
        settings,
        "auth-code-xyz",
        attempt,
        transport=httpx.MockTransport(handler),
    )
    assert identity.sub == "sub-123"
    assert identity.email == "bob@example.com"


def test_reauthentication_requires_fresh_provider_proof() -> None:
    settings = _google_settings()
    now = int(time())
    attempt = new_attempt(reauth=Reauthentication(uuid4(), "account", now))
    claims: dict[str, object] = {
        "iss": "accounts.google.com",
        "aud": settings.google_oauth_client_id,
        "azp": settings.google_oauth_client_id,
        "sub": "example",
        "email": "user@gmail.com",
        "email_verified": True,
        "nonce": attempt.nonce,
        "exp": now + 300,
    }
    with httpx.Client(transport=httpx.MockTransport(provider.certificates)) as client:
        for extra in ({}, {"auth_time": now - 120}, {"auth_time": now + 300}):
            with pytest.raises(APIError) as error:
                verify_id_token(provider.sign({**claims, **extra}), settings, attempt, client)
            assert error.value.code == "REAUTH_REQUIRED"
        verified = verify_id_token(
            provider.sign({**claims, "auth_time": now}), settings, attempt, client
        )
        assert not verified.needs_email


def test_google_throttles_per_source_and_subject() -> None:
    security = BrowserSecurity(_google_settings(auth_login_limit=1, auth_rate_window_seconds=3600))
    alice = Request({"type": "http", "client": ("192.0.2.1", 1)})
    bob = Request({"type": "http", "client": ("192.0.2.2", 1)})
    security.throttle_google(alice)
    security.throttle_google(bob)
    with pytest.raises(HTTPException) as blocked:
        security.throttle_google(alice)
    assert blocked.value.status_code == 429
    security.throttle_google(alice, subject="first")
    security.throttle_google(bob, subject="second")
    with pytest.raises(HTTPException) as limited:
        security.throttle_google(bob, subject="first")
    assert limited.value.status_code == 429
