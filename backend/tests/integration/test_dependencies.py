"""Verify task dependency APIs, scopes and atomic audit against PostgreSQL."""

import asyncio
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID, uuid4

import httpx
import pytest
from sqlalchemy import event, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session
from sqlalchemy.orm.unitofwork import UOWTransaction

from app.core.config import Settings
from app.models import Membership, Project, TaskDependency, Workspace
from app.plans import dependency_service
from app.workspace_models import WorkspaceAuditEvent
from tests.integration.api_helpers import (
    add_member,
    browser,
    create_project,
    create_workspace,
    csrf_headers,
    register_and_login,
    wait_for_workspace_lock,
    write,
)

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@dataclass(frozen=True)
class DependencyPlan:
    workspace_id: UUID
    project_id: UUID
    tasks: tuple[str, ...]

    @property
    def version(self) -> int:
        return 1 + len(self.tasks)

    @property
    def path(self) -> str:
        return f"/projects/{self.project_id}"

    @property
    def dependencies(self) -> str:
        return f"{self.path}/dependencies"


async def dependency_plan(
    client: httpx.AsyncClient,
    *,
    workspace_id: UUID | None = None,
    statuses: tuple[str, ...] = ("todo", "todo", "todo"),
) -> DependencyPlan:
    workspace = workspace_id if workspace_id is not None else await create_workspace(client)
    project = UUID((await create_project(client, workspace)).json()["data"]["id"])
    task_ids = []
    for index, status in enumerate(statuses, start=1):
        response = await write(
            client,
            "POST",
            f"/projects/{project}/tasks",
            {"title": f"Task {index}", "status": status},
            version=index,
        )
        assert response.status_code == 201, response.text
        task_ids.append(response.json()["data"]["id"])
    return DependencyPlan(workspace, project, tuple(task_ids))


def edge_payload(prerequisite: str, dependent: str) -> dict[str, str]:
    return {"prerequisite_task_id": prerequisite, "dependent_task_id": dependent}


def assert_error(response: httpx.Response, status: int, code: str) -> None:
    assert response.status_code == status, response.text
    assert response.json()["error"]["code"] == code
    assert set(response.json()["error"]) == {"code", "message", "details"}
    assert UUID(response.headers["X-Correlation-ID"])


async def test_create_list_graph_remove_and_audit(plan_database: Settings) -> None:
    async with browser(plan_database) as manager:
        actor = await register_and_login(manager)
        plan = await dependency_plan(
            manager, statuses=("completed", "cancelled", "todo", "blocked")
        )
        a, b, c, d = plan.tasks
        path = plan.dependencies
        first = await write(manager, "POST", path, edge_payload(a, b), version=5)
        assert first.status_code == 201, first.text
        assert first.headers["X-Project-Version"] == "6"
        assert first.json()["meta"] == {"project_version": 6}
        edge = first.json()["data"]
        assert UUID(edge["id"])
        assert edge["project_id"] == str(plan.project_id)
        assert edge["created_at"]
        assert {key: edge[key] for key in edge_payload(a, b)} == edge_payload(a, b)

        second = await write(manager, "POST", path, edge_payload(b, c), version=6)
        assert second.status_code == 201
        second_id = second.json()["data"]["id"]
        page = await manager.get(f"/api/v1{path}", params={"limit": "1"})
        assert page.headers["X-Project-Version"] == "7"
        assert [entry["id"] for entry in page.json()["data"]] == [second_id]
        tail = await manager.get(
            f"/api/v1{path}", params={"cursor": page.json()["meta"]["next_cursor"], "limit": "1"}
        )
        assert tail.json()["data"] == [edge]
        assert tail.json()["meta"] == {"next_cursor": None, "project_version": 7}

        graph = await manager.get(f"/api/v1{plan.path}/graph")
        assert graph.headers["X-Project-Version"] == "7"
        assert graph.json()["meta"] == {"project_version": 7}
        nodes = {node["id"]: node for node in graph.json()["data"]["nodes"]}
        assert nodes == {
            a: {"id": a, "title": "Task 1", "status": "completed"},
            b: {"id": b, "title": "Task 2", "status": "cancelled"},
            c: {"id": c, "title": "Task 3", "status": "todo"},
            d: {"id": d, "title": "Task 4", "status": "blocked"},
        }
        assert {
            item["id"]: (item["source"], item["target"]) for item in graph.json()["data"]["edges"]
        } == {edge["id"]: (a, b), second_id: (b, c)}

        removed = await write(manager, "DELETE", f"{path}/{edge['id']}", version=7)
        assert removed.status_code == 204 and not removed.content
        assert removed.headers["X-Project-Version"] == "8"
        assert_error(
            await write(manager, "DELETE", f"{path}/{edge['id']}", version=8),
            404,
            "RESOURCE_NOT_FOUND",
        )
        history = await manager.get(f"/api/v1{plan.path}/audit")
        changes = [
            entry for entry in history.json()["data"] if entry["action"].startswith("dependency.")
        ]
        assert [entry["action"] for entry in changes] == [
            "dependency.removed",
            "dependency.created",
            "dependency.created",
        ]
        removal, _, creation = changes
        for item, response, before, after in ((creation, first, 5, 6), (removal, removed, 7, 8)):
            assert item["entity_id"] == edge["id"]
            assert item["actor_id"] == actor["id"]
            assert item["workspace_id"] == str(plan.workspace_id)
            assert item["project_id"] == str(plan.project_id)
            assert item["project_version_before"] == before
            assert item["project_version_after"] == after
            assert item["correlation_id"] == response.headers["X-Correlation-ID"]
            assert item["created_at"]
        assert creation["before"] is None and removal["after"] is None
        assert creation["after"] == removal["before"]
        assert {key: creation["after"][key] for key in edge_payload(a, b)} == edge_payload(a, b)


async def test_failed_writes_leave_no_partial_state(plan_database: Settings) -> None:
    async with browser(plan_database) as owner, browser(plan_database) as outsider:
        await register_and_login(owner)
        plan = await dependency_plan(owner)
        assert_error(
            await outsider.get(f"/api/v1{plan.path}/graph"), 401, "AUTHENTICATION_REQUIRED"
        )
        await register_and_login(outsider)
        same_workspace = await dependency_plan(
            owner, workspace_id=plan.workspace_id, statuses=("todo",)
        )
        other_workspace = await dependency_plan(outsider, statuses=("todo",))
        a, b, c = plan.tasks
        payload = edge_payload(a, b)
        path = plan.dependencies
        assert_error(await owner.post(f"/api/v1{path}", json=payload), 403, "CSRF_REJECTED")
        invalid_uuids = (str(uuid4()), same_workspace.tasks[0], other_workspace.tasks[0])
        for task_id in invalid_uuids:
            for endpoints in (edge_payload(a, task_id), edge_payload(task_id, b)):
                assert_error(
                    await write(owner, "POST", path, endpoints, version=4),
                    422,
                    "INVALID_TASK_REFERENCE",
                )
        for arguments, version, status, code in (
            ({"prerequisite_task_id": a}, 4, 422, "VALIDATION_ERROR"),
            (edge_payload(a, "not-a-uuid"), 4, 422, "VALIDATION_ERROR"),
            ({**payload, "id": a}, 4, 422, "VALIDATION_ERROR"),
            (payload, None, 422, "MISSING_PROJECT_VERSION"),
            (payload, "four", 422, "INVALID_PROJECT_VERSION"),
            (payload, 3, 409, "VERSION_CONFLICT"),
            (edge_payload(a, a), 4, 422, "SELF_DEPENDENCY"),
        ):
            assert_error(await write(owner, "POST", path, arguments, version=version), status, code)
        assert (await owner.get(f"/api/v1{path}")).json() == {
            "data": [],
            "meta": {"next_cursor": None, "project_version": 4},
        }
        created = await write(owner, "POST", path, payload, version=4)
        assert created.status_code == 201
        edge_path = f"{path}/{created.json()['data']['id']}"
        assert_error(await owner.delete(f"/api/v1{edge_path}"), 403, "CSRF_REJECTED")
        assert_error(await write(owner, "DELETE", edge_path), 422, "MISSING_PROJECT_VERSION")
        assert_error(await write(owner, "DELETE", edge_path, version=4), 409, "VERSION_CONFLICT")
        assert_error(
            await write(outsider, "DELETE", edge_path, version=5), 404, "RESOURCE_NOT_FOUND"
        )
        assert_error(
            await write(owner, "POST", path, payload, version=5), 409, "DUPLICATE_DEPENDENCY"
        )
        assert_error(
            await write(owner, "POST", path, edge_payload(b, a), version=5),
            409,
            "CIRCULAR_DEPENDENCY",
        )
        assert (await write(owner, "POST", path, edge_payload(b, c), version=5)).status_code == 201
        assert_error(
            await write(owner, "POST", path, edge_payload(c, a), version=6),
            409,
            "CIRCULAR_DEPENDENCY",
        )
        graph = await owner.get(f"/api/v1{plan.path}/graph")
        assert graph.json()["meta"]["project_version"] == 6
        assert len(graph.json()["data"]["edges"]) == 2
        audit = await owner.get(
            f"/api/v1{plan.path}/audit", params={"action": "dependency.created"}
        )
        assert len(audit.json()["data"]) == 2


async def test_role_scope_and_archival_policy(plan_database: Settings) -> None:
    async with (
        browser(plan_database) as admin,
        browser(plan_database) as contributor,
        browser(plan_database) as viewer,
        browser(plan_database) as manager,
    ):
        await register_and_login(admin)
        contributor_id = UUID((await register_and_login(contributor))["id"])
        viewer_id = UUID((await register_and_login(viewer))["id"])
        manager_id = UUID((await register_and_login(manager))["id"])
        plan = await dependency_plan(admin)
        a, b, c = plan.tasks
        payload = edge_payload(a, b)
        for endpoint in (plan.dependencies, f"{plan.path}/graph"):
            assert_error(await contributor.get(f"/api/v1{endpoint}"), 404, "RESOURCE_NOT_FOUND")
        await add_member(admin, plan.workspace_id, contributor_id, "contributor")
        await add_member(admin, plan.workspace_id, viewer_id, "viewer")
        await add_member(admin, plan.workspace_id, manager_id, "manager")
        assert_error(
            await write(viewer, "POST", plan.dependencies, payload, version=4), 403, "ACCESS_DENIED"
        )
        first = await write(contributor, "POST", plan.dependencies, payload, version=4)
        assert first.status_code == 201
        edge_id = first.json()["data"]["id"]
        edge_path = f"{plan.dependencies}/{edge_id}"
        assert_error(await write(viewer, "DELETE", edge_path, version=5), 403, "ACCESS_DENIED")
        assert_error(await viewer.get(f"/api/v1{plan.path}/audit"), 403, "ACCESS_DENIED")
        assert (await viewer.get(f"/api/v1{plan.dependencies}")).status_code == 200
        assert (await viewer.get(f"/api/v1{plan.path}/graph")).status_code == 200

        another = await dependency_plan(admin, workspace_id=plan.workspace_id, statuses=())
        assert_error(
            await write(manager, "DELETE", f"{another.dependencies}/{edge_id}", version=1),
            404,
            "RESOURCE_NOT_FOUND",
        )
        own_project = await dependency_plan(contributor, statuses=())
        assert_error(
            await write(contributor, "DELETE", f"{own_project.dependencies}/{edge_id}", version=1),
            404,
            "RESOURCE_NOT_FOUND",
        )

        assert (
            await write(contributor, "DELETE", f"{plan.path}/tasks/{a}", version=5)
        ).status_code == 204
        assert_error(
            await write(manager, "POST", plan.dependencies, edge_payload(c, a), version=6),
            422,
            "INVALID_TASK_REFERENCE",
        )
        graph = (await viewer.get(f"/api/v1{plan.path}/graph")).json()["data"]
        assert {node["id"] for node in graph["nodes"]} == {b, c}
        assert graph["edges"] == []
        assert len((await viewer.get(f"/api/v1{plan.dependencies}")).json()["data"]) == 1
        removed = await write(contributor, "DELETE", edge_path, version=6)
        assert removed.status_code == 204 and removed.headers["X-Project-Version"] == "7"
        active = await write(manager, "POST", plan.dependencies, edge_payload(b, c), version=7)
        assert active.status_code == 201
        assert (await write(admin, "DELETE", plan.path, version=8)).status_code == 204
        assert_error(await viewer.get(f"/api/v1{plan.path}/graph"), 404, "RESOURCE_NOT_FOUND")
        for endpoint in (plan.dependencies, f"{plan.path}/graph"):
            assert (await viewer.get(f"/api/v1{endpoint}?include_archived=true")).status_code == 200
        assert_error(
            await write(manager, "POST", plan.dependencies, edge_payload(c, b), version=9),
            409,
            "PROJECT_ARCHIVED",
        )
        assert_error(
            await write(
                manager, "DELETE", f"{plan.dependencies}/{active.json()['data']['id']}", version=9
            ),
            409,
            "PROJECT_ARCHIVED",
        )


@pytest.mark.parametrize("operation", ["create", "remove"])
async def test_audit_failure_rolls_back_dependency_and_version(
    plan_database: Settings, plan_engine: Engine, operation: str
) -> None:
    async with browser(plan_database) as manager:
        await register_and_login(manager)
        plan = await dependency_plan(manager, statuses=("todo", "todo"))
        payload = edge_payload(*plan.tasks)
        version = plan.version
        method, path = "POST", plan.dependencies
        if operation == "remove":
            initial = await write(manager, method, path, payload, version=version)
            assert initial.status_code == 201
            path = f"{path}/{initial.json()['data']['id']}"
            method, version = "DELETE", version + 1

        def fail_after_flush(db: Session, flush_context: UOWTransaction) -> None:
            if any(
                isinstance(row, WorkspaceAuditEvent) and row.action.startswith("dependency.")
                for row in db.new
            ):
                raise RuntimeError("Synthetic failure after flushing the audit")

        event.listen(Session, "after_flush", fail_after_flush)
        try:
            failed = await write(
                manager, method, path, payload if method == "POST" else None, version=version
            )
            assert_error(failed, 500, "INTERNAL_ERROR")
        finally:
            event.remove(Session, "after_flush", fail_after_flush)

        with Session(plan_engine) as db:
            assert (
                db.scalar(select(Project.version).where(Project.id == plan.project_id)) == version
            )
            assert len(db.scalars(select(TaskDependency)).all()) == (
                1 if operation == "remove" else 0
            )
            actions = db.scalars(
                select(WorkspaceAuditEvent.action).where(
                    WorkspaceAuditEvent.action.startswith("dependency.")
                )
            ).all()
            assert actions == (["dependency.created"] if operation == "remove" else [])


async def test_graph_limits_are_explicit(
    plan_database: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    async with browser(plan_database) as owner:
        await register_and_login(owner)
        plan = await dependency_plan(owner)
        a, b, c = plan.tasks
        assert (
            await write(owner, "POST", plan.dependencies, edge_payload(a, b), version=4)
        ).status_code == 201
        assert (
            await write(owner, "POST", plan.dependencies, edge_payload(b, c), version=5)
        ).status_code == 201
        graph_path = f"/api/v1{plan.path}/graph"
        with monkeypatch.context() as limits:
            limits.setattr(dependency_service, "MAX_GRAPH_NODES", 2)
            assert_error(await owner.get(graph_path), 409, "GRAPH_TOO_LARGE")
        monkeypatch.setattr(dependency_service, "MAX_GRAPH_EDGES", 1)
        assert_error(await owner.get(graph_path), 409, "GRAPH_TOO_LARGE")
        assert (
            await owner.get(f"/api/v1{plan.dependencies}", params={"limit": "1"})
        ).status_code == 200


@pytest.mark.parametrize("race", ["duplicate", "opposite", "distinct", "archive"])
async def test_concurrent_dependency_writes_commit_in_one_order(
    plan_database: Settings, plan_engine: Engine, race: str
) -> None:
    async with browser(plan_database) as owner:
        await register_and_login(owner)
        plan = await dependency_plan(owner)
        a, b, c = plan.tasks
        forward = edge_payload(a, b)
        competing = {
            "duplicate": forward,
            "opposite": edge_payload(b, a),
            "distinct": edge_payload(b, c),
        }
        path = f"/api/v1{plan.dependencies}"
        headers = {**await csrf_headers(owner), "X-Expected-Project-Version": "4"}
        with Session(plan_engine) as blocker, blocker.begin():
            blocker.execute(
                select(Workspace.id).where(Workspace.id == plan.workspace_id).with_for_update()
            )
            first = asyncio.create_task(owner.post(path, json=forward, headers=headers))
            if race == "archive":
                second = asyncio.create_task(
                    owner.delete(f"/api/v1{plan.path}/tasks/{a}", headers=headers)
                )
            else:
                second = asyncio.create_task(
                    owner.post(path, json=competing[race], headers=headers)
                )
            await wait_for_workspace_lock(plan_engine, 2)

        created, rival = await asyncio.gather(first, second)
        assert sorted([created.status_code, rival.status_code]) in ([201, 409], [204, 409])
        stale = created if created.status_code == 409 else rival
        assert_error(stale, 409, "VERSION_CONFLICT")
        assert stale.json()["error"]["details"] == {"current_project_version": 5}

        audit = (await owner.get(f"/api/v1{plan.path}/audit")).json()["data"]
        committed = [item for item in audit if item["project_version_after"] == 5]
        assert len(committed) == 1 and committed[0]["project_version_before"] == 4
        graph_path = f"/api/v1{plan.path}/graph"
        graph = (await owner.get(graph_path)).json()
        assert graph["meta"]["project_version"] == 5
        assert len(graph["data"]["edges"]) == (0 if rival.status_code == 204 else 1)
        if race == "opposite":
            losing_edge = forward if created.status_code == 409 else competing[race]
            assert_error(
                await write(owner, "POST", plan.dependencies, losing_edge, version=5),
                409,
                "CIRCULAR_DEPENDENCY",
            )
        elif race == "duplicate":
            assert_error(
                await write(owner, "POST", plan.dependencies, forward, version=5),
                409,
                "DUPLICATE_DEPENDENCY",
            )
        elif race == "archive" and rival.status_code == 204:
            assert_error(
                await write(owner, "POST", plan.dependencies, forward, version=5),
                422,
                "INVALID_TASK_REFERENCE",
            )
        elif race == "archive":
            assert (
                await write(owner, "DELETE", f"{plan.path}/tasks/{a}", version=5)
            ).status_code == 204
            assert (await owner.get(graph_path)).json()["data"]["edges"] == []
            assert len((await owner.get(path)).json()["data"]) == 1


async def test_pending_dependency_write_rechecks_revoked_membership(
    plan_database: Settings, plan_engine: Engine
) -> None:
    async with browser(plan_database) as admin, browser(plan_database) as contributor:
        await register_and_login(admin)
        actor_id = UUID((await register_and_login(contributor))["id"])
        plan = await dependency_plan(admin, statuses=("todo", "todo"))
        await add_member(admin, plan.workspace_id, actor_id, "contributor")
        path = f"/api/v1{plan.dependencies}"
        headers = {**await csrf_headers(contributor), "X-Expected-Project-Version": "3"}
        with Session(plan_engine) as revocation, revocation.begin():
            revocation.execute(
                select(Workspace.id).where(Workspace.id == plan.workspace_id).with_for_update()
            )
            queued = asyncio.create_task(
                contributor.post(path, json=edge_payload(*plan.tasks), headers=headers)
            )
            await wait_for_workspace_lock(plan_engine, 1)
            membership = revocation.get(Membership, (plan.workspace_id, actor_id))
            assert membership is not None
            membership.revoked_at = datetime.now(UTC)

        assert_error(await queued, 404, "RESOURCE_NOT_FOUND")
        assert_error(await contributor.get(f"/api/v1{plan.path}/graph"), 404, "RESOURCE_NOT_FOUND")
        assert (await admin.get(path)).json() == {
            "data": [],
            "meta": {"next_cursor": None, "project_version": 3},
        }
        assert (
            await admin.get(f"/api/v1{plan.path}/audit", params={"action": "dependency.created"})
        ).json()["data"] == []
