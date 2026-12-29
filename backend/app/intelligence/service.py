"""Deterministic project reporting. All data comes from one authorized snapshot."""

from collections import Counter
from datetime import timedelta
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.errors import APIError
from app.evidence.search import find_matches, keywords
from app.intelligence import repository
from app.intelligence.schemas import Impact, Report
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


def report(db: Session, project_id: UUID, actor: UUID) -> Report:
    with db.begin():
        db.connection(execution_options={"isolation_level": "REPEATABLE READ"})
        project = authorized_project(db, project_id, actor)
        role = require_workspace(db, project.workspace_id, actor).membership.role
        now = db.execute(select(func.transaction_timestamp())).scalar_one()
        snapshot = read_graph(db, project).data
        nodes = {node.id: node for node in snapshot.nodes}
        try:
            graph = DependencyGraph(nodes, ((edge.source, edge.target) for edge in snapshot.edges))
            graph.topological_order()
        except InvalidDependencyGraph:
            raise APIError(409, "INVALID_GRAPH_STATE") from None
        blockers = [node for node in snapshot.nodes if node.status == TaskStatus.BLOCKED]
        paths = graph.downstream_from(node.id for node in blockers)
        counts = Counter(node.status for node in snapshot.nodes)
        start = now - timedelta(days=7)
        terms = keywords(" ".join(b.title for b in blockers[:PREVIEW]))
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
            evidence=find_matches(db, project, terms, 5) if terms else [],
            activity=repository.activity(db, project, start, now) if role == Role.MANAGER else None,
        )
