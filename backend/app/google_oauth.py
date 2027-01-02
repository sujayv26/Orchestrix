"""Google OAuth 2.0 / OpenID Connect authorization code flow with PKCE."""

import base64
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from hmac import compare_digest
from secrets import token_urlsafe
from threading import Lock
from time import time
from typing import Generic, TypeVar, cast
from urllib.parse import urlencode
from uuid import UUID

import httpx
from google.auth import exceptions
from google.auth import transport as google_transport
from google.oauth2 import id_token as google_token
from sqlalchemy import func, select, text, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.api.errors import APIError
from app.auth import SafeUser, normalize_email
from app.core.config import Settings
from app.models import AuthSession, User, VerifiedEmail

_AUTH_ENDPOINT = "https://accounts.google.com/o/oauth2/v2/auth"
_TOKEN_ENDPOINT = "https://oauth2.googleapis.com/token"

_STATE_TTL_SECONDS = 600
T = TypeVar("T")


class Pending(Generic[T]):
    """Bounded single-worker storage. Pop under lock so concurrent callbacks cannot replay."""

    def __init__(self) -> None:
        self._items: dict[str, tuple[int, T]] = {}
        self._lock = Lock()

    def put(self, key: str, value: T, expiry: int) -> None:
        with self._lock:
            now = time()
            self._items = {k: v for k, v in self._items.items() if v[0] > now}
            if len(self._items) >= 4096:
                raise APIError(429, "RATE_LIMIT_EXCEEDED")
            self._items[key] = (expiry, value)

    def get(self, key: str, *, consume: bool = False) -> T | None:
        with self._lock:
            item = self._items.pop(key, None) if consume else self._items.get(key)
            return item[1] if item and item[0] > time() else None


@dataclass(frozen=True, slots=True)
class Reauthentication:
    actor: UUID
    target: str
    started: int

    @property
    def destination(self) -> str:
        return "/" if self.target == "account" else f"/workspaces/{self.target}/settings"


@dataclass(frozen=True, slots=True)
class OAuthAttempt:
    state: str
    nonce: str
    code_verifier: str
    expires_at: int

    session_digest: bytes | None = None
    reauth: Reauthentication | None = None


@dataclass(frozen=True, slots=True)
class GoogleIdentity:
    sub: str
    email: str
    full_name: str
    needs_email: bool


@dataclass(frozen=True, slots=True)
class EmailProof:
    identity: GoogleIdentity
    attempt: OAuthAttempt
    digest: bytes


class GoogleFlows:
    def __init__(self) -> None:
        self.attempts = Pending[OAuthAttempt]()
        self.challenges = Pending[EmailProof]()
        self.confirmations = Pending[str]()


def new_attempt(
    session_digest: bytes | None = None, reauth: Reauthentication | None = None
) -> OAuthAttempt:
    return OAuthAttempt(
        state=token_urlsafe(32),
        session_digest=session_digest,
        reauth=reauth,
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
    if attempt.reauth:
        params["max_age"] = "0"
    return f"{_AUTH_ENDPOINT}?{urlencode(params)}"


@dataclass(frozen=True)
class CertificateResponse:
    status: int
    data: bytes


def verify_id_token(
    token: str, settings: Settings, attempt: OAuthAttempt, client: httpx.Client
) -> GoogleIdentity:
    """Use Google's verifier and its fixed certificate endpoint over our bounded HTTP client."""

    def certificates(url: str, method: str = "GET") -> CertificateResponse:
        response = client.request(method, url)
        return CertificateResponse(response.status_code, response.content)

    audience = settings.google_oauth_client_id
    if not audience:
        raise APIError(403, "GOOGLE_AUTH_DISABLED")
    try:
        claims = google_token.verify_oauth2_token(  # type: ignore[no-untyped-call]
            token, cast(google_transport.Request, certificates), audience=audience
        )
    except (exceptions.GoogleAuthError, ValueError, TypeError, KeyError, AttributeError):
        raise APIError(401, "INVALID_OAUTH_TOKEN") from None
    nonce = claims.get("nonce")
    sub = claims.get("sub")
    exp = claims.get("exp")
    if (
        claims.get("aud") != audience
        or claims.get("azp", audience) != audience
        or type(exp) is not int
        or exp <= time()
        or not isinstance(nonce, str)
        or not nonce.isascii()
        or not compare_digest(nonce, attempt.nonce)
        or not isinstance(sub, str)
        or not sub.isascii()
        or not sub.isprintable()
        or not sub
        or sub.strip() != sub
        or len(sub) > 255
    ):
        raise APIError(401, "INVALID_OAUTH_TOKEN")
    if attempt.reauth:
        auth_time = claims.get("auth_time")
        if type(auth_time) is not int or not attempt.reauth.started <= auth_time <= time() + 30:
            raise APIError(403, "REAUTH_REQUIRED")
    raw_email = claims.get("email")
    email = normalize_email(raw_email) if isinstance(raw_email, str) else None
    if not email or claims.get("email_verified") is not True:
        raise APIError(403, "EMAIL_NOT_VERIFIED")
    domain = email.rsplit("@", 1)[1]
    hosted = claims.get("hd")
    authoritative = domain == "gmail.com" or (isinstance(hosted, str) and hosted.lower() == domain)
    raw_name = claims.get("name")
    name = raw_name.replace("\x00", "").strip() if isinstance(raw_name, str) else ""
    return GoogleIdentity(sub, email, (name or email.split("@")[0])[:150], not authoritative)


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
            token = payload.get("id_token") if isinstance(payload, dict) else None
            if not isinstance(token, str):
                raise APIError(401, "INVALID_OAUTH_TOKEN")
            return verify_id_token(token, settings, attempt, client)
    except (httpx.HTTPError, ValueError):
        raise APIError(502, "OAUTH_EXCHANGE_FAILED") from None


def complete_google_login(
    session: Session,
    settings: Settings,
    identity: GoogleIdentity,
    old_digest: bytes | None,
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
        user = session.scalar(
            insert(User)
            .values(
                email=identity.email,
                full_name=identity.full_name,
                password_hash=None,
                auth_provider="google",
                external_subject=identity.sub,
            )
            .on_conflict_do_nothing()
            .returning(User)
        )
        if user is None:
            raise APIError(409, "ACCOUNT_CONFLICT")
        session.add(VerifiedEmail(user_id=user.id, email=identity.email))
    else:
        if not user.is_active:
            raise APIError(403, "ACCOUNT_INACTIVE")
        if user.email != identity.email:
            raise APIError(409, "ACCOUNT_CONFLICT")
        if session.get(VerifiedEmail, user.id) is None:
            session.add(VerifiedEmail(user_id=user.id, email=user.email))

    now = datetime.now(UTC)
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
