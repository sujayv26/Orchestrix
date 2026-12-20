"""Cookie-based authentication endpoints and current-user dependency."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.browser_security import Browser
from app.api.errors import APIError
from app.auth import (
    Credentials,
    Registration,
    SafeUser,
    active_session,
    login_user,
    normalize_email,
    register_user,
)
from app.core.database import get_session
from app.core.logging import logger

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


@router.post("/register", status_code=204)
def register(request: Request, data: Registration, security: Browser, db: DBSession) -> None:
    if not security.settings.auth_registration_enabled:
        raise APIError(403, "REGISTRATION_DISABLED")
    email = normalize_email(data.email)
    security.throttle(request, email or "", registration=True)
    if email is None or "\x00" in data.full_name:
        raise APIError(422, "VALIDATION_ERROR")
    with db.begin():
        register_user(db, security.passwords, data, email)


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
