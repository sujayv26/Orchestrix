"""Unit tests for Google OAuth PKCE, claim validation, and settings."""

import base64
import json
from time import time
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from pydantic import SecretStr, ValidationError

from app.api.errors import APIError
from app.core.config import Settings
from app.google_oauth import (
    OAuthAttempt,
    authorization_url,
    exchange_code,
    new_attempt,
    pkce_challenge,
    verify_id_token,
)


def _google_settings(**overrides: object) -> Settings:
    base: dict[str, object] = {
        "google_oauth_enabled": True,
        "google_oauth_client_id": "test-client.apps.googleusercontent.com",
        "google_oauth_client_secret": SecretStr("test-google-client-secret-123456"),
        "google_oauth_redirect_uri": "https://example.com/api/v1/auth/google/callback",
    }
    base.update(overrides)
    return Settings(**base)


def _fake_id_token(claims: dict[str, object]) -> str:
    header = base64.urlsafe_b64encode(b'{"alg":"RS256","typ":"JWT"}').decode().rstrip("=")
    payload = base64.urlsafe_b64encode(json.dumps(claims).encode()).decode().rstrip("=")
    return f"{header}.{payload}.signature"


def test_google_oauth_settings_validation() -> None:
    settings = _google_settings()
    assert settings.google_oauth_enabled is True

    with pytest.raises(ValidationError):
        _google_settings(google_oauth_client_secret=None)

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
    decoded = OAuthAttempt.decode(attempt.encode())
    assert decoded == attempt

    expired = OAuthAttempt(
        state=attempt.state,
        nonce=attempt.nonce,
        code_verifier=attempt.code_verifier,
        expires_at=int(time()) - 10,
    )
    assert OAuthAttempt.decode(expired.encode()) is None
    assert OAuthAttempt.decode("not-valid-base64!") is None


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
    identity = verify_id_token(_fake_id_token(valid_claims), settings, attempt.nonce)
    assert identity.sub == "10987654321"
    assert identity.email == "alice@example.com"
    assert identity.full_name == "Alice Example"

    for bad_update, expected_code in [
        ({"iss": "https://evil.example"}, "INVALID_OAUTH_TOKEN"),
        ({"aud": "other-client"}, "INVALID_OAUTH_TOKEN"),
        ({"nonce": "wrong-nonce"}, "INVALID_OAUTH_TOKEN"),
        ({"exp": int(time()) - 120}, "INVALID_OAUTH_TOKEN"),
        ({"email_verified": False}, "EMAIL_NOT_VERIFIED"),
    ]:
        claims = {**valid_claims, **bad_update}
        with pytest.raises(APIError) as exc:
            verify_id_token(_fake_id_token(claims), settings, attempt.nonce)
        assert exc.value.code == expected_code


def test_exchange_code_with_mock_transport() -> None:
    settings = _google_settings()
    attempt = new_attempt()
    token = _fake_id_token(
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
