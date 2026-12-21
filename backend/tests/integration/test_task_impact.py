"""Exercise dependency impact analysis against authorized PostgreSQL snapshots."""

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass
from threading import Event
from uuid import UUID, uuid4

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models import Project, Task, TaskDependency
from app.plans import dependency_repository, dependency_service, impact_service
from app.workspace_models import WorkspaceAuditEvent
from tests.integration.api_helpers import (
    add_member,
    browser,
    create_project,
    create_workspace,
    register_and_login,
    write,
)

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@dataclass(frozen=True)
class ImpactPlan:
    workspace: UUID
    project: UUID
    tasks: dict[str, str]
    version: int

    @property
    def path(self) -> str:
        return f"/projects/{self.project}"

    def impact_path(self, task: str) -> str:
        return f"/api/v1{self.path}/tasks/{task}/impact"


async def create_impact_plan(
    client: httpx.AsyncClient,
    tasks: dict[str, str],
    edges: Sequence[tuple[str, str]] = (),
    *,
    workspace: UUID | None = None,
) -> ImpactPlan:
    space = workspace if workspace is not None else await create_workspace(client)
    project = UUID((await create_project(client, space)).json()["data"]["id"])
    path = f"/projects/{project}"
    version = 1
    ids = {}
    for name, status in tasks.items():
        response = await write(
            client, "POST", f"{path}/tasks", {"title": name, "status": status}, version=version
        )
        assert response.status_code == 201, response.text
        ids[name] = response.json()["data"]["id"]
        version += 1
    for source, target in edges:
        response = await write(
            client,
            "POST",
            f"{path}/dependencies",
            {"prerequisite_task_id": ids[source], "dependent_task_id": ids[target]},
            version=version,
        )
        assert response.status_code == 201, response.text
        version += 1
    return ImpactPlan(space, project, ids, version)


def assert_error(result: httpx.Response, status: int, code: str) -> None:
    assert result.status_code == status, result.text
    assert result.json()["error"]["code"] == code
    assert UUID(result.headers["X-Correlation-ID"])


async def test_returns_shortest_paths_real_statuses_counts_and_read_only_version(
    plan_database: Settings, plan_engine: Engine
) -> None:
    async with browser(plan_database) as owner, browser(plan_database) as viewer:
        await register_and_login(owner)
        viewer_id = UUID((await register_and_login(viewer))["id"])
        plan = await create_impact_plan(
            owner,
            {
                "Authentication": "blocked",
                "Checkout": "completed",
                "Review": "cancelled",
                "QA": "todo",
                "Release": "in_progress",
                "Marketing": "todo",
            },
            [
                ("Authentication", "Checkout"),
                ("Authentication", "Review"),
                ("Checkout", "QA"),
                ("Review", "QA"),
                ("QA", "Release"),
                ("Marketing", "QA"),
            ],
        )
        await add_member(owner, plan.workspace, viewer_id, "viewer")
        with Session(plan_engine) as db:
            before = db.scalars(
                select(WorkspaceAuditEvent.id).where(WorkspaceAuditEvent.project_id == plan.project)
            ).all()
        start = plan.tasks["Authentication"]
        response = await viewer.get(plan.impact_path(start))
        assert response.status_code == 200, response.text
        assert response.headers["X-Project-Version"] == str(plan.version)
        envelope = response.json()
        assert envelope["meta"] == {"project_version": plan.version}
        data = envelope["data"]
        assert data["project_id"] == str(plan.project)
        assert data["project_version"] == plan.version
        assert data["starting_task"] == {
            "id": start,
            "title": "Authentication",
            "status": "blocked",
        }
        assert data["downstream_count"] == 4
        assert data["potentially_at_risk_count"] == 2
        assert data["schedule_assessment"] == {"status": "not_assessed"}
        assert data["assumptions"]
        neighbors = sorted(("Checkout", "Review"), key=plan.tasks.__getitem__)
        results = data["affected_tasks"]
        assert [task["title"] for task in results] == [*neighbors, "QA", "Release"]
        task_risks = {
            "Checkout": ("completed", "structural_only"),
            "Review": ("cancelled", "structural_only"),
            "QA": ("todo", "potential"),
            "Release": ("in_progress", "potential"),
        }
        paths = {
            "Checkout": ["Authentication", "Checkout"],
            "Review": ["Authentication", "Review"],
            "QA": ["Authentication", neighbors[0], "QA"],
            "Release": ["Authentication", neighbors[0], "QA", "Release"],
        }
        for item in results:
            title = item["title"]
            assert (item["status"], item["risk"]) == task_risks[title]
            assert item["id"] == plan.tasks[title]
            assert item["dependency_distance"] == len(paths[title]) - 1
            assert item["dependency_path"] == [
                {"id": plan.tasks[label], "title": label} for label in paths[title]
            ]

        assert (await owner.get(plan.impact_path(start))).json() == envelope
        terminal = (await viewer.get(plan.impact_path(plan.tasks["Release"]))).json()["data"]
        assert terminal["downstream_count"] == terminal["potentially_at_risk_count"] == 0
        assert terminal["affected_tasks"] == []
        with Session(plan_engine) as db:
            assert (
                db.scalar(select(Project.version).where(Project.id == plan.project)) == plan.version
            )
            assert set(
                db.scalars(
                    select(WorkspaceAuditEvent.id).where(
                        WorkspaceAuditEvent.project_id == plan.project
                    )
                )
            ) == set(before)
            assert db.scalar(select(Task.status).where(Task.id == UUID(start))) == "blocked"


async def test_requires_scope_and_current_membership_and_filters_archived_tasks(
    plan_database: Settings,
) -> None:
    async with browser(plan_database) as owner, browser(plan_database) as member:
        await register_and_login(owner)
        plan = await create_impact_plan(
            owner, {"A": "todo", "B": "todo", "C": "todo"}, [("A", "B"), ("B", "C")]
        )
        a, b, _ = plan.tasks.values()
        assert_error(await member.get(plan.impact_path(a)), 401, "AUTHENTICATION_REQUIRED")
        member_id = UUID((await register_and_login(member))["id"])
        assert_error(await member.get(plan.impact_path(a)), 404, "RESOURCE_NOT_FOUND")
        other = await create_impact_plan(owner, {"Unrelated": "todo"}, workspace=plan.workspace)
        assert_error(
            await owner.get(plan.impact_path(other.tasks["Unrelated"])), 404, "RESOURCE_NOT_FOUND"
        )
        assert_error(await owner.get(plan.impact_path(str(uuid4()))), 404, "RESOURCE_NOT_FOUND")
        assert_error(await owner.get(plan.impact_path("invalid-uuid")), 422, "VALIDATION_ERROR")

        await add_member(owner, plan.workspace, member_id, "contributor")
        assert (await member.get(plan.impact_path(a))).status_code == 200
        archived = await write(owner, "DELETE", f"{plan.path}/tasks/{b}", version=plan.version)
        assert archived.status_code == 204
        assert_error(await member.get(plan.impact_path(b)), 404, "RESOURCE_NOT_FOUND")
        active = await member.get(plan.impact_path(a))
        assert active.json()["data"]["affected_tasks"] == []
        assert active.headers["X-Project-Version"] == str(plan.version + 1)
        assert (
            await write(owner, "DELETE", f"/workspaces/{plan.workspace}/members/{member_id}")
        ).status_code == 204
        assert_error(await member.get(plan.impact_path(a)), 404, "RESOURCE_NOT_FOUND")
        assert (
            await write(owner, "DELETE", plan.path, version=plan.version + 1)
        ).status_code == 204
        assert_error(
            await owner.get(plan.impact_path(a), params={"include_archived": "true"}),
            404,
            "RESOURCE_NOT_FOUND",
        )


async def test_returns_errors_instead_of_partial_results_at_complexity_limits(
    plan_database: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    async with browser(plan_database) as owner:
        await register_and_login(owner)
        plan = await create_impact_plan(
            owner, {"A": "todo", "B": "todo", "C": "todo"}, [("A", "B"), ("B", "C")]
        )
        path = plan.impact_path(plan.tasks["A"])
        for limit, maximum in (("MAX_GRAPH_NODES", 2), ("MAX_GRAPH_EDGES", 1)):
            with monkeypatch.context() as bounds:
                bounds.setattr(dependency_service, limit, maximum)
                result = await owner.get(path)
                assert_error(result, 409, "GRAPH_TOO_LARGE")
                assert "data" not in result.json()

        # A -> B uses two labels and A -> B -> C uses three.
        monkeypatch.setattr(impact_service, "MAX_IMPACT_PATH_ENTRIES", 5)
        assert (await owner.get(path)).status_code == 200
        monkeypatch.setattr(impact_service, "MAX_IMPACT_PATH_ENTRIES", 4)
        result = await owner.get(path)
        assert_error(result, 409, "IMPACT_TOO_LARGE")
        assert "data" not in result.json()


async def test_cyclic_data_and_database_failure_return_safe_errors(
    plan_database: Settings, plan_engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    async with browser(plan_database) as owner:
        await register_and_login(owner)
        plan = await create_impact_plan(
            owner, {"A": "todo", "B": "todo", "C": "todo", "D": "todo"}, [("A", "B"), ("C", "D")]
        )
        path = plan.impact_path(plan.tasks["A"])
        with Session(plan_engine) as db, db.begin():
            # Simulate inconsistent historical data within the disposable database.
            db.add(
                TaskDependency(
                    project_id=plan.project,
                    prerequisite_task_id=UUID(plan.tasks["D"]),
                    dependent_task_id=UUID(plan.tasks["C"]),
                )
            )
        result = await owner.get(path)
        assert_error(result, 409, "INVALID_GRAPH_STATE")
        assert "data" not in result.json()
        assert plan.tasks["C"] not in result.text

        def unavailable(db: Session, project: Project, limit: int) -> Sequence[Task]:
            raise SQLAlchemyError("synthetic private database diagnostic")

        monkeypatch.setattr(dependency_repository, "active_nodes", unavailable)
        result = await owner.get(path)
        assert_error(result, 500, "INTERNAL_ERROR")
        assert "synthetic private database diagnostic" not in result.text


async def test_impact_snapshot_stays_consistent_during_concurrent_task_archive(
    plan_database: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    async with browser(plan_database) as owner:
        await register_and_login(owner)
        plan = await create_impact_plan(
            owner, {"A": "todo", "B": "todo", "C": "todo"}, [("A", "B"), ("B", "C")]
        )
        nodes_read, resume = Event(), Event()
        active_nodes = dependency_repository.active_nodes

        def pause_after_nodes(db: Session, project: Project, limit: int) -> Sequence[Task]:
            nodes = active_nodes(db, project, limit)
            nodes_read.set()
            if not resume.wait(10):
                raise RuntimeError("Test timed out waiting for the concurrent archive")
            return nodes

        monkeypatch.setattr(dependency_repository, "active_nodes", pause_after_nodes)
        path = plan.impact_path(plan.tasks["A"])
        reading = asyncio.create_task(owner.get(path))
        try:
            assert await asyncio.to_thread(nodes_read.wait, 5)
            archived = await write(
                owner, "DELETE", f"{plan.path}/tasks/{plan.tasks['B']}", version=plan.version
            )
            assert archived.status_code == 204, archived.text
        finally:
            resume.set()
            before = await reading
        assert before.status_code == 200, before.text
        assert before.headers["X-Project-Version"] == str(plan.version)
        assert [task["title"] for task in before.json()["data"]["affected_tasks"]] == ["B", "C"]
        after = await owner.get(path)
        assert after.status_code == 200, after.text
        assert after.headers["X-Project-Version"] == str(plan.version + 1)
        assert after.json()["data"]["affected_tasks"] == []
