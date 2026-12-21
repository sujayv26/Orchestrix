"""Project proposal validation and comparisons against an in-memory simulation."""

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.errors import APIError
from app.models import Project, Task, TaskDependency
from app.plans.dependency_graph import DependencyGraph, InvalidDependencyGraph
from app.plans.dependency_schemas import GraphEdge, GraphNode, ProjectGraph
from app.plans.dependency_service import MAX_GRAPH_EDGES, MAX_GRAPH_NODES
from app.plans.impact_service import describe_impact
from app.plans.schemas import PlanResult, VersionMeta
from app.plans.task_repository import eligible_assignee
from app.plans.task_schemas import TaskCreate, TaskStatus
from app.proposals.schemas import (
    AddDependency,
    ArchiveTask,
    Comparison,
    CreateTask,
    Operation,
    OperationDifference,
    ProposalType,
    RemoveDependency,
    TaskReference,
    UpdateTask,
    ValidationIssue,
)


class InvalidOperation(ValueError):
    def __init__(self, code: str, index: int | None = None) -> None:
        self.issue = ValidationIssue(code=code, operation_index=index)
        super().__init__(code)


@dataclass(frozen=True)
class ProjectPlan:
    tasks: dict[UUID, TaskCreate]
    edges: dict[UUID, tuple[UUID, UUID]]
    eligible_users: set[UUID]


def _check_task(
    task: TaskCreate, eligible_users: set[UUID], index: int, *, assignment_changed: bool = True
) -> None:
    if task.start_at is not None and task.due_at is not None and task.due_at < task.start_at:
        raise InvalidOperation("INVALID_TASK_DATES", index)
    if (
        assignment_changed
        and task.assigned_to is not None
        and task.assigned_to not in eligible_users
    ):
        raise InvalidOperation("INELIGIBLE_ASSIGNEE", index)


def _topology(
    stored_edges: set[tuple[TaskReference, TaskReference]], temporary_ids: set[str]
) -> None:
    # Translate temporary tokens into unused graph-local UUIDs. No synthetic ID is persisted.
    occupied = {value for pair in stored_edges for value in pair if isinstance(value, UUID)}
    translation: dict[str, UUID] = {}
    value = 0
    for temporary in sorted(temporary_ids):
        while UUID(int=value) in occupied:
            value += 1
        translation[temporary] = UUID(int=value)
        value += 1
    edges = [
        (
            source if isinstance(source, UUID) else translation[source],
            target if isinstance(target, UUID) else translation[target],
        )
        for source, target in stored_edges
    ]
    try:
        DependencyGraph(occupied | set(translation.values()), edges).topological_order()
    except InvalidDependencyGraph:
        raise InvalidOperation("CIRCULAR_DEPENDENCY") from None


def compare_operations(operations: list[Operation], plan: ProjectPlan) -> list[OperationDifference]:
    """Apply task, removal and addition phases in memory and return ordered differences."""
    differences: dict[int, OperationDifference] = {}
    temporary_ids: set[str] = set()
    modified: set[UUID] = set()
    archived: set[UUID] = set()
    removed: set[tuple[TaskReference, TaskReference]] = set()
    stored: set[tuple[TaskReference, TaskReference]] = set(plan.edges.values())

    for index, operation in enumerate(operations):
        if isinstance(operation, CreateTask):
            if operation.temporary_id in temporary_ids:
                raise InvalidOperation("DUPLICATE_TEMPORARY_ID", index)
            temporary_ids.add(operation.temporary_id)
            _check_task(operation.task, plan.eligible_users, index)
            differences[index] = OperationDifference(
                operation=operation.operation,
                before=None,
                after={
                    **operation.task.model_dump(mode="json"),
                    "temporary_id": operation.temporary_id,
                },
            )
        elif isinstance(operation, UpdateTask | ArchiveTask):
            task_id = operation.task_id
            if task_id not in plan.tasks:
                raise InvalidOperation("INVALID_TASK_REFERENCE", index)
            if task_id in modified:
                raise InvalidOperation("CONFLICTING_PROPOSAL_OPERATIONS", index)
            modified.add(task_id)
            task = plan.tasks[task_id]
            before = task.model_dump(mode="json")
            if isinstance(operation, ArchiveTask):
                archived.add(task_id)
                before = {**before, "archived": False}
                after = {**before, "archived": True}
            else:
                fields = operation.changes.model_dump(exclude_unset=True)
                if not fields:
                    raise InvalidOperation("EMPTY_TASK_UPDATE", index)
                candidate = TaskCreate.model_validate(task.model_dump() | fields)
                _check_task(
                    candidate,
                    plan.eligible_users,
                    index,
                    assignment_changed="assigned_to" in fields,
                )
                after = candidate.model_dump(mode="json")
            differences[index] = OperationDifference(
                operation=operation.operation,
                before={**before, "id": str(task_id)},
                after={**after, "id": str(task_id)},
            )
        elif isinstance(operation, RemoveDependency):
            pair = plan.edges.get(operation.dependency_id)
            if pair is None:
                raise InvalidOperation("INVALID_DEPENDENCY_REFERENCE", index)
            if pair in removed:
                raise InvalidOperation("CONFLICTING_PROPOSAL_OPERATIONS", index)
            stored.remove(pair)
            removed.add(pair)
            differences[index] = OperationDifference(
                operation=operation.operation,
                after=None,
                before={
                    "id": str(operation.dependency_id),
                    "prerequisite_task_id": str(pair[0]),
                    "dependent_task_id": str(pair[1]),
                },
            )

    active: set[TaskReference] = (set(plan.tasks) - archived) | temporary_ids
    for index, operation in enumerate(operations):
        if isinstance(operation, AddDependency):
            source, target = operation.prerequisite_task_id, operation.dependent_task_id
            if source not in active or target not in active:
                if any(
                    isinstance(ref, str) and ref not in temporary_ids for ref in (source, target)
                ):
                    raise InvalidOperation("INVALID_TEMPORARY_REFERENCE", index)
                raise InvalidOperation("INVALID_TASK_REFERENCE", index)
            if source == target:
                raise InvalidOperation("SELF_DEPENDENCY", index)
            if (source, target) in removed:
                raise InvalidOperation("CONFLICTING_PROPOSAL_OPERATIONS", index)
            if (source, target) in stored:
                raise InvalidOperation("DUPLICATE_DEPENDENCY", index)
            stored.add((source, target))
            differences[index] = OperationDifference(
                operation=operation.operation,
                before=None,
                after={"prerequisite_task_id": str(source), "dependent_task_id": str(target)},
            )
    _topology(stored, temporary_ids)
    return [differences[index] for index in range(len(operations))]


def evaluate(
    db: Session,
    project: Project,
    proposal_type: ProposalType,
    operations: list[Operation],
    *,
    has_required_source: bool,
) -> Comparison:
    if proposal_type == ProposalType.SCHEDULE_ADJUSTMENT:
        raise InvalidOperation("UNSUPPORTED_SCHEDULE_ADJUSTMENT")
    blocker_id: UUID | None = None
    if proposal_type == ProposalType.BLOCKER_IMPACT:
        if len(operations) != 1 or not isinstance(operations[0], UpdateTask):
            raise InvalidOperation("INVALID_BLOCKER_OPERATION")
        update = operations[0]
        if update.changes.model_dump(exclude_unset=True) != {"status": TaskStatus.BLOCKED}:
            raise InvalidOperation("INVALID_BLOCKER_OPERATION", 0)
        if not has_required_source:
            raise InvalidOperation("REQUIRED_EVIDENCE_UNAVAILABLE")
        blocker_id = update.task_id

    tasks = {
        task.id: TaskCreate.model_validate(task, from_attributes=True)
        for task in db.scalars(
            select(Task).where(
                Task.project_id == project.id,
                Task.workspace_id == project.workspace_id,
                Task.archived_at.is_(None),
            )
        )
    }
    edges = {
        edge.id: (edge.prerequisite_task_id, edge.dependent_task_id)
        for edge in db.scalars(
            select(TaskDependency).where(TaskDependency.project_id == project.id)
        )
    }
    proposed_users = {
        data.assigned_to
        for operation in operations
        for data in (
            [operation.task]
            if isinstance(operation, CreateTask)
            else [operation.changes]
            if isinstance(operation, UpdateTask)
            else []
        )
        if data.assigned_to is not None
    }
    eligible = {
        user for user in proposed_users if eligible_assignee(db, project.workspace_id, user)
    }
    differences = compare_operations(operations, ProjectPlan(tasks, edges, eligible))
    comparison = Comparison(
        differences=differences,
        assumptions=["All differences describe hypothetical changes."],
    )
    if blocker_id is not None:
        active_edges = [
            GraphEdge(id=edge_id, source=source, target=target)
            for edge_id, (source, target) in edges.items()
            if source in tasks and target in tasks
        ]
        if len(tasks) > MAX_GRAPH_NODES or len(active_edges) > MAX_GRAPH_EDGES:
            raise InvalidOperation("GRAPH_TOO_LARGE")
        snapshot = PlanResult[ProjectGraph](
            data=ProjectGraph(
                nodes=[
                    GraphNode(id=task_id, title=task.title, status=task.status)
                    for task_id, task in tasks.items()
                ],
                edges=active_edges,
            ),
            meta=VersionMeta(project_version=project.version),
        )
        try:
            comparison.impact = describe_impact(project.id, blocker_id, snapshot).data
        except APIError as exc:
            raise InvalidOperation(exc.code) from None
    return comparison
