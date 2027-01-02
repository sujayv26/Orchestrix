"""Cookie-based authentication endpoints and current-user dependency."""

from hmac import compare_digest
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.account_access import Delivery, EmailRequest, Reset, VerifiedRegistration, complete, issue
from app.api.browser_security import Browser
from app.api.errors import APIError
from app.auth import (
    Credentials,
    SafeUser,
    active_session,
    login_user,
    normalize_email,
)
from app.core.database import get_session
from app.core.logging import logger
from app.google_oauth import (
    OAuthAttempt,
    authorization_url,
    complete_google_login,
    exchange_code,
    new_attempt,
)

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


def _oauth_redirect(security: Browser, error: str | None = None) -> RedirectResponse:
    target = f"/?access=signin&oauth_error={error}" if error else "/"
    redirect = RedirectResponse(url=target, status_code=303)
    security.clear_oauth_state(redirect)
    return redirect


@router.get("/google/start")
def google_start(request: Request, security: Browser) -> RedirectResponse:
    if not security.settings.google_oauth_enabled or security.settings.portfolio_demo:
        raise APIError(403, "GOOGLE_AUTH_DISABLED")
    security.throttle(request, "google:start")
    attempt = new_attempt()
    redirect = RedirectResponse(url=authorization_url(security.settings, attempt), status_code=302)
    security.set_oauth_state(redirect, attempt.encode())
    return redirect


@router.get("/google/callback")
def google_callback(
    request: Request,
    security: Browser,
    db: DBSession,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
) -> RedirectResponse:
    if not security.settings.google_oauth_enabled or security.settings.portfolio_demo:
        return _oauth_redirect(security, "disabled")
    if error is not None or not code or not state:
        return _oauth_redirect(security, "cancelled")
    security.throttle(request, "google:callback")
    signed = security.read_oauth_state(request.cookies.get(security.oauth_cookie))
    attempt = OAuthAttempt.decode(signed) if signed else None
    if attempt is None or not compare_digest(state, attempt.state):
        return _oauth_redirect(security, "invalid_state")
    try:
        transport = getattr(request.app.state, "google_oauth_transport", None)
        identity = exchange_code(security.settings, code, attempt, transport=transport)
        with db.begin():
            actor, token = complete_google_login(
                db,
                security.settings,
                identity,
                request.cookies.get(security.session_cookie),
            )
    except APIError as exc:
        mapping = {
            "ACCOUNT_CONFLICT": "account_conflict",
            "ACCOUNT_INACTIVE": "inactive",
            "BETA_FULL": "beta_full",
            "EMAIL_NOT_VERIFIED": "unverified_email",
            "REGISTRATION_DISABLED": "registration_closed",
        }
        return _oauth_redirect(security, mapping.get(exc.code, "failed"))
    redirect = _oauth_redirect(security)
    security.set_session(redirect, token)
    logger.info(
        "security.google_login",
        extra={"correlation_id": request.state.correlation_id, "user_id": str(actor.id)},
    )
    return redirect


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
