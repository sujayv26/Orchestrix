"""Public beta admission and tenant boundaries."""

import pytest
from pydantic import ValidationError

from app.core.config import Settings
from tests.integration.api_helpers import (
    browser,
    create_workspace,
    credentials,
    register_and_login,
    registration_code,
    write,
)


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


def test_closed_default() -> None:
    for options in ({"portfolio_demo": True}, {"database_name": "orchestrix_demo"}):
        with pytest.raises(ValidationError):
            Settings(saas_enabled=True, **options)
    with pytest.raises(ValidationError, match="SaaS"):
        Settings(
            saas_enabled=True,
            environment="production",
            database_password="x",
            database_sslmode="verify-full",
            auth_registration_enabled=True,
        )


@pytest.mark.anyio
async def test_seat_and_storage(plan_database: Settings) -> None:
    async with browser(
        plan_database, saas_enabled=True, account_capacity=1, workspaces_per_owner=1
    ) as c:
        await register_and_login(c)
        await create_workspace(c)
        assert (await write(c, "POST", "/workspaces", {"name": "Extra"})).status_code == 409
        data = credentials()
        code = await registration_code(c, data["email"])
        result = await write(c, "POST", "/auth/register", dict(data, full_name="Extra", code=code))
        assert result.status_code == 409
        assert (await write(c, "POST", "/workspaces", {"name": "x" * 263000})).status_code == 413


@pytest.mark.anyio
async def test_private_invite_and_erasure(plan_database: Settings) -> None:
    async with (
        browser(plan_database, saas_enabled=True) as admin,
        browser(plan_database, saas_enabled=True) as member,
        browser(plan_database, saas_enabled=True) as outsider,
    ):
        data = credentials()
        code = await registration_code(admin, data["email"])
        await write(admin, "POST", "/auth/register", dict(data, full_name="Admin", code=code))
        assert (await write(admin, "POST", "/auth/login", data)).status_code == 200
        space = await create_workspace(admin)
        target = await register_and_login(member)
        await register_and_login(outsider)
        close = {"password": data["password"]}
        assert (await write(admin, "DELETE", "/beta/account", close)).status_code == 409
        base = f"/beta/spaces/{space}"
        invite = {"email": target["email"], "role": "viewer"}
        assert (await write(admin, "POST", base + "/invite", invite)).status_code == 204
        assert not (await outsider.get("/api/v1/beta/inbox")).json()["invites"]
        item = (await member.get("/api/v1/beta/inbox")).json()["invites"][0]
        path = "/beta/join/" + item["id"]
        assert (await write(outsider, "POST", path, {})).status_code == 404
        assert (await write(member, "POST", path, {})).status_code == 204
        assert (await write(member, "POST", path, {})).status_code == 404
        assert (await write(member, "POST", base + "/invite", invite)).status_code == 403
        assert (await write(admin, "DELETE", base, close)).status_code == 204
        assert (await member.get(f"/api/v1/workspaces/{space}")).status_code == 404
        assert (await write(admin, "DELETE", "/beta/account", close)).status_code == 204
        assert (await admin.get("/api/v1/auth/me")).status_code == 401
        assert (await write(admin, "POST", "/auth/login", data)).status_code == 401


@pytest.mark.anyio
async def test_agent_limits(plan_database: Settings) -> None:
    from tests.integration.api_helpers import create_project

    async with browser(plan_database, saas_enabled=True, workflows_per_user=1) as client:
        await register_and_login(client)
        space = await create_workspace(client)
        project = (await create_project(client, space)).json()["data"]["id"]
        url = f"/projects/{project}/reports"
        result = await write(client, "POST", url, {})
        assert result.status_code == 200, result.text
        assert (await write(client, "POST", url, {})).status_code == 429


@pytest.mark.anyio
async def test_private_metrics_and_paired_samples(plan_database: Settings) -> None:
    from uuid import UUID, uuid4

    from sqlalchemy.orm import Session

    from app.analytics import report
    from app.core.database import create_migration_engine
    from tests.integration.api_helpers import create_project

    async with (
        browser(plan_database, saas_enabled=True) as client,
        browser(plan_database, saas_enabled=True) as stranger,
    ):
        actor = await register_and_login(client)
        await register_and_login(stranger)
        space = await create_workspace(client)
        await create_project(client, space)
        assert (
            await write(
                client, "POST", f"/workspaces/{space}/projects", {"name": "Sample", "sample": True}
            )
        ).status_code == 201
        url = f"/api/v1/beta/analytics?space={space}&days=7"
        assert (await stranger.get(url)).status_code == 404
        assert (await client.get("/api/v1/beta/analytics")).status_code == 403
        trial = {"correct": True, "corrections": 0, "seconds": 100}
        pair = {
            "key": str(uuid4()),
            "consent": True,
            "task": "dependency",
            "manual": trial,
            "assisted": dict(trial, seconds=60),
            "rating": 4,
        }
        path = f"/beta/spaces/{space}/pilot"
        assert (await write(stranger, "POST", path, pair)).status_code == 404
        assert (await write(client, "POST", path, dict(pair, consent=False))).status_code == 422
        for _ in range(2):
            assert (await write(client, "POST", path, pair)).status_code == 204
        for _ in range(2):
            res = await client.get(url)
            assert res.status_code == 200, res.text
            result = res.json()
            assert result["dau"] == result["wau"] == result["mau"] == 1
            assert result["totals"]["projects"] == result["pilot"][0]["n"] == 1
            assert result["pilot"][0]["savings"] == 40
            assert actor["id"] not in res.text
        engine = create_migration_engine(plan_database)
        try:
            with Session(engine) as db:
                cfg = plan_database.model_copy(update={"environment": "production"})
                assert report(db, cfg, None, 7)["dau"] == 0
                cfg = cfg.model_copy(update={"adoption_accounts": {UUID(actor["id"])}})
                assert report(db, cfg, None, 7)["dau"] == 1
        finally:
            engine.dispose()


@pytest.mark.anyio
async def test_short_read_bursts_queue_without_bypassing_limit(plan_database: Settings) -> None:
    import asyncio

    async with browser(
        plan_database, saas_enabled=True, max_concurrent=1, api_per_minute=6
    ) as client:
        results = await asyncio.gather(*(client.get("/api/v1/auth/options") for _ in range(6)))
        assert all(response.status_code == 200 for response in results)
        assert (await client.get("/api/v1/auth/options")).status_code == 429


@pytest.mark.anyio
async def test_platform_grant_excludes_staff_and_tracks_day_seven(plan_database: Settings) -> None:
    from datetime import UTC, datetime, timedelta
    from uuid import UUID, uuid4

    from sqlalchemy import update
    from sqlalchemy.orm import Session

    from app.core.database import create_migration_engine
    from app.models import Activity, VerifiedEmail

    async with browser(plan_database, saas_enabled=True) as user:
        person = UUID((await register_and_login(user))["id"])
        space = await create_workspace(user)
    async with browser(plan_database, saas_enabled=True) as staff:
        operator = UUID((await register_and_login(staff))["id"])
        await create_workspace(staff)
        route = "/api/v1/beta/analytics?days=30"
        assert (await staff.get(route)).status_code == 403
        now = datetime.now(UTC)
        engine = create_migration_engine(plan_database)
        try:
            with Session(engine) as db, db.begin():
                db.execute(
                    update(VerifiedEmail)
                    .where(VerifiedEmail.user_id == person)
                    .values(verified_at=now - timedelta(days=8))
                )
                for _ in range(2):
                    db.add(
                        Activity(
                            id=uuid4(),
                            actor=person,
                            space=space,
                            kind="search",
                            at=now - timedelta(days=1),
                            outcome="completed",
                        )
                    )
        finally:
            engine.dispose()
        async with browser(plan_database, saas_enabled=True, platform_admins={operator}) as granted:
            granted.cookies.update(staff.cookies)
            assert (await granted.get("/api/v1/beta/inbox")).json()["platform"] is True
            response = await granted.get(route)
            assert response.status_code == 200
            data = response.json()
            assert data["accounts"] == data["personal"] == 1
            assert data["cohort"] == data["returned"] == data["wau"] == 1
            assert data["days"][-2]["counts"]["active"] == 1
            assert str(person) not in response.text and str(space) not in response.text
            assert (await granted.get(f"{route}&space={space}")).status_code == 404
        assert (await staff.get(route)).status_code == 403


@pytest.mark.anyio
async def test_admin_reinstatement_cannot_restore_invitation(plan_database: Settings) -> None:
    async with (
        browser(plan_database, saas_enabled=True) as owner,
        browser(plan_database, saas_enabled=True) as manager,
        browser(plan_database, saas_enabled=True) as guest,
    ):
        await register_and_login(owner)
        other = await register_and_login(manager)
        user = await register_and_login(guest)
        space = await create_workspace(owner)
        path = f"/beta/spaces/{space}/invite"
        first = {"email": other["email"], "role": "manager"}
        assert (await write(owner, "POST", path, first)).status_code == 204
        item = (await manager.get("/api/v1/beta/inbox")).json()["invites"][0]
        assert (await write(manager, "POST", "/beta/join/" + item["id"], {})).status_code == 204
        grant = f"/workspaces/{space}/members/{other['id']}/administrator"
        assert (await write(owner, "PUT", grant)).status_code == 204
        invitation = {"email": user["email"], "role": "viewer"}
        assert (await write(manager, "POST", path, invitation)).status_code == 204
        item = (await guest.get("/api/v1/beta/inbox")).json()["invites"][0]
        assert (await write(owner, "DELETE", grant)).status_code == 204
        assert (await write(owner, "PUT", grant)).status_code == 204
        assert (await write(guest, "POST", "/beta/join/" + item["id"], {})).status_code == 404
        assert not (await guest.get("/api/v1/beta/inbox")).json()["invites"]
