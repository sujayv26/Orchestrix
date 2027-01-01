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
