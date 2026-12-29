"""Exercise the actual FastAPI and PostgreSQL path using a deterministic GitHub transport."""

import asyncio
from uuid import UUID, uuid4

import httpx
import pytest
from sqlalchemy import func, select, update
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.github.models import Connection, Receipt, Snapshot
from app.github.provider import GitHub
from app.github.service import Integration
from app.models import Membership
from app.workspace_models import WorkspaceAuditEvent
from tests.integration.api_helpers import add_member, browser, register_and_login, write
from tests.integration.test_approval import official
from tests.integration.test_proposals import Plan, assert_error, make_plan
from tests.test_github_provider import GRANT, META, TOKEN, issue

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


class Fixture:
    def __init__(self) -> None:
        self.rows = [issue(), issue(2), {"pull_request": {}}]
        self.status = 200
        self.calls = 0
        self.integration = Integration((), GitHub(TOKEN, 3, httpx.MockTransport(self.send)))

    def send(self, request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        self.calls += 1
        if self.status != 200:
            return httpx.Response(self.status, text=TOKEN.get_secret_value())
        return httpx.Response(200, json=self.rows if request.url.path.endswith("/issues") else META)

    def grant(self, plan: Plan, *users: UUID) -> None:
        project = UUID(plan.project)
        self.integration.grants[project] = GRANT.model_copy(
            update={
                "workspace_id": plan.workspace,
                "project_id": project,
                "user_ids": frozenset(users),
            }
        )


@pytest.fixture
def github(monkeypatch: pytest.MonkeyPatch) -> Fixture:
    fake = Fixture()
    monkeypatch.setattr(Integration, "configure", staticmethod(lambda _: fake.integration))
    return fake


async def login(client: httpx.AsyncClient) -> UUID:
    return UUID((await register_and_login(client))["id"])


async def connect(client: httpx.AsyncClient, path: str) -> str:
    response = await write(client, "PUT", path + "/connection", {"repository_id": "77"})
    assert response.status_code == 200, response.text
    return str(response.json()["data"]["connection_id"])


async def test_scope_and_roles(plan_database: Settings, github: Fixture) -> None:
    async with (
        browser(plan_database) as admin,
        browser(plan_database) as viewer,
        browser(plan_database) as manager,
        browser(plan_database) as other,
    ):
        owner = await login(admin)
        plan = await make_plan(admin)
        path = plan.path + "/integrations/github"
        url = "/api/v1" + path
        assert (await other.get(url)).status_code == 401
        reader = await login(viewer)
        operator = await login(manager)
        outsider = await login(other)
        await add_member(admin, plan.workspace, reader, "viewer")
        await add_member(admin, plan.workspace, operator, "manager")
        assert not (await admin.get(url)).json()["data"]["available"]
        github.grant(plan, owner, operator, outsider)
        assert (await other.get(url)).status_code == 404
        assert "example/orbit" not in (await viewer.get(url)).text
        select_repo = {"repository_id": "77"}
        assert_error(
            await write(viewer, "POST", path + "/verify", select_repo), 403, "GITHUB_NOT_GRANTED"
        )
        github.grant(plan, owner, operator, reader)
        for user in (viewer, manager):
            assert_error(
                await write(user, "PUT", path + "/connection", select_repo), 403, "ACCESS_DENIED"
            )
        assert (await admin.put(url + "/connection", json=select_repo)).status_code == 403
        assert (
            await write(admin, "PUT", path + "/connection", {"repository_id": "78"})
        ).status_code == 403
        assert (
            await write(admin, "PUT", path + "/connection", {**select_repo, "token": "x"})
        ).status_code == 422
        assert github.calls == 0
        assert (await write(manager, "POST", path + "/verify", select_repo)).status_code == 200
        cid = await connect(admin, path)
        data = {"connection_id": cid, "request_id": str(uuid4())}
        assert_error(await write(viewer, "POST", path + "/imports", data), 403, "ACCESS_DENIED")
        assert (await write(manager, "POST", path + "/imports", data)).status_code == 200
        rows = (await viewer.get(url + "/issues")).json()["data"]
        assert len(rows) == 2
        detail = url + "/issues/" + rows[0]["id"]
        assert (await other.get(detail)).status_code == 404
        github.status = 404
        revoked = await viewer.get(detail)
        assert_error(revoked, 403, "GITHUB_ACCESS_DENIED")
        assert TOKEN.get_secret_value() not in revoked.text
        github.status = 429
        assert_error(
            await write(manager, "POST", path + "/imports", {**data, "request_id": str(uuid4())}),
            429,
            "GITHUB_RATE_LIMITED",
        )
        assert (await write(admin, "DELETE", path + "/connection/" + cid)).status_code == 200
        assert_error(await viewer.get(detail), 409, "GITHUB_NOT_CONNECTED")
        # Recreate the test transport after the simulated rate-limit window.
        github.status = 200
        github.integration.provider = GitHub(TOKEN, 3, httpx.MockTransport(github.send))
        assert await connect(admin, path) != cid
        assert_error(
            await write(manager, "POST", path + "/imports", data), 409, "GITHUB_CONNECTION_CHANGED"
        )
        assert (await write(admin, "DELETE", path + "/connection/" + cid)).status_code == 409


async def test_repeat_and_rollback(
    plan_database: Settings, plan_engine: Engine, github: Fixture
) -> None:
    async with browser(plan_database) as admin:
        owner = await login(admin)
        plan = await make_plan(admin)
        github.grant(plan, owner)
        before = await official(admin, plan)
        path = plan.path + "/integrations/github"
        url = "/api/v1" + path + "/issues"
        cid = await connect(admin, path)
        assert await connect(admin, path) == cid
        data = {"connection_id": cid, "request_id": str(uuid4())}
        first, second = await asyncio.gather(
            *(write(admin, "POST", path + "/imports", data) for _ in range(2))
        )
        assert first.status_code == second.status_code == 200, (first.text, second.text)
        assert first.json() == second.json()
        result = first.json()["data"]
        assert (result["scanned"], result["imported"], result["skipped"]) == (3, 2, 1)
        assert (
            await write(admin, "POST", path + "/imports", {**data, "page": 2})
        ).status_code == 409
        data["request_id"] = str(uuid4())
        github.rows = [{**issue(), "title": "External edit"}]
        assert (await write(admin, "POST", path + "/imports", data)).json()["data"]["imported"] == 0
        first_page = (await admin.get(url, params={"limit": 1})).json()
        cursor = first_page["meta"]["next_cursor"]
        assert cursor
        last = (await admin.get(url, params={"cursor": cursor})).json()["data"]
        assert len(last) == 1 and last != first_page["data"]
        assert (await admin.get(url, params={"state": "closed"})).json()["data"] == []
        assert (
            await admin.get(url, params={"cursor": cursor, "state": "closed"})
        ).status_code == 422
        detail = (await admin.get(url + "/" + last[0]["id"])).json()["data"]
        assert detail["title"] == "Restore test fixture" and "<script>" in detail["body"]
        assert detail["source_url"] == "https://github.com/example/orbit/issues/" + detail["number"]
        assert detail["labels"] == ["bug"] and detail["assignees"] == ["demo"]
        github.rows = [issue(3), {**issue(), "id": 9000}]
        data["request_id"] = str(uuid4())
        assert_error(
            await write(admin, "POST", path + "/imports", data), 409, "GITHUB_IDENTITY_CONFLICT"
        )
        assert await official(admin, plan) == before
        with Session(plan_engine) as db:
            assert db.scalar(select(func.count()).select_from(Snapshot)) == 2
            assert db.scalar(select(func.count()).select_from(Receipt)) == 2
            events = db.scalars(
                select(WorkspaceAuditEvent).where(WorkspaceAuditEvent.action.like("github.%"))
            ).all()
            assert sorted(e.action for e in events) == [
                "github.connected",
                "github.imported",
                "github.imported",
            ]
            assert all(
                e.project_id == UUID(plan.project) and "script" not in str(e.details)
                for e in events
            )
            with pytest.raises(IntegrityError):
                db.execute(update(Connection).values(workspace_id=uuid4()))


async def test_membership_revoked_in_flight(
    plan_database: Settings, plan_engine: Engine, github: Fixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    async with browser(plan_database) as admin, browser(plan_database) as manager:
        owner = await login(admin)
        operator = await login(manager)
        plan = await make_plan(admin)
        await add_member(admin, plan.workspace, operator, "manager")
        github.grant(plan, owner, operator)
        path = plan.path + "/integrations/github"
        cid = await connect(admin, path)

        def revoke(request: httpx.Request) -> httpx.Response:
            if request.url.path.endswith("/issues"):
                with plan_engine.begin() as conn:
                    conn.execute(
                        update(Membership)
                        .where(
                            Membership.workspace_id == plan.workspace,
                            Membership.user_id == operator,
                        )
                        .values(revoked_at=func.now())
                    )
            return github.send(request)

        monkeypatch.setattr(
            github.integration, "provider", GitHub(TOKEN, 3, httpx.MockTransport(revoke))
        )
        result = await write(
            manager, "POST", path + "/imports", {"connection_id": cid, "request_id": str(uuid4())}
        )
        assert result.status_code == 404
        with Session(plan_engine) as db:
            assert db.scalar(select(func.count()).select_from(Snapshot)) == 0
