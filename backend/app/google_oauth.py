"""Google OAuth 2.0 / OpenID Connect authorization code flow with PKCE."""

import base64
import json
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from hmac import compare_digest
from secrets import token_urlsafe
from time import time
from urllib.parse import urlencode

import httpx
from sqlalchemy import func, select, text, update
from sqlalchemy.orm import Session

from app.api.errors import APIError
from app.auth import SafeUser, normalize_email, token_digest
from app.core.config import Settings
from app.models import AuthSession, User, VerifiedEmail

_AUTH_ENDPOINT = "https://accounts.google.com/o/oauth2/v2/auth"
_TOKEN_ENDPOINT = "https://oauth2.googleapis.com/token"
_VALID_ISSUERS = frozenset({"https://accounts.google.com", "accounts.google.com"})
_STATE_TTL_SECONDS = 600
_CLOCK_SKEW_SECONDS = 60


@dataclass(frozen=True, slots=True)
class OAuthAttempt:
    state: str
    nonce: str
    code_verifier: str
    expires_at: int

    def encode(self) -> str:
        raw = json.dumps(
            {
                "s": self.state,
                "n": self.nonce,
                "v": self.code_verifier,
                "e": self.expires_at,
            },
            separators=(",", ":"),
        ).encode("ascii")
        return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")

    @classmethod
    def decode(cls, payload: str) -> "OAuthAttempt | None":
        try:
            padded = payload + "=" * (-len(payload) % 4)
            data = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")).decode("ascii"))
        except (ValueError, UnicodeDecodeError):
            return None
        if not isinstance(data, dict):
            return None
        state, nonce, verifier, exp = data.get("s"), data.get("n"), data.get("v"), data.get("e")
        if (
            not isinstance(state, str)
            or not isinstance(nonce, str)
            or not isinstance(verifier, str)
            or not isinstance(exp, int)
        ):
            return None
        if exp < int(time()):
            return None
        return cls(state=state, nonce=nonce, code_verifier=verifier, expires_at=exp)


@dataclass(frozen=True, slots=True)
class GoogleIdentity:
    sub: str
    email: str
    full_name: str


def new_attempt() -> OAuthAttempt:
    return OAuthAttempt(
        state=token_urlsafe(32),
        nonce=token_urlsafe(32),
        code_verifier=token_urlsafe(48),
        expires_at=int(time()) + _STATE_TTL_SECONDS,
    )


def pkce_challenge(verifier: str) -> str:
    digest = sha256(verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")


def authorization_url(settings: Settings, attempt: OAuthAttempt) -> str:
    params = {
        "client_id": settings.google_oauth_client_id or "",
        "redirect_uri": settings.google_oauth_redirect_uri or "",
        "response_type": "code",
        "scope": "openid email profile",
        "state": attempt.state,
        "nonce": attempt.nonce,
        "code_challenge": pkce_challenge(attempt.code_verifier),
        "code_challenge_method": "S256",
        "prompt": "select_account",
    }
    return f"{_AUTH_ENDPOINT}?{urlencode(params)}"


def verify_id_token(id_token: str, settings: Settings, expected_nonce: str) -> GoogleIdentity:
    """Validate OIDC claims from a token received directly from Google over verified TLS."""
    parts = id_token.split(".")
    if len(parts) != 3:
        raise APIError(401, "INVALID_OAUTH_TOKEN")
    try:
        padded = parts[1] + "=" * (-len(parts[1]) % 4)
        claims = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        raise APIError(401, "INVALID_OAUTH_TOKEN") from None
    if not isinstance(claims, dict):
        raise APIError(401, "INVALID_OAUTH_TOKEN")

    iss = claims.get("iss")
    aud = claims.get("aud")
    exp = claims.get("exp")
    nonce = claims.get("nonce")
    sub = claims.get("sub")
    raw_email = claims.get("email")
    verified = claims.get("email_verified")

    now = int(time())
    if iss not in _VALID_ISSUERS or aud != settings.google_oauth_client_id:
        raise APIError(401, "INVALID_OAUTH_TOKEN")
    if not isinstance(exp, (int, float)) or exp + _CLOCK_SKEW_SECONDS < now:
        raise APIError(401, "INVALID_OAUTH_TOKEN")
    if not isinstance(nonce, str) or not compare_digest(nonce, expected_nonce):
        raise APIError(401, "INVALID_OAUTH_TOKEN")
    if verified is not True:
        raise APIError(403, "EMAIL_NOT_VERIFIED")
    if not isinstance(sub, str) or not sub.strip() or len(sub) > 255:
        raise APIError(401, "INVALID_OAUTH_TOKEN")
    email = normalize_email(raw_email) if isinstance(raw_email, str) else None
    if email is None:
        raise APIError(401, "INVALID_OAUTH_TOKEN")

    raw_name = claims.get("name")
    full_name = (
        raw_name.replace("\x00", "").strip()[:150]
        if isinstance(raw_name, str) and raw_name.replace("\x00", "").strip()
        else email.split("@", 1)[0][:150]
    )
    return GoogleIdentity(sub=sub.strip(), email=email, full_name=full_name)


def exchange_code(
    settings: Settings,
    code: str,
    attempt: OAuthAttempt,
    *,
    transport: httpx.BaseTransport | None = None,
) -> GoogleIdentity:
    """Exchange an authorization code + PKCE verifier directly with Google's token endpoint."""
    secret = settings.google_oauth_client_secret
    if (
        not settings.google_oauth_client_id
        or secret is None
        or not settings.google_oauth_redirect_uri
    ):
        raise APIError(403, "GOOGLE_AUTH_DISABLED")
    try:
        with httpx.Client(timeout=10, trust_env=False, transport=transport) as client:
            response = client.post(
                _TOKEN_ENDPOINT,
                data={
                    "code": code,
                    "client_id": settings.google_oauth_client_id,
                    "client_secret": secret.get_secret_value(),
                    "redirect_uri": settings.google_oauth_redirect_uri,
                    "grant_type": "authorization_code",
                    "code_verifier": attempt.code_verifier,
                },
            )
            response.raise_for_status()
            payload = response.json()
    except (httpx.HTTPError, ValueError):
        raise APIError(502, "OAUTH_EXCHANGE_FAILED") from None
    id_token = payload.get("id_token") if isinstance(payload, dict) else None
    if not isinstance(id_token, str):
        raise APIError(401, "INVALID_OAUTH_TOKEN")
    return verify_id_token(id_token, settings, attempt.nonce)


def complete_google_login(
    session: Session,
    settings: Settings,
    identity: GoogleIdentity,
    old_token: str | None,
) -> tuple[SafeUser, str]:
    """Resolve or provision a Google-backed user and issue a standard opaque session."""
    user = session.scalar(
        select(User)
        .where(User.auth_provider == "google", User.external_subject == identity.sub)
        .with_for_update()
    )
    if user is None:
        # Never silently link to an existing password or other-provider account by email.
        existing = session.scalar(select(User.id).where(User.email == identity.email))
        if existing is not None:
            raise APIError(409, "ACCOUNT_CONFLICT")
        if not settings.auth_registration_enabled:
            raise APIError(403, "REGISTRATION_DISABLED")
        if settings.saas_enabled:
            session.execute(text("SELECT pg_advisory_xact_lock(62001)"))
            active_count = (
                session.scalar(select(func.count()).select_from(User).where(User.is_active)) or 0
            )
            if active_count >= settings.account_capacity:
                raise APIError(409, "BETA_FULL")
        user = User(
            email=identity.email,
            full_name=identity.full_name,
            password_hash=None,
            auth_provider="google",
            external_subject=identity.sub,
        )
        session.add(user)
        session.flush()
        session.add(VerifiedEmail(user_id=user.id, email=identity.email))
    else:
        if not user.is_active:
            raise APIError(403, "ACCOUNT_INACTIVE")
        if session.get(VerifiedEmail, user.id) is None and user.email == identity.email:
            session.add(VerifiedEmail(user_id=user.id, email=user.email))

    now = datetime.now(UTC)
    old_digest = token_digest(old_token)
    if old_digest is not None:
        session.execute(
            update(AuthSession)
            .where(AuthSession.token_digest == old_digest, AuthSession.revoked_at.is_(None))
            .values(revoked_at=now, revocation_reason="rotation")
        )
    token = token_urlsafe(32)
    session.add(
        AuthSession(
            user_id=user.id,
            token_digest=sha256(token.encode("ascii")).digest(),
            created_at=now,
            last_seen_at=now,
            expires_at=now + timedelta(seconds=settings.auth_absolute_seconds),
        )
    )
    return SafeUser.model_validate(user), token
