"""Project permissions, plan versioning and atomic mutations."""

import re
from collections.abc import Collection, Sequence
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.orm import Session

from app.api.errors import APIError
from app.models import Project, SampleProject
from app.plans import repository
from app.plans.schemas import (
    PageMeta,
    PlanPage,
    ProjectCreate,
    ProjectPatch,
    ProjectQuery,
    ProjectView,
)
from app.workspaces import (
    CONTRIBUTOR_ROLES,
    MANAGER_ROLES,
    READ_ROLES,
    Role,
    WorkspaceChange,
    require_workspace,
)

MAX_PROJECT_VERSION = (1 << 63) - 1
_VERSION = re.compile(r"[0-9]{1,19}")


def expected_project_version(precondition: Sequence[str]) -> int:
    if not precondition:
        raise APIError(422, "MISSING_PROJECT_VERSION")
    if len(precondition) != 1 or not _VERSION.fullmatch(precondition[0]):
        raise APIError(422, "INVALID_PROJECT_VERSION")
    expected = int(precondition[0])
    if not 1 <= expected <= MAX_PROJECT_VERSION:
        raise APIError(422, "INVALID_PROJECT_VERSION")
    return expected


def check_project_version(project: Project, expected: int) -> None:
    if expected != project.version:
        raise APIError(
            409, "VERSION_CONFLICT", details={"current_project_version": project.version}
        )


def authorized_project(
    db: Session,
    project_id: UUID,
    actor_id: UUID,
    *,
    roles: Collection[Role] = READ_ROLES,
    lock: bool = False,
    include_archived: bool = False,
) -> Project:
    """Treat the initial workspace lookup as a hint and recheck scope after locking."""
    workspace_id = repository.project_workspace(db, project_id)
    if workspace_id is None:
        raise APIError(404, "RESOURCE_NOT_FOUND")
    require_workspace(db, workspace_id, actor_id, roles=roles, lock=lock)
    project = repository.find_project(db, project_id, workspace_id, lock=lock)
    if project is None or (project.archived_at is not None and not include_archived):
        raise APIError(404, "RESOURCE_NOT_FOUND")
    return project


def lock_versioned_project(
    db: Session,
    project_id: UUID,
    actor_id: UUID,
    precondition: Sequence[str],
    *,
    roles: Collection[Role] = MANAGER_ROLES,
) -> Project:
    project = authorized_project(
        db,
        project_id,
        actor_id,
        roles=roles,
        lock=True,
        include_archived=True,
    )
    check_project_version(project, expected_project_version(precondition))
    return project


def lock_editable_plan(
    db: Session, project_id: UUID, actor_id: UUID, precondition: Sequence[str]
) -> Project:
    """Lock an existing plan for task or dependency edits by a contributor or manager."""
    project = lock_versioned_project(
        db, project_id, actor_id, precondition, roles=CONTRIBUTOR_ROLES
    )
    if project.archived_at is not None:
        raise APIError(409, "PROJECT_ARCHIVED")
    return project


def _project_values(project: Project) -> dict[str, object]:
    return {
        "name": project.name,
        "description": project.description,
        "status": project.status,
        "archived_at": project.archived_at.isoformat() if project.archived_at is not None else None,
    }


def increment_project_version(project: Project) -> int:
    previous = project.version
    if previous == MAX_PROJECT_VERSION:
        raise APIError(409, "PROJECT_VERSION_LIMIT")
    project.version += 1
    return previous


def record_plan_change(
    db: Session,
    actor: WorkspaceChange,
    project: Project,
    action: str,
    entity_id: UUID,
    before: dict[str, object] | None,
    after: dict[str, object] | None,
) -> None:
    """Stage one version increment and its audit event inside the caller's transaction."""
    previous = increment_project_version(project)
    actor.audit(
        db,
        project.workspace_id,
        action,
        entity_id,
        {
            "before": before,
            "after": after,
            "project_version_before": previous,
            "project_version_after": project.version,
        },
        project_id=project.id,
    )


def create_project(
    db: Session,
    workspace_id: UUID,
    change: WorkspaceChange,
    data: ProjectCreate,
) -> ProjectView:
    with db.begin():
        require_workspace(db, workspace_id, change.actor_id, roles=MANAGER_ROLES, lock=True)
        if data.sample:
            data = ProjectCreate(
                name="Sample - Checkout release",
                description="Synthetic onboarding project. Explore Authentication in Dependencies.",
                sample=True,
            )
        project = Project(
            workspace_id=workspace_id,
            created_by=change.actor_id,
            name=data.name,
            description=data.description,
            status=data.status,
        )
        db.add(project)
        db.flush()
        change.audit(
            db,
            workspace_id,
            "project.created",
            project.id,
            {
                "before": None,
                "after": _project_values(project),
                "project_version_before": None,
                "project_version_after": project.version,
            },
            project_id=project.id,
        )
        if data.sample:
            db.add(SampleProject(project_id=project.id))
            # The new plan is private to this transaction. Reuse the normal staging rules.
            from app.plans.sample import populate_sample

            populate_sample(db, project, change)
        return ProjectView.model_validate(project)


def edit_project(
    db: Session,
    project_id: UUID,
    change: WorkspaceChange,
    precondition: Sequence[str],
    data: ProjectPatch,
) -> ProjectView:
    with db.begin():
        project = lock_versioned_project(db, project_id, change.actor_id, precondition)
        if project.archived_at is not None:
            raise APIError(409, "PROJECT_ARCHIVED")
        before = _project_values(project)
        if data.name is not None:
            project.name = data.name
        if data.status is not None:
            project.status = data.status
        if "description" in data.model_fields_set:
            project.description = data.description
        after = _project_values(project)
        if before != after:
            record_plan_change(db, change, project, "project.updated", project.id, before, after)
            db.flush()
        return ProjectView.model_validate(project)


def archive_project(
    db: Session,
    project_id: UUID,
    change: WorkspaceChange,
    precondition: Sequence[str],
) -> int:
    with db.begin():
        project = lock_versioned_project(db, project_id, change.actor_id, precondition)
        if project.archived_at is None:
            before = _project_values(project)
            project.archived_at = datetime.now(UTC)
            project.status = "archived"
            record_plan_change(
                db,
                change,
                project,
                "project.archived",
                project.id,
                before,
                _project_values(project),
            )
        return project.version


def get_project(
    db: Session,
    project_id: UUID,
    actor_id: UUID,
    *,
    include_archived: bool,
) -> ProjectView:
    with db.begin():
        project = authorized_project(db, project_id, actor_id, include_archived=include_archived)
        return ProjectView.model_validate(project)


def list_projects(
    db: Session,
    workspace_id: UUID,
    actor_id: UUID,
    filters: ProjectQuery,
) -> PlanPage[ProjectView]:
    with db.begin():
        require_workspace(db, workspace_id, actor_id)
        items, cursor = repository.list_projects(db, workspace_id, filters)
        return PlanPage[ProjectView](
            data=[ProjectView.model_validate(item) for item in items],
            meta=PageMeta(next_cursor=cursor),
        )
