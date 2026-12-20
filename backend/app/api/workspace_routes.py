"""Workspace management endpoints with transaction-scoped administration."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, ConfigDict, StringConstraints, field_validator
from sqlalchemy import select

from app import workspaces
from app.api.auth_routes import Actor, DBSession
from app.api.errors import APIError
from app.core.logging import logger
from app.models import Membership, Project, Task, User, Workspace
from app.workspaces import (
    CONTRIBUTOR_ROLES,
    MANAGER_ROLES,
    Role,
    WorkspaceAccess,
    WorkspaceChange,
    require_workspace,
)

router = APIRouter(prefix="/workspaces", tags=["workspaces"])
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)]
Description = Annotated[str, StringConstraints(max_length=2000)]
Limit = Annotated[int, Query(ge=1, le=100)]


class WorkspaceInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: Name
    description: Description | None = None

    @field_validator("name", "description")
    @classmethod
    def validate_text(cls, value: str | None) -> str | None:
        if value is not None and "\x00" in value:
            raise ValueError("Text contains an invalid character")
        return value


class WorkspacePatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: Name | None = None
    description: Description | None = None


class MembershipRole(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: Role


class MembershipInput(MembershipRole):
    user_id: UUID


class WorkspaceView(BaseModel):
    id: UUID
    name: str
    description: str | None
    role: Role
    is_workspace_admin: bool


class MemberView(BaseModel):
    user_id: UUID
    full_name: str
    role: Role
    is_workspace_admin: bool
    is_active: bool


def _view(workspace: Workspace, membership: Membership) -> WorkspaceView:
    return WorkspaceView(
        id=workspace.id,
        name=workspace.name,
        description=workspace.description,
        role=Role(membership.role),
        is_workspace_admin=membership.is_workspace_admin,
    )


def _member(membership: Membership, user: User) -> MemberView:
    return MemberView(
        user_id=user.id,
        full_name=user.full_name,
        role=Role(membership.role),
        is_workspace_admin=membership.is_workspace_admin,
        is_active=user.is_active,
    )


def workspace_reader(workspace_id: UUID, actor: Actor, db: DBSession) -> WorkspaceAccess:
    return require_workspace(db, workspace_id, actor.id)


def workspace_manager(workspace_id: UUID, actor: Actor, db: DBSession) -> WorkspaceAccess:
    return require_workspace(db, workspace_id, actor.id, roles=MANAGER_ROLES)


def workspace_contributor(workspace_id: UUID, actor: Actor, db: DBSession) -> WorkspaceAccess:
    return require_workspace(db, workspace_id, actor.id, roles=CONTRIBUTOR_ROLES)


def workspace_administrator(workspace_id: UUID, actor: Actor, db: DBSession) -> WorkspaceAccess:
    return require_workspace(db, workspace_id, actor.id, roles=MANAGER_ROLES, administrator=True)


WorkspaceReader = Annotated[WorkspaceAccess, Depends(workspace_reader)]


def workspace_project(project_id: UUID, access: WorkspaceReader, db: DBSession) -> Project:
    return workspaces.require_project(db, access, project_id)


def workspace_task(project_id: UUID, task_id: UUID, access: WorkspaceReader, db: DBSession) -> Task:
    return workspaces.require_task(db, access, project_id, task_id)


def _change(request: Request, actor: Actor) -> WorkspaceChange:
    return WorkspaceChange(actor.id, UUID(request.state.correlation_id))


def _log(change: WorkspaceChange, event: str) -> None:
    logger.info(event, extra={"correlation_id": str(change.correlation_id)})


def _locked_admin(db: DBSession, workspace_id: UUID, actor: Actor) -> WorkspaceAccess:
    return workspaces.require_workspace(
        db, workspace_id, actor.id, roles=MANAGER_ROLES, administrator=True, lock=True
    )


@router.post("", status_code=201)
def create(request: Request, data: WorkspaceInput, actor: Actor, db: DBSession) -> WorkspaceView:
    change = _change(request, actor)
    with db.begin():
        access = workspaces.create_workspace(db, change, data.name, data.description)
        result = _view(access.workspace, access.membership)
    _log(change, "security.workspace_created")
    return result


@router.get("")
def list_workspaces(
    actor: Actor,
    db: DBSession,
    after: UUID | None = None,
    limit: Limit = 50,
) -> list[WorkspaceView]:
    query = (
        select(Workspace, Membership)
        .join(Membership, Membership.workspace_id == Workspace.id)
        .join(User, User.id == Membership.user_id)
        .where(
            Membership.user_id == actor.id,
            Membership.revoked_at.is_(None),
            Workspace.archived_at.is_(None),
            User.is_active.is_(True),
        )
        .order_by(Workspace.id)
        .limit(limit)
    )
    if after is not None:
        query = query.where(Workspace.id > after)
    return [_view(workspace, membership) for workspace, membership in db.execute(query)]


@router.get("/{workspace_id}")
def get_workspace(access: WorkspaceReader) -> WorkspaceView:
    return _view(access.workspace, access.membership)


@router.patch("/{workspace_id}")
def update_workspace(
    request: Request,
    workspace_id: UUID,
    data: WorkspacePatch,
    actor: Actor,
    db: DBSession,
) -> WorkspaceView:
    change = _change(request, actor)
    fields = data.model_fields_set
    if (
        not fields
        or ("name" in fields and data.name is None)
        or any(value is not None and "\x00" in value for value in (data.name, data.description))
    ):
        raise APIError(422, "VALIDATION_ERROR")
    with db.begin():
        access = _locked_admin(db, workspace_id, actor)
        if data.name is not None:
            access.workspace.name = data.name
        if "description" in fields:
            access.workspace.description = data.description
        change.audit(
            db, workspace_id, "workspace.updated", workspace_id, {"fields": sorted(fields)}
        )
        result = _view(access.workspace, access.membership)
    _log(change, "security.workspace_updated")
    return result


@router.get("/{workspace_id}/members")
def list_members(
    access: Annotated[WorkspaceAccess, Depends(workspace_administrator)],
    db: DBSession,
    after: UUID | None = None,
    limit: Limit = 50,
) -> list[MemberView]:
    query = (
        select(Membership, User)
        .join(User, User.id == Membership.user_id)
        .where(Membership.workspace_id == access.workspace.id, Membership.revoked_at.is_(None))
        .order_by(Membership.user_id)
        .limit(limit)
    )
    if after is not None:
        query = query.where(Membership.user_id > after)
    return [_member(membership, user) for membership, user in db.execute(query)]


@router.post("/{workspace_id}/members", status_code=201)
def add_member(
    request: Request,
    workspace_id: UUID,
    data: MembershipInput,
    actor: Actor,
    db: DBSession,
) -> MemberView:
    change = _change(request, actor)
    with db.begin():
        _locked_admin(db, workspace_id, actor)
        membership, user = workspaces.add_membership(
            db, change, workspace_id, data.user_id, data.role
        )
        result = _member(membership, user)
    _log(change, "security.membership_added")
    return result


@router.patch("/{workspace_id}/members/{user_id}")
def update_member(
    request: Request,
    workspace_id: UUID,
    user_id: UUID,
    data: MembershipRole,
    actor: Actor,
    db: DBSession,
) -> MemberView:
    change = _change(request, actor)
    with db.begin():
        _locked_admin(db, workspace_id, actor)
        membership = workspaces.require_membership(db, workspace_id, user_id)
        user = workspaces.active_target(db, user_id)
        workspaces.change_role(db, change, membership, data.role)
        result = _member(membership, user)
    _log(change, "security.membership_role_updated")
    return result


@router.delete("/{workspace_id}/members/{user_id}", status_code=204)
def remove_member(
    request: Request,
    workspace_id: UUID,
    user_id: UUID,
    actor: Actor,
    db: DBSession,
) -> None:
    change = _change(request, actor)
    with db.begin():
        _locked_admin(db, workspace_id, actor)
        membership = workspaces.require_membership(db, workspace_id, user_id)
        workspaces.revoke_membership(db, change, membership)
    _log(change, "security.membership_revoked")


def _update_grant(
    request: Request,
    workspace_id: UUID,
    user_id: UUID,
    actor: Actor,
    db: DBSession,
    grant: bool,
) -> None:
    change = _change(request, actor)
    with db.begin():
        _locked_admin(db, workspace_id, actor)
        membership = workspaces.require_membership(db, workspace_id, user_id)
        workspaces.change_grant(db, change, membership, grant)
    _log(change, "security.membership_grant_updated")


@router.put("/{workspace_id}/members/{user_id}/administrator", status_code=204)
def grant_admin(
    request: Request, workspace_id: UUID, user_id: UUID, actor: Actor, db: DBSession
) -> None:
    _update_grant(request, workspace_id, user_id, actor, db, True)


@router.delete("/{workspace_id}/members/{user_id}/administrator", status_code=204)
def revoke_admin(
    request: Request, workspace_id: UUID, user_id: UUID, actor: Actor, db: DBSession
) -> None:
    _update_grant(request, workspace_id, user_id, actor, db, False)
