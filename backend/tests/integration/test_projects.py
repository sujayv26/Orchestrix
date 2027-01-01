"""Workspace project endpoints, plan version preconditions and transactional audit."""

from uuid import UUID, uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models import Project
from app.workspace_models import WorkspaceAuditEvent
from app.workspaces import WorkspaceChange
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


async def test_project_lifecycle_versions_and_audit(
    plan_database: Settings, plan_engine: Engine
) -> None:
    async with browser(plan_database) as client:
        creator = await register_and_login(client)
        workspace = await create_workspace(client)
        created = await create_project(client, workspace, "  Store  ")
        project = created.json()["data"]
        path = f"/projects/{project['id']}"
        assert project["name"] == "Store"
        assert project["created_by"] == creator["id"]
        assert project["workspace_id"] == str(workspace) and project["status"] == "planned"
        assert project["created_at"] == project["updated_at"] and project["archived_at"] is None

        read = await client.get(f"/api/v1{path}")
        assert read.json()["data"] == project
        missing = await write(client, "PATCH", path, {"name": "No version"})
        assert (
            missing.status_code == 422
            and missing.json()["error"]["code"] == "MISSING_PROJECT_VERSION"
        )
        for invalid in ("0", "1.0", "-2", "1, 1", "9223372036854775808"):
            response = await write(client, "PATCH", path, {"name": "Bad version"}, version=invalid)
            assert (
                response.status_code == 422
                and response.json()["error"]["code"] == "INVALID_PROJECT_VERSION"
            )
        for field, value in (
            ("name", None),
            ("version", 1),
            ("workspace_id", str(workspace)),
            ("status", "archived"),
        ):
            assert (
                await write(client, "PATCH", path, {field: value}, version=1)
            ).status_code == 422
        updated = await write(
            client, "PATCH", path, {"description": "Demo", "status": "active"}, version=1
        )
        assert updated.status_code == 200 and updated.json()["meta"]["project_version"] == 2
        assert updated.json()["data"]["created_at"] == project["created_at"]
        noop = await write(client, "PATCH", path, {"description": "Demo"}, version=2)
        assert noop.json() == updated.json()
        stale = await write(client, "PATCH", path, {"description": "Demo"}, version=1)
        assert stale.status_code == 409 and stale.json()["error"]["details"] == {
            "current_project_version": 2
        }
        cleared = await write(
            client, "PATCH", path, {"description": None, "status": "on_hold"}, version=2
        )
        assert cleared.json()["data"]["description"] is None
        completed = await write(client, "PATCH", path, {"status": "completed"}, version=3)
        assert completed.status_code == 200 and completed.json()["data"]["status"] == "completed"
        archived = await write(client, "DELETE", path, version=4)
        assert archived.status_code == 204 and archived.headers["X-Project-Version"] == "5"
        repeat = await write(client, "DELETE", path, version=5)
        assert repeat.status_code == 204 and repeat.headers["X-Project-Version"] == "5"
        assert (await client.get(f"/api/v1{path}")).status_code == 404
        historical = await client.get(f"/api/v1{path}?include_archived=true")
        assert historical.json()["data"]["status"] == "archived"
        assert historical.json()["data"]["archived_at"] is not None
        assert (
            await write(client, "PATCH", path, {"name": "Archived"}, version=5)
        ).status_code == 409
        assert (await client.get(f"/api/v1/workspaces/{workspace}/projects")).json()["data"] == []
        listing = await client.get(
            f"/api/v1/workspaces/{workspace}/projects?include_archived=true&status=archived"
        )
        assert [item["id"] for item in listing.json()["data"]] == [project["id"]]

    with Session(plan_engine) as db:
        persisted = db.get(Project, UUID(project["id"]))
        assert persisted is not None and persisted.version == 5
        events = list(
            db.scalars(
                select(WorkspaceAuditEvent)
                .where(
                    WorkspaceAuditEvent.project_id == persisted.id,
                )
                .order_by(WorkspaceAuditEvent.created_at)
            )
        )
        assert [event.action for event in events] == [
            "project.created",
            "project.updated",
            "project.updated",
            "project.updated",
            "project.archived",
        ]
        assert events[0].actor_id == UUID(creator["id"])
        assert events[-1].correlation_id == UUID(archived.headers["X-Correlation-ID"])
        assert events[-1].details["project_version_before"] == 4
        assert events[-1].details["project_version_after"] == 5


async def test_project_permissions_and_search_cursor(plan_database: Settings) -> None:
    async with browser(plan_database) as owner, browser(plan_database) as member:
        await register_and_login(owner)
        member_id = UUID((await register_and_login(member))["id"])
        workspace = await create_workspace(owner)
        own_space = await create_workspace(member)
        projects = f"/workspaces/{workspace}/projects"
        other = (await create_project(member, own_space, "Other % project")).json()["data"]["id"]
        for name in ("Zulu", "Alpha", "Alpha", "Literal % text"):
            await create_project(owner, workspace, name)
        match = await owner.get(f"/api/v1{projects}", params={"q": "%", "limit": 1})
        assert [row["name"] for row in match.json()["data"]] == ["Literal % text"]
        assert match.json()["meta"]["next_cursor"] is None
        assert (await owner.get(f"/api/v1/projects/{other}")).status_code == 404
        assert (await member.get(f"/api/v1{projects}")).status_code == 404
        assert (await write(member, "POST", projects, {"name": "Foreign"})).status_code == 404
        await add_member(owner, workspace, member_id, "contributor")
        assert (await write(member, "POST", projects, {"name": "Denied"})).status_code == 403
        first = await member.get(f"/api/v1{projects}", params={"sort": "name", "limit": 1})
        cursor = first.json()["meta"]["next_cursor"]
        first_id = first.json()["data"][0]["id"]
        second = await member.get(
            f"/api/v1{projects}", params={"sort": "name", "limit": 3, "cursor": cursor}
        )
        assert [row["name"] for row in second.json()["data"]] == ["Alpha", "Literal % text", "Zulu"]
        assert first_id not in {row["id"] for row in second.json()["data"]}
        assert second.json()["meta"]["next_cursor"] is None
        for params in (
            {"cursor": "bad", "sort": "name"},
            {"cursor": cursor, "sort": "-name"},
            {"limit": 101},
        ):
            assert (await member.get(f"/api/v1{projects}", params=params)).status_code == 422
        assert (
            await write(member, "PATCH", f"/projects/{first_id}", {"name": "Denied"}, version=1)
        ).status_code == 403
        assert (
            await write(member, "DELETE", f"/projects/{first_id}", version=1)
        ).status_code == 403
        await write(
            owner, "PATCH", f"/workspaces/{workspace}/members/{member_id}", {"role": "viewer"}
        )
        assert (await member.get(f"/api/v1/projects/{first_id}")).status_code == 200
        await write(owner, "DELETE", f"/workspaces/{workspace}/members/{member_id}")
        assert (
            await member.get(f"/api/v1/projects/{first_id}?include_archived=true")
        ).status_code == 404
        assert (await owner.get(f"/api/v1/projects/{uuid4()}")).status_code == 404


async def test_failed_project_audit_rolls_back_plan(
    plan_database: Settings,
    plan_engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with browser(plan_database) as client:
        await register_and_login(client)
        workspace = await create_workspace(client)
        created = await create_project(client, workspace)
        project_id = UUID(created.json()["data"]["id"])
        original = WorkspaceChange.audit

        def fail_after_staging(self: WorkspaceChange, *args: object, **kwargs: object) -> None:
            original(self, *args, **kwargs)  # type: ignore[arg-type]
            raise RuntimeError("Synthetic failure after staging the audit")

        monkeypatch.setattr(WorkspaceChange, "audit", fail_after_staging)
        result = await write(
            client, "PATCH", f"/projects/{project_id}", {"name": "Rolled back"}, version=1
        )
        assert result.status_code == 500
        assert (await client.get(f"/api/v1/projects/{project_id}")).json() == created.json()
        with Session(plan_engine) as db:
            assert (
                len(
                    db.scalars(
                        select(WorkspaceAuditEvent).where(
                            WorkspaceAuditEvent.project_id == project_id,
                        )
                    ).all()
                )
                == 1
            )


async def test_manager_only_sample_and_independent_task(
    plan_database: Settings, plan_engine: Engine
) -> None:
    async with browser(plan_database) as manager, browser(plan_database) as viewer:
        await register_and_login(manager)
        space = await create_workspace(manager)
        member = await register_and_login(viewer)
        await add_member(manager, space, UUID(member["id"]), "viewer")
        path = f"/workspaces/{space}/projects"
        body = {"name": "Example", "sample": True}
        assert (await write(viewer, "POST", path, body)).status_code == 403
        created = await write(manager, "POST", path, body)
        assert created.status_code == 201
        project = created.json()["data"]
        assert project["name"].startswith("Sample - ") and project["version"] == 10
        response = await manager.get(f"/api/v1/projects/{project['id']}/graph")
        graph = response.json()["data"]
        assert len(graph["nodes"]) == 5 and len(graph["edges"]) == 4
        with Session(plan_engine) as db:
            events = db.scalars(
                select(WorkspaceAuditEvent).where(
                    WorkspaceAuditEvent.project_id == UUID(project["id"])
                )
            ).all()
            assert len(events) == 10
