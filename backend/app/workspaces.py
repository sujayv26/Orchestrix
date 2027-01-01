"""Workspace policies and transactional administration services."""

from collections.abc import Collection
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.api.errors import APIError
from app.models import Invitation, Membership, Project, Task, User, Workspace
from app.workspace_models import WorkspaceAuditEvent


class Role(StrEnum):
    MANAGER = "manager"
    CONTRIBUTOR = "contributor"
    VIEWER = "viewer"


READ_ROLES = frozenset(Role)
CONTRIBUTOR_ROLES = frozenset({Role.MANAGER, Role.CONTRIBUTOR})
MANAGER_ROLES = frozenset({Role.MANAGER})


@dataclass(frozen=True)
class WorkspaceAccess:
    workspace: Workspace
    membership: Membership


def list_accessible_workspaces(
    db: Session, actor_id: UUID, after: UUID | None, limit: int
) -> list[WorkspaceAccess]:
    query = (
        select(Workspace, Membership)
        .join(Membership, Membership.workspace_id == Workspace.id)
        .join(User, User.id == Membership.user_id)
        .where(
            Membership.user_id == actor_id,
            Membership.revoked_at.is_(None),
            Workspace.archived_at.is_(None),
            User.is_active.is_(True),
        )
        .order_by(Workspace.id)
        .limit(limit)
    )
    if after is not None:
        query = query.where(Workspace.id > after)
    return [WorkspaceAccess(workspace, membership) for workspace, membership in db.execute(query)]


def require_workspace(
    db: Session,
    workspace_id: UUID,
    actor_id: UUID,
    *,
    roles: Collection[Role] = READ_ROLES,
    administrator: bool = False,
    lock: bool = False,
) -> WorkspaceAccess:
    """Resolve live membership and optionally take the workspace write lock first."""
    workspace_query = select(Workspace).where(
        Workspace.id == workspace_id, Workspace.archived_at.is_(None)
    )
    if lock:
        workspace_query = workspace_query.with_for_update()
    workspace = db.scalar(workspace_query)
    if workspace is None:
        raise APIError(404, "RESOURCE_NOT_FOUND")
    membership = db.scalar(
        select(Membership)
        .join(User, User.id == Membership.user_id)
        .where(
            Membership.workspace_id == workspace.id,
            Membership.user_id == actor_id,
            Membership.revoked_at.is_(None),
            User.is_active.is_(True),
        )
        .execution_options(populate_existing=True)
    )
    if membership is None:
        raise APIError(404, "RESOURCE_NOT_FOUND")
    if membership.role not in roles or (administrator and not membership.is_workspace_admin):
        raise APIError(403, "ACCESS_DENIED")
    return WorkspaceAccess(workspace, membership)


def require_project(db: Session, access: WorkspaceAccess, project_id: UUID) -> Project:
    project = db.scalar(
        select(Project).where(
            Project.id == project_id,
            Project.workspace_id == access.workspace.id,
            Project.archived_at.is_(None),
        )
    )
    if project is None:
        raise APIError(404, "RESOURCE_NOT_FOUND")
    return project


def require_task(db: Session, access: WorkspaceAccess, project_id: UUID, task_id: UUID) -> Task:
    project = require_project(db, access, project_id)
    task = db.scalar(
        select(Task).where(
            Task.id == task_id,
            Task.project_id == project.id,
            Task.workspace_id == access.workspace.id,
            Task.archived_at.is_(None),
        )
    )
    if task is None:
        raise APIError(404, "RESOURCE_NOT_FOUND")
    return task


@dataclass(frozen=True)
class WorkspaceChange:
    actor_id: UUID
    correlation_id: UUID

    def audit(
        self,
        db: Session,
        workspace_id: UUID,
        action: str,
        entity_id: UUID,
        details: dict[str, object],
        *,
        project_id: UUID | None = None,
        proposal_id: UUID | None = None,
        decision_id: UUID | None = None,
    ) -> WorkspaceAuditEvent:
        event = WorkspaceAuditEvent(
            workspace_id=workspace_id,
            project_id=project_id,
            actor_id=self.actor_id,
            correlation_id=self.correlation_id,
            action=action,
            entity_id=entity_id,
            details=details,
            proposal_id=proposal_id,
            decision_id=decision_id,
        )
        db.add(event)
        return event


def create_workspace(
    db: Session,
    change: WorkspaceChange,
    name: str,
    description: str | None,
) -> WorkspaceAccess:
    if (
        db.scalar(
            select(User.id)
            .where(User.id == change.actor_id, User.is_active.is_(True))
            .with_for_update()
        )
        is None
    ):
        raise APIError(401, "AUTHENTICATION_REQUIRED")
    workspace = Workspace(name=name, description=description, created_by=change.actor_id)
    db.add(workspace)
    db.flush()
    membership = Membership(
        workspace_id=workspace.id,
        user_id=change.actor_id,
        role=Role.MANAGER,
        is_workspace_admin=True,
    )
    db.add(membership)
    change.audit(
        db, workspace.id, "workspace.created", workspace.id, {"creator_role": Role.MANAGER}
    )
    return WorkspaceAccess(workspace, membership)


def active_target(db: Session, user_id: UUID) -> User:
    user = db.scalar(select(User).where(User.id == user_id, User.is_active.is_(True)))
    if user is None:
        raise APIError(404, "RESOURCE_NOT_FOUND")
    return user


def require_membership(db: Session, workspace_id: UUID, user_id: UUID) -> Membership:
    membership = db.get(Membership, (workspace_id, user_id))
    if membership is None or membership.revoked_at is not None:
        raise APIError(404, "RESOURCE_NOT_FOUND")
    return membership


def _state(membership: Membership) -> dict[str, object]:
    return {
        "role": membership.role,
        "administrator": membership.is_workspace_admin,
        "revoked": membership.revoked_at is not None,
    }


def add_membership(
    db: Session, change: WorkspaceChange, workspace_id: UUID, user_id: UUID, role: Role
) -> tuple[Membership, User]:
    user = active_target(db, user_id)
    membership = db.get(Membership, (workspace_id, user_id))
    before = None
    if membership is None:
        membership = Membership(
            workspace_id=workspace_id, user_id=user_id, role=role, is_workspace_admin=False
        )
        db.add(membership)
    elif membership.revoked_at is None:
        raise APIError(409, "MEMBERSHIP_EXISTS")
    else:
        before = _state(membership)
        membership.revoked_at = None
        membership.role = role
        membership.is_workspace_admin = False
    change.audit(
        db,
        workspace_id,
        "membership.added",
        user_id,
        {
            "before": before,
            "after": _state(membership),
        },
    )
    return membership, user


def _require_another_admin(db: Session, membership: Membership) -> None:
    if not membership.is_workspace_admin:
        return
    # Reinstating an admin must never revive invitations issued under an old grant.
    db.execute(
        delete(Invitation).where(
            Invitation.workspace_id == membership.workspace_id,
            Invitation.sender == membership.user_id,
        )
    )
    other = db.scalar(
        select(Membership.user_id)
        .join(User, User.id == Membership.user_id)
        .where(
            Membership.workspace_id == membership.workspace_id,
            Membership.user_id != membership.user_id,
            Membership.is_workspace_admin.is_(True),
            Membership.role == Role.MANAGER,
            Membership.revoked_at.is_(None),
            User.is_active.is_(True),
        )
        .limit(1)
    )
    if other is None:
        raise APIError(409, "LAST_WORKSPACE_ADMIN")


def _clear_assignments(db: Session, change: WorkspaceChange, membership: Membership) -> None:
    workspace_id = membership.workspace_id
    affected = (
        Task.workspace_id == workspace_id,
        Task.assigned_to == membership.user_id,
        Task.archived_at.is_(None),
    )
    projects = db.scalars(
        select(Project)
        .where(
            Project.workspace_id == workspace_id,
            Project.id.in_(select(Task.project_id).where(*affected)),
        )
        .order_by(Project.id)
        .with_for_update()
    ).all()
    for project in projects:
        tasks = db.scalars(
            select(Task)
            .where(Task.project_id == project.id, *affected)
            .order_by(Task.id)
            .with_for_update()
        ).all()
        if tasks:
            project.version += 1
        for task in tasks:
            change.audit(
                db,
                workspace_id,
                "task.assignment_cleared",
                task.id,
                {
                    "before": {"assigned_to": str(membership.user_id)},
                    "after": {"assigned_to": None},
                    "project_version": project.version,
                    "project_version_before": project.version - 1,
                    "project_version_after": project.version,
                },
                project_id=project.id,
            )
            task.assigned_to = None


def change_role(db: Session, change: WorkspaceChange, membership: Membership, role: Role) -> None:
    if membership.role == role:
        return
    before = _state(membership)
    if role != Role.MANAGER:
        _require_another_admin(db, membership)
        membership.is_workspace_admin = False
    if role == Role.VIEWER:
        _clear_assignments(db, change, membership)
    membership.role = role
    change.audit(
        db,
        membership.workspace_id,
        "membership.role_changed",
        membership.user_id,
        {
            "before": before,
            "after": _state(membership),
        },
    )


def change_grant(db: Session, change: WorkspaceChange, membership: Membership, grant: bool) -> None:
    if grant:
        active_target(db, membership.user_id)
        if membership.role != Role.MANAGER:
            raise APIError(409, "ADMIN_REQUIRES_MANAGER")
    if membership.is_workspace_admin == grant:
        return
    before = _state(membership)
    if not grant:
        _require_another_admin(db, membership)
    membership.is_workspace_admin = grant
    change.audit(
        db,
        membership.workspace_id,
        "membership.grant_changed",
        membership.user_id,
        {
            "before": before,
            "after": _state(membership),
        },
    )


def revoke_membership(db: Session, change: WorkspaceChange, membership: Membership) -> None:
    before = _state(membership)
    _require_another_admin(db, membership)
    _clear_assignments(db, change, membership)
    membership.is_workspace_admin = False
    membership.revoked_at = datetime.now(UTC)
    change.audit(
        db,
        membership.workspace_id,
        "membership.revoked",
        membership.user_id,
        {
            "before": before,
            "after": _state(membership),
        },
    )
