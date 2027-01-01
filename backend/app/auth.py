"""Local password credentials and opaque database-backed sessions."""

import re
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from secrets import token_urlsafe
from typing import Annotated
from uuid import UUID

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from pydantic import BaseModel, ConfigDict, Field, SecretStr, StringConstraints
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models import AuthSession, User, VerifiedEmail

_TOKEN = re.compile(r"[A-Za-z0-9_-]{43}")
_EMAIL = re.compile(r"[a-z0-9!#$%&'*+/=?^_`{|}~.-]+@[a-z0-9-]+(?:\.[a-z0-9-]+)+", re.ASCII)


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: Annotated[str, StringConstraints(min_length=1, max_length=320)]
    password: Annotated[SecretStr, Field(min_length=1, max_length=128)]


class Registration(Credentials):
    full_name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)
    ]
    password: Annotated[SecretStr, Field(min_length=15, max_length=128)]


class SafeUser(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    email: str
    full_name: str


def normalize_email(raw: str) -> str | None:
    """Accept ASCII email addresses and store the case-insensitive identity form."""
    email = raw.strip().lower()
    if len(email) > 254 or not raw.isascii() or not _EMAIL.fullmatch(email):
        return None
    local, domain = email.rsplit("@", 1)
    if len(local) > 64 or local.startswith(".") or local.endswith(".") or ".." in local:
        return None
    if any(
        len(label) > 63 or label.startswith("-") or label.endswith("-")
        for label in domain.split(".")
    ):
        return None
    return email


def token_digest(token: str | None) -> bytes | None:
    if token is None or not _TOKEN.fullmatch(token):
        return None
    return sha256(token.encode("ascii")).digest()


class Passwords:
    """Hash, verify and upgrade Argon2id credentials with a dummy verification path."""

    def __init__(self) -> None:
        self._hasher = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1)
        self._dummy_hash = self._hasher.hash(token_urlsafe(32))

    def hash(self, password: SecretStr) -> str:
        return self._hasher.hash(password.get_secret_value())

    def verify(self, encoded: str | None, password: SecretStr) -> bool:
        candidate = encoded if encoded and encoded.startswith("$argon2id$") else self._dummy_hash
        try:
            verified = self._hasher.verify(candidate, password.get_secret_value())
        except VerifyMismatchError:
            return False
        except (VerificationError, InvalidHashError):
            if candidate != self._dummy_hash:
                # A malformed stored hash may fail before running Argon2id.
                try:
                    self._hasher.verify(self._dummy_hash, password.get_secret_value())
                except VerifyMismatchError:
                    pass
            return False
        return encoded == candidate and verified

    def needs_rehash(self, encoded: str) -> bool:
        return self._hasher.check_needs_rehash(encoded)


def login_user(
    session: Session,
    passwords: Passwords,
    credentials: Credentials,
    old_token: str | None,
    settings: Settings,
    email: str | None,
) -> tuple[SafeUser, str] | None:
    user = session.scalar(select(User).where(User.email == email))
    eligible = (
        user is not None
        and user.is_active
        and (
            not settings.saas_enabled
            or session.scalar(select(VerifiedEmail.email).where(VerifiedEmail.user_id == user.id))
            == email
        )
    )
    encoded = user.password_hash if user is not None and eligible else None
    if not passwords.verify(encoded, credentials.password) or user is None or encoded is None:
        return None
    locked = session.scalar(
        select(User)
        .where(User.id == user.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if locked is None or not locked.is_active or locked.password_hash != encoded:
        return None
    if passwords.needs_rehash(encoded):
        locked.password_hash = passwords.hash(credentials.password)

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
            user_id=locked.id,
            token_digest=sha256(token.encode("ascii")).digest(),
            created_at=now,
            last_seen_at=now,
            expires_at=now + timedelta(seconds=settings.auth_absolute_seconds),
        )
    )
    return SafeUser.model_validate(locked), token


def active_session(
    session: Session,
    raw_token: str | None,
    settings: Settings,
    *,
    logout: bool = False,
) -> SafeUser | None:
    digest = token_digest(raw_token)
    if digest is None:
        return None
    record = session.scalar(
        select(AuthSession).where(AuthSession.token_digest == digest).with_for_update()
    )
    if record is None or record.revoked_at is not None:
        return None
    now = datetime.now(UTC)
    user = session.get(User, record.user_id)
    if (
        user is None
        or not user.is_active
        or (
            settings.saas_enabled
            and session.scalar(select(VerifiedEmail.email).where(VerifiedEmail.user_id == user.id))
            != user.email
        )
    ):
        record.revoked_at = now
        record.revocation_reason = "inactive"
        return None
    if now >= min(
        record.expires_at, record.last_seen_at + timedelta(seconds=settings.auth_idle_seconds)
    ):
        return None
    if logout:
        record.revoked_at = now
        record.revocation_reason = "logout"
    else:
        record.last_seen_at = max(record.last_seen_at, now)
    return SafeUser.model_validate(user)
