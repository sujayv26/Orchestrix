"""Project-scoped queries for dependency records and graph snapshots."""

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, load_only

from app.models import Project, Task, TaskDependency
from app.plans.dependency_schemas import DependencyQuery
from app.plans.repository import keyset_page


def find_dependency(db: Session, project_id: UUID, dependency_id: UUID) -> TaskDependency | None:
    return db.scalar(
        select(TaskDependency).where(
            TaskDependency.project_id == project_id, TaskDependency.id == dependency_id
        )
    )


def edge_exists(db: Session, project_id: UUID, prerequisite: UUID, dependent: UUID) -> bool:
    return (
        db.scalar(
            select(TaskDependency.id).where(
                TaskDependency.project_id == project_id,
                TaskDependency.prerequisite_task_id == prerequisite,
                TaskDependency.dependent_task_id == dependent,
            )
        )
        is not None
    )


def edge_pairs(db: Session, project_id: UUID) -> Sequence[tuple[UUID, UUID]]:
    return (
        db.execute(
            select(TaskDependency.prerequisite_task_id, TaskDependency.dependent_task_id).where(
                TaskDependency.project_id == project_id
            )
        )
        .tuples()
        .all()
    )


def list_dependencies(
    db: Session, project_id: UUID, filters: DependencyQuery
) -> tuple[list[TaskDependency], str | None]:
    return keyset_page(
        db,
        select(TaskDependency).where(TaskDependency.project_id == project_id),
        TaskDependency.created_at,
        TaskDependency.id,
        filters,
        f"dependencies:{project_id}",
        descending=True,
    )


def active_nodes(db: Session, project: Project, limit: int) -> Sequence[Task]:
    return db.scalars(
        select(Task)
        .options(load_only(Task.id, Task.title, Task.status))
        .where(
            Task.project_id == project.id,
            Task.workspace_id == project.workspace_id,
            Task.archived_at.is_(None),
        )
        .order_by(Task.id)
        .limit(limit)
    ).all()


def active_edges(
    db: Session, project_id: UUID, task_ids: Sequence[UUID], limit: int
) -> Sequence[TaskDependency]:
    return db.scalars(
        select(TaskDependency)
        .where(
            TaskDependency.project_id == project_id,
            TaskDependency.prerequisite_task_id.in_(task_ids),
            TaskDependency.dependent_task_id.in_(task_ids),
        )
        .order_by(TaskDependency.id)
        .limit(limit)
    ).all()
