"""Cookie-based authentication endpoints and current-user dependency."""

from hashlib import sha256
from hmac import compare_digest
from secrets import token_urlsafe
from time import time
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.account_access import (
    Code,
    Delivery,
    EmailRequest,
    Reset,
    VerifiedRegistration,
    complete,
    issue,
)
from app.api.browser_security import Browser
from app.api.errors import APIError
from app.auth import (
    Credentials,
    SafeUser,
    active_session,
    login_user,
    normalize_email,
    token_digest,
)
from app.core.database import get_session
from app.core.logging import logger
from app.google_oauth import (
    EmailProof,
    GoogleIdentity,
    OAuthAttempt,
    Reauthentication,
    authorization_url,
    complete_google_login,
    exchange_code,
    new_attempt,
)
from app.models import AuthSession, User

router = APIRouter(prefix="/auth", tags=["authentication"])
DBSession = Annotated[Session, Depends(get_session)]


class CSRFToken(BaseModel):
    csrf_token: str


def current_user(request: Request, security: Browser, db: DBSession) -> SafeUser:
    with db.begin():
        actor = active_session(db, request.cookies.get(security.session_cookie), security.settings)
    if actor is None:
        raise HTTPException(401)
    return actor


Actor = Annotated[SafeUser, Depends(current_user)]


@router.get("/csrf")
def issue_csrf(request: Request, response: Response, security: Browser) -> CSRFToken:
    origin = request.headers.get("origin")
    if origin is not None and origin not in security.settings.auth_trusted_origins:
        raise APIError(403, "CSRF_REJECTED")
    token = security.csrf_token(request.cookies.get(security.session_cookie))
    security.set_csrf(response, token)
    return CSRFToken(csrf_token=token)


@router.get("/options")
def access_options(request: Request, security: Browser) -> dict[str, bool]:
    enabled = request.app.state.mailer is not None and not security.settings.portfolio_demo
    return {
        "register": enabled and security.settings.auth_registration_enabled,
        "reset": enabled and security.settings.auth_recovery_enabled,
        "google": security.settings.google_oauth_enabled and not security.settings.portfolio_demo,
    }


def _oauth_redirect(security: Browser, target: str = "/") -> RedirectResponse:
    redirect = RedirectResponse(
        url=target,
        status_code=303,
        headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"},
    )
    security.clear_oauth_state(redirect)
    return redirect


def _start(
    request: Request, security: Browser, response: Response, reauth: Reauthentication | None = None
) -> str:
    if not security.settings.google_oauth_enabled or security.settings.portfolio_demo:
        raise APIError(403, "GOOGLE_AUTH_DISABLED")
    security.throttle_google(request)
    attempt = new_attempt(token_digest(request.cookies.get(security.session_cookie)), reauth)
    security.google.attempts.put(attempt.state, attempt, attempt.expires_at)
    security.set_oauth_state(response, attempt.state)
    response.headers["Cache-Control"] = "no-store"
    return authorization_url(security.settings, attempt)


@router.get("/google/start")
def google_start(request: Request, security: Browser) -> RedirectResponse:
    response = RedirectResponse("/", status_code=302)
    response.headers["location"] = _start(request, security, response)
    return response


class GoogleReauth(BaseModel):
    space: UUID | None = None


@router.post("/google/reauth")
def google_reauth(
    data: GoogleReauth,
    actor: Actor,
    request: Request,
    response: Response,
    security: Browser,
    db: DBSession,
) -> dict[str, str]:
    if (
        not security.settings.saas_enabled
        or db.scalar(select(User.auth_provider).where(User.id == actor.id)) != "google"
    ):
        raise APIError(403, "ACCESS_DENIED")
    proof = Reauthentication(actor.id, str(data.space or "account"), int(time()))
    return {"url": _start(request, security, response, proof)}


def _finish(
    db: DBSession,
    security: Browser,
    identity: GoogleIdentity,
    attempt: OAuthAttempt,
    response: Response,
) -> str:
    with db.begin():
        if attempt.reauth:
            proof = attempt.reauth
            digest = attempt.session_digest
            user = db.scalar(
                select(User).where(
                    User.id == proof.actor,
                    User.is_active,
                    User.auth_provider == "google",
                    User.external_subject == identity.sub,
                    User.email == identity.email,
                )
            )
            session = db.scalar(
                select(AuthSession).where(
                    AuthSession.token_digest == digest,
                    AuthSession.user_id == proof.actor,
                    AuthSession.revoked_at.is_(None),
                )
            )
            if user is None or session is None or digest is None:
                raise APIError(403, "REAUTH_REQUIRED")
            security.google.confirmations.put(digest.hex(), proof.target, int(time()) + 180)
            return proof.destination + "?reauth=verified"
        actor, token = complete_google_login(
            db, security.settings, identity, attempt.session_digest
        )
    security.set_session(response, token)
    logger.info("security.google_login", extra={"user_id": str(actor.id)})
    return "/"


@router.get("/google/callback")
def google_callback(
    request: Request,
    security: Browser,
    db: DBSession,
    tasks: BackgroundTasks,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
) -> RedirectResponse:
    def failure(reason: str) -> RedirectResponse:
        return _oauth_redirect(security, "/?access=signin&oauth_error=" + reason)

    if not security.settings.google_oauth_enabled or security.settings.portfolio_demo:
        return failure("disabled")
    security.throttle_google(request)
    key = security.read_oauth_state(request.cookies.get(security.oauth_cookie))
    attempt = security.google.attempts.get(key, consume=True) if key else None
    if not attempt or not state or not state.isascii() or not compare_digest(state, attempt.state):
        return failure("invalid_state")
    if error is not None or not code:
        if attempt.reauth:
            return _oauth_redirect(security, attempt.reauth.destination + "?reauth=failed")
        return failure("cancelled")
    try:
        transport = getattr(request.app.state, "google_oauth_transport", None)
        identity = exchange_code(security.settings, code, attempt, transport=transport)
        security.throttle_google(request, subject=identity.sub)
        allowed = security.settings.google_oauth_allowed_emails
        if allowed and identity.email not in allowed:
            raise APIError(403, "ACCESS_DENIED")
        if identity.needs_email:
            delivery: Delivery | None = request.app.state.mailer
            if delivery is None:
                raise APIError(403, "EMAIL_NOT_VERIFIED")
            if not attempt.reauth and not security.settings.auth_registration_enabled:
                with db.begin():
                    if not db.scalar(
                        select(User.id).where(
                            User.auth_provider == "google",
                            User.external_subject == identity.sub,
                            User.is_active,
                            User.email == identity.email,
                        )
                    ):
                        raise APIError(403, "REGISTRATION_DISABLED")
            security.throttle(request, identity.email, registration=True, issuance=True)
            challenge = token_urlsafe(32)
            key = token_urlsafe(32)
            security.google.challenges.put(
                key,
                EmailProof(identity, attempt, sha256(challenge.encode()).digest()),
                attempt.expires_at,
            )
            tasks.add_task(delivery, identity.email, "google", challenge)
            redirect = _oauth_redirect(security, "/?access=google")
            security.set_oauth_state(redirect, key)
            return redirect
        redirect = _oauth_redirect(security)
        redirect.headers["location"] = _finish(db, security, identity, attempt, redirect)
        return redirect
    except APIError as exc:
        if attempt.reauth:
            return _oauth_redirect(security, attempt.reauth.destination + "?reauth=failed")
        mapping = {
            "ACCOUNT_CONFLICT": "account_conflict",
            "ACCOUNT_INACTIVE": "inactive",
            "BETA_FULL": "beta_full",
            "EMAIL_NOT_VERIFIED": "unverified_email",
            "REGISTRATION_DISABLED": "registration_closed",
        }
        return failure(mapping.get(exc.code, "failed"))


class GoogleEmailCode(BaseModel):
    code: Code


@router.post("/google/confirm")
def confirm_google_email(
    data: GoogleEmailCode, request: Request, response: Response, security: Browser, db: DBSession
) -> dict[str, str]:
    security.throttle_google(request)
    key = security.read_oauth_state(request.cookies.get(security.oauth_cookie))
    proof = security.google.challenges.get(key, consume=True) if key else None
    if (
        not security.settings.google_oauth_enabled
        or security.settings.portfolio_demo
        or not proof
        or not compare_digest(proof.digest, sha256(data.code.get_secret_value().encode()).digest())
    ):
        raise APIError(400, "INVALID_EMAIL_CODE")
    security.clear_oauth_state(response)
    return {"path": _finish(db, security, proof.identity, proof.attempt, response)}


def _email(
    request: Request, security: Browser, raw: str, purpose: str, *, issuance: bool = False
) -> str:
    if not access_options(request, security)[purpose]:
        raise APIError(
            403, "REGISTRATION_DISABLED" if purpose == "register" else "RECOVERY_DISABLED"
        )
    email = normalize_email(raw)
    security.throttle(request, email or "", registration=True, issuance=issuance)
    if email is None:
        raise APIError(422, "VALIDATION_ERROR")
    return email


@router.post("/email-code", status_code=204)
def send_code(
    request: Request, data: EmailRequest, security: Browser, db: DBSession, tasks: BackgroundTasks
) -> None:
    email = _email(request, security, data.email, data.purpose, issuance=True)
    code = issue(db, email, data.purpose)
    if code:
        delivery: Delivery = request.app.state.mailer
        tasks.add_task(delivery, email, data.purpose, code)


@router.post("/register", status_code=204)
def register(
    request: Request, data: VerifiedRegistration, security: Browser, db: DBSession
) -> None:
    email = _email(request, security, data.email, "register")
    if "\x00" in data.full_name:
        raise APIError(422, "VALIDATION_ERROR")
    settings = security.settings
    complete(
        db,
        security.passwords,
        email,
        data,
        settings.account_capacity if settings.saas_enabled else None,
    )


@router.post("/reset-password", status_code=204)
def reset_password(request: Request, data: Reset, security: Browser, db: DBSession) -> None:
    email = _email(request, security, data.email, "reset")
    complete(db, security.passwords, email, data)


@router.post("/login")
def login(
    request: Request, response: Response, data: Credentials, security: Browser, db: DBSession
) -> SafeUser:
    email = normalize_email(data.email)
    security.throttle(request, email or "")
    with db.begin():
        authenticated = login_user(
            db,
            security.passwords,
            data,
            request.cookies.get(security.session_cookie),
            security.settings,
            email,
        )
    if authenticated is None:
        raise APIError(401, "INVALID_CREDENTIALS")
    actor, token = authenticated
    rotating = security.session_cookie in request.cookies
    security.set_session(response, token)
    if rotating:
        logger.info(
            "security.session_rotated", extra={"correlation_id": request.state.correlation_id}
        )
    return actor


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response, security: Browser, db: DBSession) -> None:
    with db.begin():
        actor = active_session(
            db, request.cookies.get(security.session_cookie), security.settings, logout=True
        )
    security.clear(response)
    if actor is not None:
        logger.info(
            "security.session_revoked", extra={"correlation_id": request.state.correlation_id}
        )


@router.get("/me")
def me(actor: Actor) -> SafeUser:
    return actor
