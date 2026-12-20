"""Browser-style API requests against the PostgreSQL integration environment."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from secrets import token_urlsafe
from typing import Any
from uuid import uuid4

import httpx

from app.core.config import Settings
from app.main import create_app

ORIGIN = "https://app.example.com"


@asynccontextmanager
async def browser(
    settings: Settings, *, register: bool = True, **config: object
) -> AsyncIterator[httpx.AsyncClient]:
    settings = settings.model_copy(
        update={"auth_trusted_origins": (ORIGIN,), "auth_registration_enabled": register, **config}
    )
    app = create_app(settings)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url=ORIGIN) as client,
    ):
        yield client


async def csrf_headers(client: httpx.AsyncClient) -> dict[str, str]:
    response = await client.get("/api/v1/auth/csrf")
    assert response.status_code == 200
    return {"Origin": ORIGIN, "X-CSRF-Token": str(response.json()["csrf_token"])}


async def write(
    client: httpx.AsyncClient, method: str, path: str, json: dict[str, Any] | None = None
) -> httpx.Response:
    return await client.request(
        method, f"/api/v1{path}", json=json, headers=await csrf_headers(client)
    )


def credentials() -> dict[str, str]:
    return {"email": f"{uuid4().hex}@example.com", "password": token_urlsafe(24)}


async def register_and_login(client: httpx.AsyncClient) -> dict[str, Any]:
    data = credentials()
    registration = await write(client, "POST", "/auth/register", {"full_name": "Test User", **data})
    assert registration.status_code == 204, registration.text
    result = await write(client, "POST", "/auth/login", data)
    assert result.status_code == 200, result.text
    actor: dict[str, Any] = result.json()
    return actor
