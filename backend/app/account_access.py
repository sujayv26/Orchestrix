"""Email-first account creation and single-use password recovery."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from secrets import token_urlsafe
from typing import Annotated, Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from sqlalchemy import delete, func, select, text, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.api.errors import APIError
from app.auth import Passwords, Registration, token_digest
from app.core.config import Settings
from app.core.logging import logger
from app.models import AuthSession, EmailChallenge, User, VerifiedEmail

Purpose = Literal["register", "reset"]
DeliveryPurpose = Literal["register", "reset", "google"]
Delivery = Callable[[str, DeliveryPurpose, str], None]
Code = Annotated[SecretStr, Field(min_length=43, max_length=43)]


class EmailRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=1, max_length=320)
    purpose: Purpose


class VerifiedRegistration(Registration):
    code: Code


class Reset(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=1, max_length=320)
    code: Code
    password: Annotated[SecretStr, Field(min_length=15, max_length=128)]


def mailer(settings: Settings) -> Delivery | None:
    key, sender = settings.auth_mail_key, settings.auth_mail_from
    if not key or not sender:
        return None

    def deliver(email: str, purpose: DeliveryPurpose, code: str) -> None:
        subject = (
            "Verify your Orchestrix email"
            if purpose != "reset"
            else "Reset your Orchestrix password"
        )
        try:
            with httpx.Client(timeout=5, trust_env=False) as client:
                response = client.post(
                    "https://api.resend.com/emails",
                    headers={"Authorization": "Bearer " + key.get_secret_value()},
                    json={
                        "from": sender,
                        "to": [email],
                        "subject": subject,
                        "text": (
                            f"{subject}\n\nPaste this code into Orchestrix within 15 minutes:"
                            f"\n\n{code}\n\nIf you did not request this, ignore the message."
                            " Never share the code."
                        ),
                    },
                )
                response.raise_for_status()
        except httpx.HTTPError:
            # Never log a provider body, recipient, message or exception.
            logger.warning("security.email_delivery_failed")

    return deliver


def _eligible(db: Session, email: str, *, lock: bool = False) -> User | None:
    query = (
        select(User)
        .join(VerifiedEmail, VerifiedEmail.user_id == User.id)
        .where(
            User.email == email,
            VerifiedEmail.email == email,
            User.is_active,
            User.password_hash.is_not(None),
            User.auth_provider.is_(None),
        )
    )
    return db.scalar(query.with_for_update() if lock else query)


def issue(db: Session, email: str, purpose: Purpose) -> str | None:
    """Commit before delivery. A new request invalidates the previous code."""
    code = token_urlsafe(32)
    with db.begin():
        db.execute(delete(EmailChallenge).where(EmailChallenge.expires_at <= func.now()))
        user = _eligible(db, email) if purpose == "reset" else None
        # Perform the same write for unknown recovery addresses to avoid an oracle.
        values = dict(
            identity=sha256(email.encode()).digest(),
            purpose=purpose,
            digest=token_digest(code),
            expires_at=datetime.now(UTC) + timedelta(minutes=15),
            user_id=user.id if user else None,
        )
        stmt = insert(EmailChallenge).values(**values)
        db.execute(stmt.on_conflict_do_update(index_elements=["identity", "purpose"], set_=values))
    return code if purpose == "register" or user else None


def complete(
    db: Session,
    passwords: Passwords,
    email: str,
    data: VerifiedRegistration | Reset,
    capacity: int | None = None,
) -> None:
    """Consume exactly once in the same transaction as the account change."""
    registering = isinstance(data, VerifiedRegistration)
    with db.begin():
        row = db.execute(
            delete(EmailChallenge)
            .where(
                EmailChallenge.identity == sha256(email.encode()).digest(),
                EmailChallenge.purpose == ("register" if registering else "reset"),
                EmailChallenge.digest == token_digest(data.code.get_secret_value()),
                EmailChallenge.expires_at > func.clock_timestamp(),
            )
            .returning(EmailChallenge.user_id)
        ).first()
        if row is None:
            raise APIError(400, "INVALID_EMAIL_CODE")
        if isinstance(data, VerifiedRegistration):
            if capacity is not None:
                # Serialize the final slot even when two different codes arrive together.
                db.execute(text("SELECT pg_advisory_xact_lock(62001)"))
                if (
                    db.scalar(select(func.count()).select_from(User).where(User.is_active)) or 0
                ) >= capacity:
                    raise APIError(409, "BETA_FULL")
            created = db.scalar(
                insert(User)
                .values(
                    email=email,
                    full_name=data.full_name,
                    password_hash=passwords.hash(data.password),
                )
                .on_conflict_do_nothing(index_elements=[User.email])
                .returning(User.id)
            )
            if created is not None:
                db.add(VerifiedEmail(user_id=created, email=email))
            return
        user = _eligible(db, email, lock=True)
        if user is None or user.id != row[0]:
            raise APIError(400, "INVALID_EMAIL_CODE")
        user.password_hash = passwords.hash(data.password)
        db.execute(
            update(AuthSession)
            .where(AuthSession.user_id == user.id, AuthSession.revoked_at.is_(None))
            .values(revoked_at=func.clock_timestamp(), revocation_reason="rotation")
        )
