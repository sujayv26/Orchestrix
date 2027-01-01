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
