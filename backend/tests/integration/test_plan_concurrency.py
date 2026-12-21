"""Force real PostgreSQL lock contention at the project write boundary."""

import asyncio
from uuid import UUID

import pytest
from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models import Membership, Task, Workspace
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


@pytest.mark.parametrize("mode", ["projects", "tasks", "archive"])
async def test_competing_plan_mutations_commit_once(
    plan_database: Settings,
    plan_engine: Engine,
    mode: str,
) -> None:
    async with browser(plan_database) as admin:
        await register_and_login(admin)
        workspace = await create_workspace(admin)
        project = (await create_project(admin, workspace)).json()["data"]["id"]
        project_path = f"/api/v1/projects/{project}"
        if mode == "projects":
            version = 1
            task_path = ""
        else:
            created = await write(
                admin, "POST", f"/projects/{project}/tasks", {"title": "Original"}, version=1
            )
            assert created.status_code == 201
            task_path = f"{project_path}/tasks/{created.json()['data']['id']}"
            version = 2
        headers = {**await csrf_headers(admin), "X-Expected-Project-Version": str(version)}
        with Session(plan_engine) as blocker, blocker.begin():
            assert (
                blocker.scalar(
                    select(Workspace.id).where(Workspace.id == workspace).with_for_update()
                )
                == workspace
            )
            if mode == "projects":
                first = asyncio.create_task(
                    admin.patch(project_path, json={"name": "First"}, headers=headers)
                )
                second = asyncio.create_task(
                    admin.patch(project_path, json={"name": "Second"}, headers=headers)
                )
            else:
                first = asyncio.create_task(
                    admin.patch(task_path, json={"title": "First"}, headers=headers)
                )
                if mode == "tasks":
                    second = asyncio.create_task(
                        admin.patch(task_path, json={"title": "Second"}, headers=headers)
                    )
                else:
                    second = asyncio.create_task(admin.delete(project_path, headers=headers))
            await wait_for_workspace_lock(plan_engine, 2)
        responses = await asyncio.gather(first, second)
        assert sorted(response.status_code for response in responses) in ([200, 409], [204, 409])
        rejected = next(response for response in responses if response.status_code == 409)
        assert rejected.json()["error"]["code"] == "VERSION_CONFLICT"
        latest = await admin.get(project_path, params={"include_archived": "true"})
        assert latest.json()["data"]["version"] == version + 1
        if mode == "archive":
            assert (latest.json()["data"]["archived_at"] is not None) == (
                responses[1].status_code == 204
            )
        with Session(plan_engine) as db:
            audits = db.scalars(
                select(WorkspaceAuditEvent).where(
                    WorkspaceAuditEvent.project_id == UUID(project),
                )
            ).all()
            assert len(audits) == version + 1
            assert (
                sum(event.details["project_version_after"] == version + 1 for event in audits) == 1
            )


async def test_assignment_race_with_membership_revocation(
    plan_database: Settings,
    plan_engine: Engine,
) -> None:
    async with browser(plan_database) as admin, browser(plan_database) as member:
        await register_and_login(admin)
        user = UUID((await register_and_login(member))["id"])
        workspace = await create_workspace(admin)
        await add_member(admin, workspace, user, "contributor")
        project = (await create_project(admin, workspace)).json()["data"]["id"]
        result = await write(
            admin, "POST", f"/projects/{project}/tasks", {"title": "Race"}, version=1
        )
        assert result.status_code == 201
        task_id = UUID(result.json()["data"]["id"])
        headers = await csrf_headers(admin)
        with Session(plan_engine) as blocker, blocker.begin():
            assert (
                blocker.scalar(
                    select(Workspace.id).where(Workspace.id == workspace).with_for_update()
                )
                == workspace
            )
            assignment = asyncio.create_task(
                admin.patch(
                    f"/api/v1/projects/{project}/tasks/{task_id}",
                    json={"assigned_to": str(user)},
                    headers={**headers, "X-Expected-Project-Version": "2"},
                )
            )
            revocation = asyncio.create_task(
                admin.delete(
                    f"/api/v1/workspaces/{workspace}/members/{user}",
                    headers=headers,
                )
            )
            await wait_for_workspace_lock(plan_engine, 2)
        assigned, revoked = await asyncio.gather(assignment, revocation)
        assert revoked.status_code == 204
        assert assigned.status_code in {200, 422}
        if assigned.status_code == 422:
            assert assigned.json()["error"]["code"] == "INELIGIBLE_ASSIGNEE"
        current = await admin.get(f"/api/v1/projects/{project}")
        assert current.json()["data"]["version"] == (4 if assigned.status_code == 200 else 2)
        assert (await member.get(f"/api/v1/projects/{project}")).status_code == 404
        with Session(plan_engine) as db:
            task = db.get(Task, task_id)
            membership = db.get(Membership, (workspace, user))
            assert task is not None and task.assigned_to is None
            assert membership is not None and membership.revoked_at is not None
            history = db.scalars(
                select(WorkspaceAuditEvent).where(
                    WorkspaceAuditEvent.project_id == UUID(project),
                    WorkspaceAuditEvent.action == "task.assignment_cleared",
                )
            ).all()
            assert len(history) == (1 if assigned.status_code == 200 else 0)
