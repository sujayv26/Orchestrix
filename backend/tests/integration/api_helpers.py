"""Browser-style API requests against the PostgreSQL integration environment."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from secrets import token_urlsafe
from typing import Any
from uuid import UUID, uuid4

import httpx
from sqlalchemy import text
from sqlalchemy.engine import Engine

from app.core.config import Settings
from app.main import create_app

ORIGIN = "https://app.example.com"


class BrowserClient(httpx.AsyncClient):
    """Only the in-process test client owns this synthetic inbox."""

    def __init__(self, app: Any) -> None:
        super().__init__(transport=httpx.ASGITransport(app=app), base_url=ORIGIN)
        self.inbox: dict[tuple[str, str], str] = {}
        app.state.mailer = self.deliver

    def deliver(self, email: str, purpose: str, code: str) -> None:
        self.inbox[email, purpose] = code


@asynccontextmanager
async def browser(
    settings: Settings, *, register: bool = True, **config: object
) -> AsyncIterator[BrowserClient]:
    settings = settings.model_copy(
        update={"auth_trusted_origins": (ORIGIN,), "auth_registration_enabled": register, **config}
    )
    app = create_app(settings)
    async with (
        app.router.lifespan_context(app),
        BrowserClient(app) as client,
    ):
        yield client


async def csrf_headers(client: httpx.AsyncClient) -> dict[str, str]:
    response = await client.get("/api/v1/auth/csrf")
    assert response.status_code == 200
    return {"Origin": ORIGIN, "X-CSRF-Token": str(response.json()["csrf_token"])}


async def write(
    client: httpx.AsyncClient,
    method: str,
    path: str,
    json: dict[str, Any] | None = None,
    *,
    version: int | str | None = None,
) -> httpx.Response:
    headers = await csrf_headers(client)
    if version is not None:
        headers["X-Expected-Project-Version"] = str(version)
    return await client.request(method, f"/api/v1{path}", json=json, headers=headers)


def credentials() -> dict[str, str]:
    return {"email": f"{uuid4().hex}@example.com", "password": token_urlsafe(24)}


async def registration_code(client: httpx.AsyncClient, email: str) -> str:
    assert isinstance(client, BrowserClient)
    response = await write(
        client, "POST", "/auth/email-code", {"email": email, "purpose": "register"}
    )
    assert response.status_code == 204
    return client.inbox.pop((email.strip().lower(), "register"))


async def register_and_login(client: httpx.AsyncClient) -> dict[str, Any]:
    data = credentials()
    registration = await write(
        client,
        "POST",
        "/auth/register",
        {"full_name": "Test User", **data, "code": await registration_code(client, data["email"])},
    )
    assert registration.status_code == 204, registration.text
    result = await write(client, "POST", "/auth/login", data)
    assert result.status_code == 200, result.text
    actor: dict[str, Any] = result.json()
    return actor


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


async def create_project(
    client: httpx.AsyncClient, workspace: UUID, name: str = "Plan"
) -> httpx.Response:
    response = await write(client, "POST", f"/workspaces/{workspace}/projects", {"name": name})
    assert response.status_code == 201, response.text
    assert response.headers["X-Project-Version"] == "1"
    return response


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
