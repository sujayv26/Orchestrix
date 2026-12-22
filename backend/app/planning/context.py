"""Build detached, bounded planner context from authorized project data."""

import re
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, StringConstraints
from sqlalchemy.orm import Session

from app.api.errors import APIError
from app.models import Project
from app.plans.dependency_schemas import GraphNode, ProjectGraph
from app.plans.dependency_service import read_graph
from app.plans.impact_service import describe_impact
from app.plans.schemas import PlanResult
from app.proposals.repository import versions_for_inputs

OriginalText = Annotated[str, StringConstraints(min_length=1, max_length=16_000)]
CONTEXT_LIMIT = 48_000


class PlanningContext(BaseModel):
    project_version: int
    project_name: str
    project_constraints: str | None
    graph: ProjectGraph
    evidence_ids: list[UUID]
    selected_task_id: UUID | None
    affected_task_ids: list[UUID]


def matching_tasks(text: str, nodes: list[GraphNode]) -> list[GraphNode]:
    """Match full task titles or exact UUIDs and preserve distinct ambiguous candidates."""
    normalized = " ".join(text.casefold().split())
    matches: list[tuple[GraphNode, set[tuple[int, int]]]] = []
    for node in nodes:
        title = " ".join(node.title.casefold().split())
        intervals = {
            match.span()
            for term in (title, str(node.id))
            for match in re.finditer(rf"(?<!\w){re.escape(term)}(?!\w)", normalized)
        }
        if intervals:
            matches.append((node, intervals))
    # A longer title can contain a shorter title, but equally named tasks remain ambiguous.
    all_intervals = {interval for _, intervals in matches for interval in intervals}
    longest = set()
    furthest_end = 0
    for start, end in sorted(all_intervals, key=lambda span: (span[0], -span[1])):
        if end > furthest_end:
            longest.add((start, end))
            furthest_end = end
    return [node for node, intervals in matches if intervals & longest]


def require_sources(db: Session, project: Project, ids: list[UUID]) -> None:
    required = set(ids)
    found = versions_for_inputs(db, project.id, required, workspace_id=project.workspace_id)
    if required != found.keys():
        raise APIError(422, "INVALID_SOURCE_REFERENCE")


def build_context(
    db: Session,
    project: Project,
    *,
    evidence_ids: list[UUID],
    blocker_note: str | None,
    task_id: UUID | None,
) -> tuple[PlanningContext, PlanResult[ProjectGraph]]:
    """Read only the current active graph and caller-selected, permitted source references."""
    require_sources(db, project, evidence_ids)
    graph = read_graph(db, project)
    nodes = graph.data.nodes
    if task_id is not None and all(node.id != task_id for node in nodes):
        raise APIError(422, "INVALID_TASK_REFERENCE")
    if task_id is None and blocker_note is not None:
        candidates = matching_tasks(blocker_note, nodes)
        if len(candidates) == 1:
            task_id = candidates[0].id
    affected = describe_impact(project.id, task_id, graph).data.affected_tasks if task_id else []
    context = PlanningContext(
        project_version=project.version,
        project_name=project.name,
        project_constraints=project.description,
        graph=graph.data,
        evidence_ids=evidence_ids,
        selected_task_id=task_id,
        affected_task_ids=[task.id for task in affected],
    )
    if len(context.model_dump_json().encode()) > CONTEXT_LIMIT:
        raise APIError(422, "PLANNING_CONTEXT_TOO_LARGE")
    return context, graph
