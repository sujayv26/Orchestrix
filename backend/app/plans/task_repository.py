"""Task data access scoped by workspace and project."""

from uuid import UUID

from sqlalchemy import Select, and_, func, or_, select
from sqlalchemy.orm import Session

from app.models import Membership, Project, Task, User
from app.plans.repository import keyset_page
from app.plans.task_schemas import EligibleAssignee, TaskQuery
from app.workspaces import CONTRIBUTOR_ROLES


def _eligible_users(workspace_id: UUID) -> Select[tuple[UUID, str]]:
    return (
        select(Membership.user_id, User.full_name)
        .join(User, User.id == Membership.user_id)
        .where(
            Membership.workspace_id == workspace_id,
            Membership.revoked_at.is_(None),
            Membership.role.in_(CONTRIBUTOR_ROLES),
            User.is_active.is_(True),
        )
    )


def eligible_assignee(db: Session, workspace_id: UUID, user_id: UUID) -> bool:
    statement = _eligible_users(workspace_id).where(Membership.user_id == user_id)
    return db.scalar(statement) is not None


def list_eligible_assignees(
    db: Session, workspace_id: UUID, after: UUID | None, limit: int
) -> list[EligibleAssignee]:
    statement = _eligible_users(workspace_id).order_by(Membership.user_id).limit(limit)
    if after is not None:
        statement = statement.where(Membership.user_id > after)
    return [
        EligibleAssignee(user_id=user_id, full_name=full_name)
        for user_id, full_name in db.execute(statement).tuples()
    ]


def find_task(db: Session, project: Project, task_id: UUID, *, lock: bool = False) -> Task | None:
    statement = select(Task).where(
        Task.id == task_id,
        Task.project_id == project.id,
        Task.workspace_id == project.workspace_id,
    )
    if lock:
        statement = statement.with_for_update()
    return db.scalar(statement.execution_options(populate_existing=True))


def list_tasks(db: Session, project: Project, filters: TaskQuery) -> tuple[list[Task], str | None]:
    statement = select(Task).where(
        Task.project_id == project.id,
        Task.workspace_id == project.workspace_id,
    )
    if not filters.include_archived:
        statement = statement.where(Task.archived_at.is_(None))
    if filters.q is not None:
        statement = statement.where(
            or_(
                Task.title.icontains(filters.q, autoescape=True),
                Task.description.icontains(filters.q, autoescape=True),
            )
        )
    if filters.status is not None:
        statement = statement.where(Task.status == filters.status)
    if filters.priority is not None:
        statement = statement.where(Task.priority == filters.priority)
    if filters.assigned_to is not None:
        statement = statement.where(Task.assigned_to == filters.assigned_to)
    key = Task.title if filters.sort.endswith("title") else Task.created_at
    return keyset_page(
        db,
        statement,
        key,
        Task.id,
        filters,
        f"tasks:{project.workspace_id}:{project.id}",
        descending=filters.sort.startswith("-"),
    )


def active_task_counts(db: Session, workspace_id: UUID, project_id: UUID | None) -> dict[str, int]:
    statement = (
        select(Task.status, func.count())
        .join(
            Project, and_(Project.workspace_id == Task.workspace_id, Project.id == Task.project_id)
        )
        .where(
            Task.workspace_id == workspace_id,
            Task.archived_at.is_(None),
            Project.archived_at.is_(None),
        )
        .group_by(Task.status)
    )
    if project_id is not None:
        statement = statement.where(Task.project_id == project_id)
    return dict(db.execute(statement).tuples().all())


def active_project_count(db: Session, workspace_id: UUID) -> int:
    return (
        db.scalar(
            select(func.count()).where(
                Project.workspace_id == workspace_id,
                Project.archived_at.is_(None),
            )
        )
        or 0
    )
