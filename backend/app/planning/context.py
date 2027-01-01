"""Build detached, bounded planner context from authorized project data."""

import re
from collections.abc import Sequence
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.events import measure
from app.api.errors import APIError
from app.evidence.schemas import EvidenceMatch
from app.evidence.search import find_matches, keywords
from app.models import Project
from app.plans.dependency_schemas import GraphNode, ProjectGraph
from app.plans.dependency_service import read_graph
from app.plans.impact_service import describe_impact
from app.plans.schemas import PlanResult
from app.proposal_models import DocumentVersion
from app.proposals.repository import latest_versions, versions_for_inputs

OriginalText = Annotated[str, StringConstraints(min_length=1, max_length=16_000)]
CONTEXT_LIMIT = 48_000
_MAX_RETRIEVED = 5
_MAX_SOURCE_IDS = 19
_GENERIC_WORDS = frozenset(
    "a an add and are as at be because blocked blocker by can cannot create delay delayed "
    "for from has have is it need not of on or our project report task tasks that the this "
    "to update was we were will with".split()
)


class PlanningContext(BaseModel):
    project_version: int
    project_name: str
    project_constraints: str | None
    graph: ProjectGraph
    evidence_ids: list[UUID]
    evidence: list[EvidenceMatch] = Field(default_factory=list)
    selected_task_id: UUID | None
    affected_task_ids: list[UUID]


def evidence_query(context: PlanningContext, report: str) -> tuple[str, list[str]]:
    title = next(
        (node.title for node in context.graph.nodes if node.id == context.selected_task_id), ""
    )
    query = f"{title} {report}".strip()
    return query, [word for word in keywords(query) if word not in _GENERIC_WORDS]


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
    if not matches and re.search(r"\b(?:signing in|sign in|log in|logging in)\b", normalized):
        # Never break a tie between distinct authentication tasks.
        return [
            node
            for node in nodes
            if node.title.strip().casefold()
            in {"authentication", "sign-in", "login", "log in", "sign in"}
        ]
    return [node for node, intervals in matches if intervals & longest]


def require_sources(db: Session, project: Project, ids: list[UUID]) -> None:
    required = set(ids)
    found = versions_for_inputs(db, project.id, required, workspace_id=project.workspace_id)
    if required != found.keys():
        raise APIError(422, "INVALID_SOURCE_REFERENCE")


def verify_retrieved(db: Session, project: Project, evidence: list[EvidenceMatch]) -> None:
    """Reject changed search inputs before any draft based on them is written."""
    if not evidence:
        return
    pinned = dict(
        db.execute(
            select(DocumentVersion.id, DocumentVersion.content).where(
                DocumentVersion.project_id == project.id,
                DocumentVersion.id.in_([match.document_version_id for match in evidence]),
            )
        )
        .tuples()
        .all()
    )
    current = latest_versions(db, project.id, {match.document_id for match in evidence})
    for match in evidence:
        original = pinned[match.document_version_id]
        if (
            current[match.document_id].content != original
            or original[match.excerpt_start : match.excerpt_end] != match.excerpt
        ):
            raise APIError(409, "PLANNING_EVIDENCE_CHANGED")


def build_context(
    db: Session,
    project: Project,
    *,
    evidence_ids: list[UUID],
    blocker_note: str | None,
    task_id: UUID | None,
    report: str,
) -> tuple[PlanningContext, PlanResult[ProjectGraph]]:
    """Read the authorized graph and attach at most five exact authorized excerpts."""
    with measure("context") as event:
        require_sources(db, project, evidence_ids)
        graph = read_graph(db, project)
        nodes = graph.data.nodes
        event.count = len(nodes)
    if blocker_note is not None:
        with measure("resolve") as event:
            if task_id is not None:
                if all(node.id != task_id for node in nodes):
                    raise APIError(422, "INVALID_TASK_REFERENCE")
                event.count = 1
            else:
                candidates = matching_tasks(blocker_note, nodes)
                event.count = len(candidates)
                if len(candidates) == 1:
                    task_id = candidates[0].id
    affected = []
    if task_id is not None:
        with measure("impact") as event:
            affected = describe_impact(project.id, task_id, graph).data.affected_tasks
            event.count = len(affected)
    context = PlanningContext(
        project_version=project.version,
        project_name=project.name,
        project_constraints=project.description,
        graph=graph.data,
        evidence_ids=list(evidence_ids),
        selected_task_id=task_id,
        affected_task_ids=[task.id for task in affected],
    )
    if len(context.model_dump_json().encode()) > CONTEXT_LIMIT:
        raise APIError(422, "PLANNING_CONTEXT_TOO_LARGE")
    _, terms = evidence_query(context, report)
    with measure("evidence") as event:
        enriched = attach_matches(
            context, evidence_ids, find_matches(db, project, terms, _MAX_RETRIEVED)
        )
        event.count = len(enriched.evidence)
        return enriched, graph


def attach_matches(
    graph_context: PlanningContext,
    requested_ids: list[UUID],
    matches: Sequence[EvidenceMatch],
) -> PlanningContext:
    """Apply the same evidence limits regardless of the retrieval strategy."""
    context = graph_context.model_copy(update={"evidence_ids": list(requested_ids), "evidence": []})
    for match in matches[:_MAX_RETRIEVED]:
        if match.excerpt is None:
            continue
        add_id = match.document_version_id not in context.evidence_ids
        if add_id and len(context.evidence_ids) == _MAX_SOURCE_IDS:
            continue
        if add_id:
            context.evidence_ids.append(match.document_version_id)
        context.evidence.append(match)
        if len(context.model_dump_json().encode()) > CONTEXT_LIMIT:
            context.evidence.pop()
            if add_id:
                context.evidence_ids.pop()
    return context
