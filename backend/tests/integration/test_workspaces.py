"""PostgreSQL authorization, isolation, audits and concurrent administration."""

import asyncio
from uuid import UUID, uuid4

import httpx
import pytest
from sqlalchemy import func, select, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.api.errors import APIError
from app.core.config import Settings
from app.models import Membership, Project, Task
from app.workspace_models import WorkspaceAuditEvent
from app.workspaces import (
    CONTRIBUTOR_ROLES,
    MANAGER_ROLES,
    Role,
    WorkspaceChange,
    require_project,
    require_task,
    require_workspace,
    revoke_membership,
)
from tests.integration.api_helpers import browser, csrf_headers, register_and_login, write

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


async def create_workspace(client: httpx.AsyncClient, name: str = "Workspace") -> UUID:
    result = await write(client, "POST", "/workspaces", {"name": name})
    assert result.status_code == 201, result.text
    assert result.json()["role"] == "manager" and result.json()["is_workspace_admin"]
    return UUID(result.json()["id"])


async def add_member(client: httpx.AsyncClient, space: UUID, user: UUID, role: str) -> None:
    result = await write(
        client, "POST", f"/workspaces/{space}/members", {"user_id": str(user), "role": role}
    )
    assert result.status_code == 201, result.text
    assert not result.json()["is_workspace_admin"]


async def test_workspace_roles_and_untrusted_identifiers(
    migrated_database: Settings, migrated_engine: Engine
) -> None:
    async with browser(migrated_database) as admin, browser(migrated_database) as member:
        admin_id = UUID((await register_and_login(admin))["id"])
        member_id = UUID((await register_and_login(member))["id"])
        alpha = await create_workspace(admin, "Alpha")
        beta = await create_workspace(member, "Beta")
        space = f"/workspaces/{alpha}"
        member_path = f"{space}/members/{member_id}"
        assert (await member.get(f"/api/v1{space}")).status_code == 404
        assert (await admin.get(f"/api/v1/workspaces/{beta}")).status_code == 404
        assert (
            await write(
                member,
                "POST",
                "/workspaces",
                {
                    "name": "Forged",
                    "created_by": str(admin_id),
                    "role": "manager",
                },
            )
        ).status_code == 422
        assert (
            await write(
                admin,
                "POST",
                f"{space}/members",
                {
                    "user_id": str(uuid4()),
                    "role": "viewer",
                },
            )
        ).status_code == 404
        assert (
            await write(
                admin,
                "POST",
                f"{space}/members",
                {
                    "user_id": str(member_id),
                    "role": "manager",
                    "is_workspace_admin": True,
                },
            )
        ).status_code == 422
        await add_member(admin, alpha, member_id, "viewer")
        listed = await member.get("/api/v1/workspaces")
        assert {row["id"]: row["role"] for row in listed.json()} == {
            str(alpha): "viewer",
            str(beta): "manager",
        }
        assert len((await member.get("/api/v1/workspaces?limit=1")).json()) == 1
        assert (await member.get(f"/api/v1{space}")).status_code == 200
        assert (await member.get(f"/api/v1{space}/members")).status_code == 403
        assert (await write(member, "PATCH", member_path, {"role": "manager"})).status_code == 403
        invalid_grant = await write(admin, "PUT", f"{member_path}/administrator")
        assert invalid_grant.json()["error"]["code"] == "ADMIN_REQUIRES_MANAGER"
        last_admin = await write(admin, "PATCH", f"{space}/members/{admin_id}", {"role": "viewer"})
        assert last_admin.json()["error"]["code"] == "LAST_WORKSPACE_ADMIN"
        with Session(migrated_engine) as db:
            creator = db.get(Membership, (alpha, admin_id))
            assert (
                creator is not None and creator.role == Role.MANAGER and creator.is_workspace_admin
            )
            with pytest.raises(APIError):
                require_workspace(db, alpha, member_id, roles=CONTRIBUTOR_ROLES)
        assert (
            await write(admin, "PATCH", member_path, {"role": "contributor"})
        ).status_code == 200
        with Session(migrated_engine) as db:
            assert (
                require_workspace(db, alpha, member_id, roles=CONTRIBUTOR_ROLES).membership.role
                == Role.CONTRIBUTOR
            )
            with pytest.raises(APIError):
                require_workspace(db, alpha, member_id, roles=MANAGER_ROLES)
        assert (await write(admin, "PATCH", member_path, {"role": "manager"})).status_code == 200
        assert (await write(member, "PATCH", space, {"name": "Denied"})).status_code == 403
        assert (await write(admin, "PUT", f"{member_path}/administrator")).status_code == 204
        assert (await write(member, "PATCH", space, {"name": "Delegated"})).status_code == 200
        assert (await write(admin, "DELETE", f"{member_path}/administrator")).status_code == 204
        assert (await write(member, "PATCH", space, {"name": "Denied"})).status_code == 403
        members = await admin.get(f"/api/v1{space}/members")
        assert {item["user_id"] for item in members.json()} == {str(admin_id), str(member_id)}


@pytest.mark.parametrize("revoke", [True, False])
async def test_assignment_cleanup_scopes_versions_and_audit(
    migrated_database: Settings, migrated_engine: Engine, revoke: bool
) -> None:
    async with browser(migrated_database) as admin, browser(migrated_database) as member:
        admin_id = UUID((await register_and_login(admin))["id"])
        member_id = UUID((await register_and_login(member))["id"])
        alpha = await create_workspace(admin)
        beta = await create_workspace(member)
        await add_member(admin, alpha, member_id, "contributor")
        with Session(migrated_engine) as db, db.begin():
            first = Project(name="First", workspace_id=alpha, created_by=admin_id, status="active")
            second = Project(
                name="Second", workspace_id=alpha, created_by=admin_id, status="active"
            )
            other = Project(name="Other", workspace_id=beta, created_by=member_id, status="active")
            db.add_all([first, second, other])
            db.flush()
            projects = (first.id, second.id, other.id)
            ids = []
            for index, project in enumerate((first, first, second, other, first)):
                task = Task(
                    project=project,
                    title="Assigned",
                    status="todo",
                    priority="low",
                    assigned_to=member_id,
                    created_by=project.created_by,
                    archived_at=first.created_at if index == 4 else None,
                )
                db.add(task)
                db.flush()
                ids.append(task.id)
            access = require_workspace(db, alpha, admin_id)
            assert require_project(db, access, first.id).id == first.id
            assert require_task(db, access, first.id, ids[0]).id == ids[0]
            for project_id, task_id in ((other.id, ids[3]), (first.id, ids[2]), (first.id, ids[4])):
                with pytest.raises(APIError) as denied:
                    require_task(db, access, project_id, task_id)
                assert denied.value.status_code == 404
        path = f"/workspaces/{alpha}/members/{member_id}"
        response = await write(
            admin, "DELETE" if revoke else "PATCH", path, None if revoke else {"role": "viewer"}
        )
        assert response.status_code == (204 if revoke else 200)
        assert (await member.get(f"/api/v1/workspaces/{alpha}")).status_code == (
            404 if revoke else 200
        )
        assert (await member.get(f"/api/v1/workspaces/{beta}")).json()["role"] == "manager"
        with Session(migrated_engine) as db:
            for index, task_id in enumerate(ids):
                stored_task = db.get(Task, task_id)
                assert stored_task is not None
                assert stored_task.assigned_to == (None if index < 3 else member_id)
            versions = db.scalars(select(Project.version).where(Project.id.in_(projects))).all()
            assert sorted(versions) == [1, 2, 2]
            events = list(
                db.scalars(
                    select(WorkspaceAuditEvent).where(
                        WorkspaceAuditEvent.workspace_id == alpha,
                        WorkspaceAuditEvent.action == "task.assignment_cleared",
                    )
                )
            )
            assert {event.entity_id for event in events} == set(ids[:3])
            assert {event.correlation_id for event in events} == {
                UUID(response.headers["X-Correlation-ID"])
            }
            assert all(
                event.details["before"] == {"assigned_to": str(member_id)} for event in events
            )
            assert all(event.details["project_version"] == 2 for event in events)
            row = db.get(Membership, (alpha, member_id))
            assert row is not None and (row.revoked_at is not None) == revoke
        if revoke:
            await add_member(admin, alpha, member_id, "viewer")
            assert (await member.get(f"/api/v1/workspaces/{alpha}")).json()["role"] == "viewer"


async def wait_for_workspace_lock(engine: Engine, waiters: int) -> None:
    def count_waiters() -> int:
        with engine.connect() as connection:
            return int(
                connection.scalar(
                    text(
                        "SELECT count(*) FROM pg_stat_activity WHERE datname = current_database() "
                        "AND wait_event_type = 'Lock' AND query LIKE '%workspaces%FOR UPDATE%'"
                    )
                )
            )

    async with asyncio.timeout(8):
        while await asyncio.to_thread(count_waiters) < waiters:
            await asyncio.sleep(0.05)


@pytest.mark.parametrize("operation", ["last_admin", "queued_revocation"])
async def test_concurrent_admin_changes(
    migrated_database: Settings, migrated_engine: Engine, operation: str
) -> None:
    async with browser(migrated_database) as first, browser(migrated_database) as second:
        first_id = UUID((await register_and_login(first))["id"])
        second_id = UUID((await register_and_login(second))["id"])
        space = await create_workspace(first, "Original")
        await add_member(first, space, second_id, "manager")
        assert (
            await write(first, "PUT", f"/workspaces/{space}/members/{second_id}/administrator")
        ).status_code == 204
        first_headers, second_headers = await asyncio.gather(
            csrf_headers(first), csrf_headers(second)
        )
        path = f"/api/v1/workspaces/{space}"
        with Session(migrated_engine) as blocker, blocker.begin():
            require_workspace(blocker, space, first_id, administrator=True, lock=True)
            if operation == "last_admin":
                removal = asyncio.create_task(
                    first.delete(
                        f"{path}/members/{first_id}/administrator",
                        headers=first_headers,
                    )
                )
                waiting = asyncio.create_task(
                    second.patch(
                        f"{path}/members/{second_id}",
                        json={"role": "viewer"},
                        headers=second_headers,
                    )
                )
                await wait_for_workspace_lock(migrated_engine, 2)
            else:
                waiting = asyncio.create_task(
                    second.patch(path, json={"name": "Denied"}, headers=second_headers)
                )
                await wait_for_workspace_lock(migrated_engine, 1)
                membership = blocker.get(Membership, (space, second_id))
                assert membership is not None
                revoke_membership(blocker, WorkspaceChange(first_id, uuid4()), membership)
        if operation == "last_admin":
            results = await asyncio.gather(removal, waiting)
            assert sorted(result.status_code for result in results) in ([200, 409], [204, 409])
            conflict = next(result for result in results if result.status_code == 409)
            assert conflict.json()["error"]["code"] == "LAST_WORKSPACE_ADMIN"
        else:
            assert (await waiting).status_code == 404
            assert (await first.get(path)).json()["name"] == "Original"
        with Session(migrated_engine) as db:
            assert (
                db.scalar(
                    select(func.count())
                    .select_from(Membership)
                    .where(
                        Membership.workspace_id == space,
                        Membership.is_workspace_admin.is_(True),
                        Membership.revoked_at.is_(None),
                    )
                )
                == 1
            )
