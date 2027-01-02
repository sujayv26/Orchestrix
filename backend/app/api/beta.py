"""Email-bound in-app invitations and authenticated account closure."""

from datetime import UTC, datetime, timedelta
from hashlib import sha256
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert

from app.analytics import Pair, report
from app.api.auth_routes import Actor, DBSession
from app.api.browser_security import Browser
from app.api.errors import APIError
from app.auth import active_session, normalize_email, token_digest
from app.models import (
    Activity,
    AuthSession,
    EmailChallenge,
    Invitation,
    Membership,
    User,
    VerifiedEmail,
    Workspace,
)
from app.workspaces import (
    MANAGER_ROLES,
    Role,
    WorkspaceChange,
    add_membership,
    require_workspace,
    revoke_membership,
)


def enabled(security: Browser) -> None:
    if not security.settings.saas_enabled:
        raise APIError(404, "RESOURCE_NOT_FOUND")


router = APIRouter(prefix="/beta", dependencies=[Depends(enabled)])


class Invite(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(max_length=254)
    role: Role


class Confirm(BaseModel):
    password: SecretStr | None = Field(default=None, min_length=1, max_length=128)
    google: bool = False


def admin(db: DBSession, space: UUID, user: UUID) -> Workspace:
    return require_workspace(
        db, space, user, roles=MANAGER_ROLES, administrator=True, lock=True
    ).workspace


def identity(email: str) -> bytes:
    normalized = normalize_email(email)
    if not normalized:
        raise APIError(422, "VALIDATION_ERROR")
    return sha256(normalized.encode()).digest()


@router.get("/inbox")
def inbox(request: Request, actor: Actor, db: DBSession, security: Browser) -> dict[str, object]:
    rows = db.execute(
        select(Invitation, Workspace.name)
        .join(Workspace, Workspace.id == Invitation.workspace_id)
        .where(
            Invitation.recipient == identity(actor.email),
            Invitation.expires_at > func.now(),
            Workspace.archived_at.is_(None),
        )
        .order_by(Invitation.expires_at.desc())
        .limit(50)
    )
    return {
        "google": db.scalar(select(User.auth_provider).where(User.id == actor.id)) == "google",
        "confirmed": security.google.confirmations.get(
            (token_digest(request.cookies.get(security.session_cookie)) or b"").hex()
        ),
        "platform": actor.id in security.settings.platform_admins,
        "invites": [{"id": item.id, "name": name, "role": item.role} for item, name in rows],
    }


@router.post("/spaces/{space}/invite", status_code=204)
def invite(
    space: UUID, data: Invite, actor: Actor, db: DBSession, request: Request, security: Browser
) -> None:
    with db.begin():
        admin(db, space, actor.id)
        if identity(data.email) == identity(actor.email):
            raise APIError(409, "MEMBERSHIP_EXISTS")
        recipient = identity(data.email)
        db.execute(
            delete(Invitation).where(
                or_(
                    Invitation.expires_at <= func.now(),
                    (Invitation.workspace_id == space) & (Invitation.recipient == recipient),
                )
            )
        )
        if (
            db.scalar(select(func.count()).where(Invitation.workspace_id == space)) or 0
        ) >= security.settings.members_per_workspace:
            raise APIError(409, "INVITATION_LIMIT")
        db.add(
            Invitation(
                workspace_id=space,
                recipient=recipient,
                role=data.role,
                sender=actor.id,
                expires_at=datetime.now(UTC) + timedelta(days=7),
            )
        )
        WorkspaceChange(actor.id, UUID(request.state.correlation_id)).audit(
            db, space, "invitation.created", space, {"role": data.role}
        )


@router.post("/spaces/{space}/cancel", status_code=204)
def cancel(space: UUID, data: Invite, actor: Actor, db: DBSession) -> None:
    with db.begin():
        admin(db, space, actor.id)
        db.execute(
            delete(Invitation).where(
                Invitation.workspace_id == space, Invitation.recipient == identity(data.email)
            )
        )


@router.post("/join/{invite_id}", status_code=204)
def join(invite_id: UUID, actor: Actor, db: DBSession, request: Request) -> None:
    with db.begin():
        query = select(Invitation).where(
            Invitation.id == invite_id,
            Invitation.recipient == identity(actor.email),
            Invitation.expires_at > func.clock_timestamp(),
        )
        item = db.scalar(query)
        if not item:
            raise APIError(404, "RESOURCE_NOT_FOUND")
        admin(db, item.workspace_id, item.sender)
        if db.scalar(query.with_for_update()) is None:
            raise APIError(404, "RESOURCE_NOT_FOUND")
        change = WorkspaceChange(actor.id, UUID(request.state.correlation_id))
        add_membership(db, change, item.workspace_id, actor.id, Role(item.role))
        db.delete(item)


def authenticate(
    db: DBSession, actor: Actor, data: Confirm, security: Browser, request: Request, target: str
) -> User:
    security.throttle(request, actor.email)
    user = db.scalar(select(User).where(User.id == actor.id, User.is_active).with_for_update())
    if user and user.auth_provider == "google":
        raw = request.cookies.get(security.session_cookie)
        digest = token_digest(raw)
        current = active_session(db, raw, security.settings)
        if (
            not security.settings.google_oauth_enabled
            or not data.google
            or data.password
            or current is None
            or current.id != actor.id
            or digest is None
            or security.google.confirmations.get(digest.hex(), consume=True) != target
        ):
            raise APIError(403, "REAUTH_REQUIRED")
        return user
    if (
        not user
        or not data.password
        or not security.passwords.verify(user.password_hash, data.password)
    ):
        raise APIError(403, "INVALID_CREDENTIALS")
    return user


@router.delete("/spaces/{space}", status_code=204)
def close_space(
    space: UUID, data: Confirm, actor: Actor, db: DBSession, request: Request, security: Browser
) -> None:
    with db.begin():
        workspace = admin(db, space, actor.id)
        authenticate(db, actor, data, security, request, str(space))
        workspace.archived_at = datetime.now(UTC)
        workspace.name = "Deleted workspace"
        workspace.description = None
        db.execute(delete(Invitation).where(Invitation.workspace_id == space))
        db.execute(
            update(Membership)
            .where(Membership.workspace_id == space, Membership.revoked_at.is_(None))
            .values(revoked_at=func.clock_timestamp(), is_workspace_admin=False)
        )
        WorkspaceChange(actor.id, UUID(request.state.correlation_id)).audit(
            db, space, "workspace.closed", space, {}
        )


@router.delete("/account", status_code=204)
def close_account(
    data: Confirm,
    actor: Actor,
    db: DBSession,
    request: Request,
    response: Response,
    security: Browser,
) -> None:
    with db.begin():
        user = authenticate(db, actor, data, security, request, "account")
        change = WorkspaceChange(actor.id, UUID(request.state.correlation_id))
        spaces = db.scalars(
            select(Workspace)
            .join(Membership, Membership.workspace_id == Workspace.id)
            .where(
                Membership.user_id == actor.id,
                Membership.revoked_at.is_(None),
                Workspace.archived_at.is_(None),
            )
            .order_by(Workspace.id)
            .with_for_update(of=Workspace)
        ).all()
        for space in spaces:
            member = db.get(Membership, (space.id, actor.id))
            if member and member.revoked_at is None:
                revoke_membership(db, change, member)
        digest = identity(actor.email)
        db.execute(
            delete(Invitation).where(
                or_(Invitation.sender == actor.id, Invitation.recipient == digest)
            )
        )
        db.execute(delete(EmailChallenge).where(EmailChallenge.identity == digest))
        db.execute(delete(Activity).where(Activity.actor == actor.id, Activity.kind == "pilot"))
        db.execute(delete(VerifiedEmail).where(VerifiedEmail.user_id == actor.id))
        db.execute(delete(AuthSession).where(AuthSession.user_id == actor.id))
        user.email = f"deleted-{uuid4().hex}@invalid"
        user.full_name = "Deleted user"
        user.password_hash = None
        user.auth_provider = None
        user.external_subject = None
        user.is_active = False
    security.clear(response)


@router.get("/analytics")
def analytics(
    actor: Actor,
    db: DBSession,
    security: Browser,
    days: Literal["7", "30", "90"] = "30",
    space: UUID | None = None,
) -> dict[str, object]:
    with db.begin():
        db.connection(execution_options={"isolation_level": "REPEATABLE READ"})
        if space:
            require_workspace(db, space, actor.id, roles=MANAGER_ROLES, administrator=True)
        elif actor.id not in security.settings.platform_admins:
            raise APIError(403, "PLATFORM_ADMIN_REQUIRED")
        return report(db, security.settings, space, int(days))


@router.post("/spaces/{space}/pilot", status_code=204)
def pilot(space: UUID, data: Pair, actor: Actor, db: DBSession) -> None:
    from uuid import uuid5

    with db.begin():
        require_workspace(db, space, actor.id, lock=True)
        key = uuid5(space, str(actor.id) + str(data.key))
        db.execute(
            insert(Activity)
            .values(
                id=key,
                actor=actor.id,
                space=space,
                kind="pilot",
                outcome="completed",
                measurements=data.model_dump(mode="json"),
            )
            .on_conflict_do_nothing()
        )
