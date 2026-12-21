"""Check impact policy against the active graph supplied by the snapshot reader."""

from uuid import UUID

import pytest
from sqlalchemy.orm import Session

from app.plans import dependency_service
from app.plans.dependency_schemas import GraphNode, ProjectGraph
from app.plans.impact_service import analyze_task_impact, classify_risk
from app.plans.schemas import PlanResult, VersionMeta
from app.plans.task_schemas import TaskStatus


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        (TaskStatus.TODO, "potential"),
        (TaskStatus.IN_PROGRESS, "potential"),
        (TaskStatus.BLOCKED, "structural_only"),
        (TaskStatus.COMPLETED, "structural_only"),
        (TaskStatus.CANCELLED, "structural_only"),
    ],
)
def test_classifies_only_todo_and_in_progress_tasks_as_potential(
    status: TaskStatus, expected: str
) -> None:
    assert classify_risk(status) == expected


def test_impact_respects_snapshot_that_excludes_archived_intermediary(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project_id, actor_id, start, reachable_only_before_archive = (
        UUID(int=index) for index in range(1, 5)
    )

    def active_snapshot(
        db: Session,
        requested_project: UUID,
        requested_actor: UUID,
        *,
        include_archived: bool,
        required_task_id: UUID | None,
    ) -> PlanResult[ProjectGraph]:
        assert (requested_project, requested_actor) == (project_id, actor_id)
        assert not include_archived and required_task_id == start
        nodes = [
            GraphNode(id=start, title="Start", status=TaskStatus.IN_PROGRESS),
            GraphNode(id=reachable_only_before_archive, title="Downstream", status=TaskStatus.TODO),
        ]
        return PlanResult(
            data=ProjectGraph(nodes=nodes, edges=[]), meta=VersionMeta(project_version=7)
        )

    monkeypatch.setattr(dependency_service, "get_graph", active_snapshot)
    with Session() as db:
        result = analyze_task_impact(db, project_id, start, actor_id)
    assert result.data.affected_tasks == []
    assert result.data.downstream_count == result.data.potentially_at_risk_count == 0
    assert result.data.project_version == result.meta.project_version == 7
