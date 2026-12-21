"""Authorized dependency edits and consistent graph snapshots."""

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy.orm import Session

from app.api.errors import APIError
from app.models import Project, TaskDependency
from app.plans import dependency_repository, task_repository
from app.plans.dependency_graph import would_create_cycle
from app.plans.dependency_schemas import (
    DependencyCreate,
    DependencyQuery,
    DependencyView,
    GraphEdge,
    GraphNode,
    ProjectGraph,
)
from app.plans.schemas import PageMeta, PlanPage, PlanResult, VersionMeta
from app.plans.service import authorized_project, lock_editable_plan, record_plan_change
from app.workspaces import WorkspaceChange

MAX_GRAPH_NODES = 2_000
MAX_GRAPH_EDGES = 10_000


def dependency_values(edge: TaskDependency) -> dict[str, object]:
    return {
        "prerequisite_task_id": str(edge.prerequisite_task_id),
        "dependent_task_id": str(edge.dependent_task_id),
        "created_at": edge.created_at.isoformat(),
    }


def stage_add_dependency(db: Session, project: Project, data: DependencyCreate) -> TaskDependency:
    """Check and stage an edge inside an authorized, locked plan transaction."""
    prerequisite, dependent = data.prerequisite_task_id, data.dependent_task_id
    for task_id in {prerequisite, dependent}:
        task = task_repository.find_task(db, project, task_id)
        if task is None or task.archived_at is not None:
            raise APIError(422, "INVALID_TASK_REFERENCE")
    if prerequisite == dependent:
        raise APIError(422, "SELF_DEPENDENCY")
    if dependency_repository.edge_exists(db, project.id, prerequisite, dependent):
        raise APIError(409, "DUPLICATE_DEPENDENCY")
    # The project lock also serializes task archival and every dependency write.
    edges = dependency_repository.edge_pairs(db, project.id)
    if would_create_cycle(edges, prerequisite, dependent):
        raise APIError(409, "CIRCULAR_DEPENDENCY")
    edge = TaskDependency(
        project_id=project.id, prerequisite_task_id=prerequisite, dependent_task_id=dependent
    )
    db.add(edge)
    db.flush()
    return edge


def stage_remove_dependency(db: Session, project: Project, dependency_id: UUID) -> TaskDependency:
    edge = dependency_repository.find_dependency(db, project.id, dependency_id)
    if edge is None:
        raise APIError(404, "RESOURCE_NOT_FOUND")
    db.delete(edge)
    return edge


def create_dependency(
    db: Session,
    project_id: UUID,
    actor: WorkspaceChange,
    precondition: Sequence[str],
    data: DependencyCreate,
) -> PlanResult[DependencyView]:
    with db.begin():
        project = lock_editable_plan(db, project_id, actor.actor_id, precondition)
        edge = stage_add_dependency(db, project, data)
        record_plan_change(
            db, actor, project, "dependency.created", edge.id, None, dependency_values(edge)
        )
        return PlanResult[DependencyView](
            data=DependencyView.model_validate(edge),
            meta=VersionMeta(project_version=project.version),
        )


def remove_dependency(
    db: Session,
    project_id: UUID,
    dependency_id: UUID,
    actor: WorkspaceChange,
    precondition: Sequence[str],
) -> int:
    with db.begin():
        project = lock_editable_plan(db, project_id, actor.actor_id, precondition)
        edge = stage_remove_dependency(db, project, dependency_id)
        record_plan_change(
            db, actor, project, "dependency.removed", edge.id, dependency_values(edge), None
        )
        return project.version


def list_dependencies(
    db: Session, project_id: UUID, actor_id: UUID, filters: DependencyQuery
) -> PlanPage[DependencyView]:
    with db.begin():
        db.connection(execution_options={"isolation_level": "REPEATABLE READ"})
        project = authorized_project(
            db, project_id, actor_id, include_archived=filters.include_archived
        )
        items, cursor = dependency_repository.list_dependencies(db, project.id, filters)
        return PlanPage[DependencyView](
            data=[DependencyView.model_validate(item) for item in items],
            meta=PageMeta(next_cursor=cursor, project_version=project.version),
        )


def get_graph(
    db: Session,
    project_id: UUID,
    actor_id: UUID,
    *,
    include_archived: bool,
    required_task_id: UUID | None = None,
) -> PlanResult[ProjectGraph]:
    with db.begin():
        # Version, nodes and edges must come from the same committed snapshot.
        db.connection(execution_options={"isolation_level": "REPEATABLE READ"})
        project = authorized_project(db, project_id, actor_id, include_archived=include_archived)
        if required_task_id is not None:
            task = task_repository.find_task(db, project, required_task_id)
            if task is None or task.archived_at is not None:
                raise APIError(404, "RESOURCE_NOT_FOUND")
        return read_graph(db, project)


def read_graph(db: Session, project: Project) -> PlanResult[ProjectGraph]:
    """Read the graph inside the caller's authorized, consistent project transaction."""
    tasks = dependency_repository.active_nodes(db, project, MAX_GRAPH_NODES + 1)
    if len(tasks) > MAX_GRAPH_NODES:
        raise APIError(409, "GRAPH_TOO_LARGE")
    edges = dependency_repository.active_edges(
        db, project.id, [task.id for task in tasks], MAX_GRAPH_EDGES + 1
    )
    if len(edges) > MAX_GRAPH_EDGES:
        raise APIError(409, "GRAPH_TOO_LARGE")
    return PlanResult[ProjectGraph](
        data=ProjectGraph(
            nodes=[GraphNode.model_validate(task) for task in tasks],
            edges=[
                GraphEdge(
                    id=edge.id, source=edge.prerequisite_task_id, target=edge.dependent_task_id
                )
                for edge in edges
            ],
        ),
        meta=VersionMeta(project_version=project.version),
    )
