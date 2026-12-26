"""Task validation, permission boundaries, queries and audit API checks."""

from uuid import UUID

import pytest
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models import User
from tests.integration.api_helpers import (
    ORIGIN,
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


async def test_eligible_assignees_are_scoped_to_task_writers(
    plan_database: Settings,
    plan_engine: Engine,
) -> None:
    async with (
        browser(plan_database) as manager,
        browser(plan_database) as contributor,
        browser(plan_database) as viewer,
        browser(plan_database) as outsider,
        browser(plan_database) as inactive,
    ):
        manager_id = (await register_and_login(manager))["id"]
        contributor_id = (await register_and_login(contributor))["id"]
        viewer_id = (await register_and_login(viewer))["id"]
        inactive_id = (await register_and_login(inactive))["id"]
        outsider_id = (await register_and_login(outsider))["id"]
        workspace = await create_workspace(manager)
        await add_member(manager, workspace, UUID(contributor_id), "contributor")
        await add_member(manager, workspace, UUID(viewer_id), "viewer")
        await add_member(manager, workspace, UUID(inactive_id), "manager")
        await add_member(manager, workspace, UUID(outsider_id), "contributor")
        assert (
            await write(manager, "DELETE", f"/workspaces/{workspace}/members/{outsider_id}")
        ).status_code == 204
        with Session(plan_engine) as db, db.begin():
            account = db.get(User, UUID(inactive_id))
            assert account is not None
            account.is_active = False
        project = (await create_project(manager, workspace)).json()["data"]["id"]
        path = f"/api/v1/projects/{project}/eligible-assignees"
        first = await contributor.get(path, params={"limit": 1})
        assert first.status_code == 200
        assert first.headers["cache-control"] == "no-store"
        first_item = first.json()[0]
        second = await contributor.get(path, params={"limit": 1, "after": first_item["user_id"]})
        assert second.status_code == 200
        second_item = second.json()[0]
        assert [first_item["user_id"], second_item["user_id"]] == sorted(
            [manager_id, contributor_id]
        )
        assert all(set(item) == {"user_id", "full_name"} for item in (first_item, second_item))
        assert (await manager.get(path)).json() == [first_item, second_item]
        assert (await contributor.get(path, params={"limit": 101})).status_code == 422
        assert (await viewer.get(path)).status_code == 403
        assert (await outsider.get(path)).status_code == 404
        assert (await contributor.get(f"/api/v1/workspaces/{workspace}/members")).status_code == 403
        archived = await write(manager, "DELETE", f"/projects/{project}", version=1)
        assert archived.status_code == 204
        assert (await contributor.get(path)).status_code == 404
        missing_project = "00000000-0000-0000-0000-000000000001"
        assert (
            await manager.get(f"/api/v1/projects/{missing_project}/eligible-assignees")
        ).status_code == 404
        async with browser(plan_database) as anonymous:
            assert (await anonymous.get(path)).status_code == 401


async def test_task_assignment_validation_completion_and_archive(
    plan_database: Settings,
    plan_engine: Engine,
) -> None:
    async with (
        browser(plan_database) as manager,
        browser(plan_database) as contributor,
        browser(plan_database) as viewer,
        browser(plan_database) as outsider,
    ):
        manager_id = (await register_and_login(manager))["id"]
        contributor_id = (await register_and_login(contributor))["id"]
        viewer_id = (await register_and_login(viewer))["id"]
        outsider_id = (await register_and_login(outsider))["id"]
        workspace = await create_workspace(manager)
        other_workspace = await create_workspace(outsider)
        await add_member(manager, workspace, UUID(contributor_id), "contributor")
        await add_member(manager, workspace, UUID(viewer_id), "viewer")
        project = (await create_project(manager, workspace)).json()["data"]["id"]
        other_project = (await create_project(outsider, other_workspace)).json()["data"]["id"]
        path = f"/projects/{project}/tasks"
        assert (await outsider.get(f"/api/v1{path}")).status_code == 404
        assert (
            await write(viewer, "POST", path, {"title": "Denied"}, version=1)
        ).status_code == 403
        assert (
            await contributor.post(f"/api/v1{path}", json={"title": "No CSRF"})
        ).status_code == 403
        preflight = await contributor.options(
            f"/api/v1{path}",
            headers={
                "Origin": ORIGIN,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "X-CSRF-Token, X-Expected-Project-Version",
            },
        )
        assert preflight.status_code == 200
        assert "X-Expected-Project-Version" in preflight.headers["access-control-allow-headers"]
        assert (await write(contributor, "POST", path, {"title": "No version"})).json()["error"][
            "code"
        ] == "MISSING_PROJECT_VERSION"
        for invalid_payload in (
            {"title": " "},
            {"title": "n" * 251},
            {"status": "at_risk"},
            {"priority": "urgent"},
            {"duration_minutes": 0},
            {"duration_minutes": 1.5},
            {"duration_minutes": True},
            {"duration_minutes": 2147483648},
            {"due_at": "2028-12-22T09:00:00"},
            {"due_at": 123456},
            {"created_by": manager_id},
            {"project_id": other_project},
            {"completed_at": "2028-12-20T12:00:00Z"},
        ):
            result = await write(
                contributor, "POST", path, {"title": "Invalid", **invalid_payload}, version=1
            )
            assert result.status_code == 422, result.text
        for assignee in (viewer_id, outsider_id):
            invalid = await write(
                contributor, "POST", path, {"title": "Invalid", "assigned_to": assignee}, version=1
            )
            assert (
                invalid.status_code == 422
                and invalid.json()["error"]["code"] == "INELIGIBLE_ASSIGNEE"
            )
        promoted = await write(
            manager,
            "PATCH",
            f"/workspaces/{workspace}/members/{viewer_id}",
            {"role": "contributor"},
        )
        assert promoted.status_code == 200
        with Session(plan_engine) as db, db.begin():
            account = db.get(User, UUID(viewer_id))
            assert account is not None
            account.is_active = False
        invalid = await write(
            contributor, "POST", path, {"title": "Inactive", "assigned_to": viewer_id}, version=1
        )
        assert (
            invalid.status_code == 422 and invalid.json()["error"]["code"] == "INELIGIBLE_ASSIGNEE"
        )
        invalid_order = await write(
            contributor,
            "POST",
            path,
            {
                "title": "Date",
                "start_at": "2028-12-11T00:00:00Z",
                "due_at": "2028-12-10T00:00:00Z",
            },
            version=1,
        )
        assert (
            invalid_order.status_code == 422
            and invalid_order.json()["error"]["code"] == "INVALID_TASK_DATES"
        )
        result = await write(
            contributor,
            "POST",
            path,
            {
                "title": "Checkout",
                "description": "Checkout work",
                "assigned_to": contributor_id,
                "start_at": "2028-12-10T09:00:00+05:30",
                "due_at": "2028-12-11T03:30:00Z",
                "duration_minutes": 25,
            },
            version=1,
        )
        assert result.status_code == 201, result.text
        assert result.headers["X-Project-Version"] == "2"
        task = result.json()["data"]
        assert (
            task["created_by"] == contributor_id
            and task["status"] == "todo"
            and task["priority"] == "medium"
        )
        assert task["completed_at"] is None and task["workspace_id"] == str(workspace)
        item = f"{path}/{task['id']}"
        assert (
            await outsider.get(f"/api/v1/projects/{other_project}/tasks/{task['id']}")
        ).status_code == 404
        assert (await contributor.get(f"/api/v1{item}")).json() == result.json()

        duplicate = await write(
            contributor, "PATCH", item, {"start_at": "2028-12-10T03:30:00Z"}, version=2
        )
        assert duplicate.json() == result.json()
        invalid_update = await write(
            contributor, "PATCH", item, {"due_at": "2028-12-09T03:30:00Z"}, version=2
        )
        assert invalid_update.status_code == 422
        completed = await write(contributor, "PATCH", item, {"status": "completed"}, version=2)
        assert completed.json()["data"]["completed_at"] is not None
        repeated = await write(contributor, "PATCH", item, {"status": "completed"}, version=3)
        assert repeated.json() == completed.json()
        cancelled = await write(
            contributor, "PATCH", item, {"status": "cancelled", "assigned_to": None}, version=3
        )
        assert cancelled.json()["data"]["completed_at"] is None
        assert cancelled.json()["data"]["archived_at"] is None
        assert cancelled.json()["data"]["assigned_to"] is None
        reassigned = await write(
            contributor, "PATCH", item, {"assigned_to": manager_id, "due_at": None}, version=4
        )
        assert reassigned.json()["data"]["assigned_to"] == manager_id
        assert reassigned.json()["data"]["duration_minutes"] == 25
        archived = await write(contributor, "DELETE", item, version=5)
        assert archived.status_code == 204 and archived.headers["X-Project-Version"] == "6"
        assert (await write(contributor, "DELETE", item, version=6)).headers[
            "X-Project-Version"
        ] == "6"
        assert (await contributor.get(f"/api/v1{item}")).status_code == 404
        historical = await contributor.get(f"/api/v1{item}?include_archived=true")
        assert historical.json()["data"]["status"] == "cancelled"
        assert historical.json()["data"]["archived_at"] is not None
        assert (
            await write(manager, "DELETE", f"/projects/{project}", version=6)
        ).status_code == 204
        assert (await contributor.get(f"/api/v1{path}")).status_code == 404
        assert (await contributor.get(f"/api/v1{item}?include_archived=true")).status_code == 200
        denied = await write(contributor, "POST", path, {"title": "Archived parent"}, version=7)
        assert denied.status_code == 409 and denied.json()["error"]["code"] == "PROJECT_ARCHIVED"


async def test_task_cursor_filters_counts_and_manager_audit(plan_database: Settings) -> None:
    async with browser(plan_database) as admin, browser(plan_database) as viewer:
        actor_id = (await register_and_login(admin))["id"]
        viewer_id = UUID((await register_and_login(viewer))["id"])
        workspace = await create_workspace(admin)
        await add_member(admin, workspace, viewer_id, "viewer")
        project = (await create_project(admin, workspace)).json()["data"]["id"]
        second_project = (await create_project(admin, workspace, "Second")).json()["data"]["id"]
        path = f"/projects/{project}/tasks"
        values = (
            {
                "title": "Alpha_%",
                "status": "completed",
                "priority": "high",
                "assigned_to": actor_id,
            },
            {"title": "Alpha_%", "status": "todo", "priority": "low"},
            {"title": "Zulu", "status": "blocked", "priority": "high"},
        )
        for version, data in enumerate(values, start=1):
            result = await write(admin, "POST", path, data, version=version)
            assert result.status_code == 201
            if version == 1:
                assert result.json()["data"]["completed_at"] is not None
        assert (
            await write(
                admin,
                "POST",
                f"/projects/{second_project}/tasks",
                {
                    "title": "In progress",
                    "status": "in_progress",
                },
                version=1,
            )
        ).status_code == 201
        listing = await viewer.get(f"/api/v1{path}", params={"sort": "title", "limit": 1})
        cursor = listing.json()["meta"]["next_cursor"]
        more = await viewer.get(
            f"/api/v1{path}", params={"sort": "title", "limit": 2, "cursor": cursor}
        )
        assert [item["title"] for item in more.json()["data"]] == ["Alpha_%", "Zulu"]
        assert listing.json()["data"][0]["id"] not in {item["id"] for item in more.json()["data"]}
        assert more.json()["meta"] == {"next_cursor": None, "project_version": 4}
        assert (
            await viewer.get(
                f"/api/v1/projects/{second_project}/tasks",
                params={
                    "sort": "title",
                    "cursor": cursor,
                },
            )
        ).status_code == 422
        matches = await viewer.get(
            f"/api/v1{path}",
            params={
                "q": "_",
                "priority": "high",
                "status": "completed",
                "assigned_to": actor_id,
            },
        )
        assert [item["title"] for item in matches.json()["data"]] == ["Alpha_%"]
        assert (await viewer.get(f"/api/v1{path}", params={"q": "missing"})).json()["data"] == []
        task_id = matches.json()["data"][0]["id"]
        assert (
            await viewer.get(f"/api/v1/projects/{second_project}/tasks/{task_id}")
        ).status_code == 404
        assert (
            await write(viewer, "PATCH", f"{path}/{task_id}", {"title": "Denied"}, version=4)
        ).status_code == 403
        dashboard = await viewer.get(f"/api/v1/projects/{project}/dashboard")
        assert dashboard.json()["data"] == {
            "total_active_tasks": 3,
            "todo": 1,
            "in_progress": 0,
            "blocked": 1,
            "completed": 1,
            "cancelled": 0,
        }
        workspace_counts = await viewer.get(f"/api/v1/workspaces/{workspace}/summary")
        assert workspace_counts.json()["total_active_tasks"] == 4
        assert workspace_counts.json()["total_active_projects"] == 2
        assert (await write(admin, "DELETE", f"{path}/{task_id}", version=4)).status_code == 204
        dashboard = await viewer.get(f"/api/v1/projects/{project}/dashboard")
        assert dashboard.json()["data"]["completed"] == 0
        assert dashboard.json()["data"]["total_active_tasks"] == 2
        audit_path = f"/api/v1/projects/{project}/audit"
        assert (await viewer.get(audit_path)).status_code == 403
        result = await admin.get(
            audit_path, params={"action": "task.archived", "actor_id": actor_id}
        )
        assert result.status_code == 200, result.text
        (event,) = result.json()["data"]
        assert event["entity_id"] == task_id and event["before"]["archived_at"] is None
        assert event["after"]["archived_at"] is not None
        assert event["project_version_before"] == 4 and event["project_version_after"] == 5
        with_dates = await admin.get(
            audit_path, params={"from": "2020-01-01T00:00:00Z", "to": "2099-01-01T00:00:00Z"}
        )
        assert with_dates.status_code == 200, with_dates.text
        assert len(with_dates.json()["data"]) == 5
        head = await admin.get(audit_path, params={"limit": 1})
        tail = await admin.get(
            audit_path, params={"limit": 10, "cursor": head.json()["meta"]["next_cursor"]}
        )
        assert tail.status_code == 200
        assert len(tail.json()["data"]) == 4 and tail.json()["meta"]["next_cursor"] is None
        assert head.json()["data"][0]["id"] not in {item["id"] for item in tail.json()["data"]}
        assert (await write(admin, "DELETE", f"/projects/{project}", version=5)).status_code == 204
        assert (await admin.get(audit_path)).status_code == 200
        workspace_counts = await viewer.get(f"/api/v1/workspaces/{workspace}/summary")
        assert workspace_counts.json()["total_active_tasks"] == 1
