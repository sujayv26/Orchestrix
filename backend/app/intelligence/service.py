"""Deterministic project reporting. All data comes from one authorized snapshot."""

from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.agents.events import measure
from app.api.errors import APIError
from app.evidence.schemas import EvidenceMatch
from app.intelligence import repository
from app.intelligence.citations import citations
from app.intelligence.provider import Intent
from app.intelligence.schemas import Answer, Impact, Report
from app.models import Project
from app.plans.dependency_graph import DependencyGraph, DownstreamPaths, InvalidDependencyGraph
from app.plans.dependency_schemas import GraphNode, TaskLabel
from app.plans.dependency_service import read_graph
from app.plans.impact_service import classify_risk
from app.plans.service import authorized_project
from app.plans.task_schemas import TaskStatus
from app.workspaces import Role, require_workspace

PREVIEW = 20
PATH_BUDGET = 2000


def describe(nodes: dict[UUID, GraphNode], paths: DownstreamPaths) -> list[Impact]:
    result: list[Impact] = []
    remaining = PATH_BUDGET
    for key, distance in paths.distances.items():
        if len(result) == PREVIEW or distance + 1 > remaining:
            break
        result.append(
            Impact(
                task=nodes[key],
                risk=classify_risk(nodes[key].status),
                path=[TaskLabel(id=i, title=nodes[i].title) for i in paths.path_to(key)],
            )
        )
        remaining -= distance + 1
    return result


def preflight(db: Session, project_id: UUID, actor: UUID) -> None:
    with db.begin():
        authorized_project(db, project_id, actor)


@dataclass(frozen=True)
class Snapshot:
    project: Project
    role: str
    now: datetime
    nodes: dict[UUID, GraphNode]
    graph: DependencyGraph
    blockers: list[GraphNode]
    paths: DownstreamPaths

    def sources(
        self, db: Session, tasks: list[GraphNode], github_only: bool = False
    ) -> list[EvidenceMatch]:
        with measure("github" if github_only else "evidence") as event:
            verified = citations(db, self.project, [b.title for b in tasks[:PREVIEW]], github_only)
            event.count = len(verified)
            return verified


def _snapshot(db: Session, project_id: UUID, actor: UUID) -> Snapshot:
    """The caller owns the transaction. Set isolation before the first read."""
    db.connection(execution_options={"isolation_level": "REPEATABLE READ"})
    project = authorized_project(db, project_id, actor)
    role = require_workspace(db, project.workspace_id, actor).membership.role
    now = db.execute(select(func.transaction_timestamp())).scalar_one()
    with measure("context") as event:
        snapshot = read_graph(db, project).data
        event.count = len(snapshot.nodes)
    nodes = {node.id: node for node in snapshot.nodes}
    try:
        graph = DependencyGraph(nodes, ((edge.source, edge.target) for edge in snapshot.edges))
        graph.topological_order()
    except InvalidDependencyGraph:
        raise APIError(409, "INVALID_GRAPH_STATE") from None
    blockers = [node for node in snapshot.nodes if node.status == TaskStatus.BLOCKED]
    with measure("impact") as event:
        paths = graph.downstream_from(node.id for node in blockers)
        event.count = len(paths.distances)
    return Snapshot(project, role, now, nodes, graph, blockers, paths)


def report(db: Session, project_id: UUID, actor: UUID) -> Report:
    with db.begin():
        view = _snapshot(db, project_id, actor)
        project, role, now = view.project, view.role, view.now
        nodes, blockers, paths = view.nodes, view.blockers, view.paths
        start = now - timedelta(days=7)
        counts = Counter(node.status for node in nodes.values())
        return Report(
            project_id=project.id,
            project_version=project.version,
            as_of=now,
            week_start=start,
            statuses={status: counts[status] for status in TaskStatus},
            blockers=blockers[:PREVIEW],
            downstream_count=len(paths.distances),
            potential_count=sum(
                classify_risk(nodes[k].status) == "potential" for k in paths.distances
            ),
            impacts=describe(nodes, paths),
            in_review=repository.reviews(db, project, actor, role),
            notes=repository.notes(db, project),
            issues=repository.issues(db, project, actor),
            evidence=view.sources(db, blockers),
            activity=repository.activity(db, project, start, now) if role == Role.MANAGER else None,
        )


def answer(db: Session, project_id: UUID, actor: UUID, intent: Intent, raw: str) -> Answer:
    with db.begin():
        view = _snapshot(db, project_id, actor)
        project, role, now = view.project, view.role, view.now
        nodes, blockers, paths = view.nodes, view.blockers, view.paths
        start = now - timedelta(days=7)

        def respond(
            text: str,
            outcome: Literal["answered", "clarify", "insufficient", "restricted"] = "answered",
        ) -> Answer:
            return Answer(
                project_id=project_id,
                project_version=project.version,
                as_of=now,
                kind=intent.kind,
                question=raw,
                explanation=text,
                outcome=outcome,
            )

        if intent.kind == "changes":
            if role != Role.MANAGER:
                return respond("Project activity is available to managers only.", "restricted")
            activity = repository.activity(db, project, start, now)
            total = sum(row.count for row in activity)
            result = respond(f"Recorded {total} project events in the last seven days.")
            result.activity = activity
            return result
        if intent.kind == "reviews":
            count = repository.reviews(db, project, actor, role)
            if count is None:
                return respond(
                    "Proposal review requires contributor or manager access.", "restricted"
                )
            return respond(f"Proposals in review at this plan version: {count}.")
        if intent.kind == "blocked":
            result = respond(f"Tasks marked blocked on the official plan: {len(blockers)}.")
            result.tasks = blockers[:PREVIEW]
            result.evidence = view.sources(db, blockers)
            return result
        if intent.kind == "unclear":
            return respond(
                "Ask about blockers, dependencies, evidence, reviews or recent changes.",
                "clarify",
            )
        with measure("resolve") as event:
            matched = [
                n
                for n in nodes.values()
                if intent.task and " ".join(n.title.split()).casefold() == intent.task.casefold()
            ]
            event.count = len(matched)
        if intent.task and len(matched) != 1:
            return respond(
                "I cannot identify one active task. Use a unique, exact task title.", "clarify"
            )
        if intent.kind in ("github", "evidence"):
            matches = view.sources(db, matched or blockers, intent.kind == "github")
            if not matches:
                return respond(
                    "No accessible source matched this task. Evidence is insufficient.",
                    "insufficient",
                )
            result = respond(
                "These sources mention the task. Inspect the excerpts to assess support."
            )
            result.evidence = matches
            return result
        task = matched[0]
        if intent.kind == "why":
            if task.id not in paths.distances:
                return respond(
                    "No downstream path from a current blocker establishes this risk.",
                    "insufficient",
                )
            path = paths.path_to(task.id)
            root = nodes[path[0]]
            risk = classify_risk(task.status)
            result = respond(
                "A current blocker reaches this task through the official dependencies. "
                + (
                    "The impact is potential."
                    if risk == "potential"
                    else "This is a structural link only."
                )
            )
            result.impacts = [
                Impact(
                    task=task,
                    risk=risk,
                    path=[TaskLabel(id=i, title=nodes[i].title) for i in path],
                )
            ]
            result.tasks = [root]
            result.evidence = view.sources(db, [root])
            return result
        with measure("impact") as event:
            single = view.graph.downstream(task.id)
            event.count = len(single.distances)
        size = len(single.distances)
        result = respond(
            f"Downstream tasks reachable from {task.title}: {size}. "
            "A dependency path alone does not establish a delay."
        )
        result.tasks = [task]
        result.downstream_count = size
        result.impacts = describe(nodes, single)
        result.evidence = view.sources(db, [task])
        return result
