"""Analyze the dependency impact of a task in an authorized graph snapshot."""

from uuid import UUID

from sqlalchemy.orm import Session

from app.api.errors import APIError
from app.plans import dependency_service
from app.plans.dependency_graph import DependencyGraph, InvalidDependencyGraph
from app.plans.dependency_schemas import ProjectGraph, TaskLabel
from app.plans.impact_schemas import AffectedTask, ScheduleAssessment, TaskImpact, TaskRisk
from app.plans.schemas import PlanResult
from app.plans.task_schemas import TaskStatus

# Repeated path labels grow quadratically on long chains. Check the total
# before allocating or serializing a response with that many repeated entries.
MAX_IMPACT_PATH_ENTRIES = 100_000


def classify_risk(status: TaskStatus) -> TaskRisk:
    """Flag future or ongoing work without attributing delays to the starting task."""
    if status in (TaskStatus.TODO, TaskStatus.IN_PROGRESS):
        return "potential"
    return "structural_only"


def analyze_task_impact(
    db: Session, project_id: UUID, task_id: UUID, actor_id: UUID
) -> PlanResult[TaskImpact]:
    snapshot = dependency_service.get_graph(
        db, project_id, actor_id, include_archived=False, required_task_id=task_id
    )
    return describe_impact(project_id, task_id, snapshot)


def describe_impact(
    project_id: UUID, task_id: UUID, snapshot: PlanResult[ProjectGraph]
) -> PlanResult[TaskImpact]:
    """Analyze an already authorized snapshot without database queries."""
    nodes = {node.id: node for node in snapshot.data.nodes}
    try:
        graph = DependencyGraph(nodes, ((edge.source, edge.target) for edge in snapshot.data.edges))
        graph.topological_order()
    except InvalidDependencyGraph:
        raise APIError(409, "INVALID_GRAPH_STATE") from None
    paths = graph.downstream(task_id)
    if sum(distance + 1 for distance in paths.distances.values()) > MAX_IMPACT_PATH_ENTRIES:
        raise APIError(409, "IMPACT_TOO_LARGE")

    labels = {node.id: TaskLabel(id=node.id, title=node.title) for node in nodes.values()}
    affected_tasks = [
        AffectedTask(
            id=node.id,
            title=node.title,
            status=node.status,
            risk=classify_risk(node.status),
            dependency_distance=paths.distances[node.id],
            dependency_path=[labels[step] for step in paths.path_to(node.id)],
        )
        for node in (nodes[affected_id] for affected_id in paths.distances)
    ]
    return PlanResult[TaskImpact](
        data=TaskImpact(
            project_id=project_id,
            project_version=snapshot.meta.project_version,
            starting_task=nodes[task_id],
            downstream_count=len(affected_tasks),
            potentially_at_risk_count=sum(task.risk == "potential" for task in affected_tasks),
            affected_tasks=affected_tasks,
            schedule_assessment=ScheduleAssessment(),
            assumptions=[
                "Dependency paths describe reachability in the active graph.",
                "Potential risk applies to downstream tasks with todo or in_progress status.",
                "Schedule assessment requires explicit, comparable delay and slack durations.",
            ],
        ),
        meta=snapshot.meta,
    )
