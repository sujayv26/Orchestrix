"""Versioned task edits and bounded project summaries."""

from collections.abc import Sequence
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.orm import Session

from app.api.errors import APIError
from app.models import Project, Task
from app.plans import task_repository
from app.plans.schemas import PageMeta, PlanPage, PlanResult, VersionMeta
from app.plans.service import authorized_project, lock_editable_plan, record_plan_change
from app.plans.task_schemas import (
    EligibleAssignee,
    TaskCounts,
    TaskCreate,
    TaskPatch,
    TaskQuery,
    TaskStatus,
    TaskView,
    WorkspaceCounts,
)
from app.workspaces import CONTRIBUTOR_ROLES, WorkspaceChange, require_workspace


def _dates(start: datetime | None, due: datetime | None) -> None:
    if start is not None and due is not None and due < start:
        raise APIError(422, "INVALID_TASK_DATES")


def _assignee(db: Session, project: Project, assignee: UUID | None) -> None:
    if assignee is not None and not task_repository.eligible_assignee(
        db, project.workspace_id, assignee
    ):
        raise APIError(422, "INELIGIBLE_ASSIGNEE")


def _task(
    db: Session,
    project: Project,
    task_id: UUID,
    *,
    include_archived: bool,
    lock: bool = False,
) -> Task:
    task = task_repository.find_task(db, project, task_id, lock=lock)
    if task is None or (task.archived_at is not None and not include_archived):
        raise APIError(404, "RESOURCE_NOT_FOUND")
    return task


def _iso(value: datetime | None) -> str | None:
    return value.astimezone(UTC).isoformat() if value is not None else None


def task_values(task: Task) -> dict[str, object]:
    return {
        "title": task.title,
        "description": task.description,
        "status": task.status,
        "priority": task.priority,
        "assigned_to": str(task.assigned_to) if task.assigned_to else None,
        "start_at": _iso(task.start_at),
        "due_at": _iso(task.due_at),
        "duration_minutes": task.duration_minutes,
        "completed_at": _iso(task.completed_at),
        "archived_at": _iso(task.archived_at),
    }


def _result(project: Project, task: Task) -> PlanResult[TaskView]:
    return PlanResult[TaskView](
        data=TaskView.model_validate(task),
        meta=VersionMeta(project_version=project.version),
    )


def stage_create_task(db: Session, project: Project, actor: UUID, data: TaskCreate) -> Task:
    """Stage a task after its caller has locked and authorized the plan."""
    _dates(data.start_at, data.due_at)
    _assignee(db, project, data.assigned_to)
    task = Task(
        project_id=project.id,
        workspace_id=project.workspace_id,
        created_by=actor,
        completed_at=datetime.now(UTC) if data.status == TaskStatus.COMPLETED else None,
        **data.model_dump(),
    )
    db.add(task)
    db.flush()
    return task


def stage_update_task(
    db: Session, project: Project, task_id: UUID, data: TaskPatch
) -> tuple[Task, dict[str, object], dict[str, object]]:
    task = _task(db, project, task_id, include_archived=False, lock=True)
    fields = data.model_fields_set
    _dates(
        data.start_at if "start_at" in fields else task.start_at,
        data.due_at if "due_at" in fields else task.due_at,
    )
    if "assigned_to" in fields:
        _assignee(db, project, data.assigned_to)
    before = task_values(task)
    if data.status is not None and data.status != task.status:
        task.completed_at = datetime.now(UTC) if data.status == TaskStatus.COMPLETED else None
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(task, field, value)
    return task, before, task_values(task)


def stage_archive_task(
    db: Session, project: Project, task_id: UUID
) -> tuple[Task, dict[str, object], dict[str, object]]:
    task = _task(db, project, task_id, include_archived=True, lock=True)
    before = task_values(task)
    if task.archived_at is None:
        task.archived_at = datetime.now(UTC)
    return task, before, task_values(task)


def create_task(
    db: Session,
    project_id: UUID,
    change: WorkspaceChange,
    precondition: Sequence[str],
    data: TaskCreate,
) -> PlanResult[TaskView]:
    with db.begin():
        project = lock_editable_plan(db, project_id, change.actor_id, precondition)
        task = stage_create_task(db, project, change.actor_id, data)
        record_plan_change(db, change, project, "task.created", task.id, None, task_values(task))
        return _result(project, task)


def edit_task(
    db: Session,
    project_id: UUID,
    task_id: UUID,
    change: WorkspaceChange,
    precondition: Sequence[str],
    data: TaskPatch,
) -> PlanResult[TaskView]:
    with db.begin():
        project = lock_editable_plan(db, project_id, change.actor_id, precondition)
        task, before, after = stage_update_task(db, project, task_id, data)
        if before != after:
            record_plan_change(db, change, project, "task.updated", task.id, before, after)
            db.flush()
        return _result(project, task)


def archive_task(
    db: Session,
    project_id: UUID,
    task_id: UUID,
    change: WorkspaceChange,
    precondition: Sequence[str],
) -> int:
    with db.begin():
        project = lock_editable_plan(db, project_id, change.actor_id, precondition)
        task, before, after = stage_archive_task(db, project, task_id)
        if before != after:
            record_plan_change(db, change, project, "task.archived", task.id, before, after)
        return project.version


def get_task(
    db: Session,
    project_id: UUID,
    task_id: UUID,
    actor_id: UUID,
    *,
    include_archived: bool,
) -> PlanResult[TaskView]:
    with db.begin():
        project = authorized_project(db, project_id, actor_id, include_archived=include_archived)
        return _result(project, _task(db, project, task_id, include_archived=include_archived))


def list_tasks(
    db: Session,
    project_id: UUID,
    actor_id: UUID,
    filters: TaskQuery,
) -> PlanPage[TaskView]:
    with db.begin():
        project = authorized_project(
            db, project_id, actor_id, include_archived=filters.include_archived
        )
        items, cursor = task_repository.list_tasks(db, project, filters)
        return PlanPage[TaskView](
            data=[TaskView.model_validate(item) for item in items],
            meta=PageMeta(next_cursor=cursor, project_version=project.version),
        )


def list_eligible_assignees(
    db: Session, project_id: UUID, actor_id: UUID, after: UUID | None, limit: int
) -> list[EligibleAssignee]:
    with db.begin():
        project = authorized_project(db, project_id, actor_id, roles=CONTRIBUTOR_ROLES)
        return task_repository.list_eligible_assignees(db, project.workspace_id, after, limit)


def _counts(db: Session, workspace_id: UUID, project_id: UUID | None = None) -> TaskCounts:
    counts = task_repository.active_task_counts(db, workspace_id, project_id)
    return TaskCounts(
        total_active_tasks=sum(counts.values()),
        todo=counts.get(TaskStatus.TODO, 0),
        in_progress=counts.get(TaskStatus.IN_PROGRESS, 0),
        blocked=counts.get(TaskStatus.BLOCKED, 0),
        completed=counts.get(TaskStatus.COMPLETED, 0),
        cancelled=counts.get(TaskStatus.CANCELLED, 0),
    )


def project_summary(db: Session, project_id: UUID, actor_id: UUID) -> PlanResult[TaskCounts]:
    with db.begin():
        project = authorized_project(db, project_id, actor_id)
        return PlanResult[TaskCounts](
            data=_counts(db, project.workspace_id, project.id),
            meta=VersionMeta(project_version=project.version),
        )


def workspace_summary(db: Session, workspace_id: UUID, actor_id: UUID) -> WorkspaceCounts:
    with db.begin():
        require_workspace(db, workspace_id, actor_id)
        return WorkspaceCounts(
            total_active_projects=task_repository.active_project_count(db, workspace_id),
            **_counts(db, workspace_id).model_dump(),
        )
