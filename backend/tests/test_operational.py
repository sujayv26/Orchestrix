"""Contract and lifecycle checks for the foundation API."""

import httpx
import pytest

from app.core.config import Settings
from app.main import create_app

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


async def test_liveness_is_independent_of_database_configuration(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("ORCHESTRIX_DATABASE_PASSWORD", raising=False)
    app = create_app(Settings(environment="testing", _env_file=None))

    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client,
    ):
        health = await client.get("/health")
        ready = await client.get("/ready")

    assert health.status_code == 200
    assert health.json() == {"status": "healthy", "service": "orchestrix-api"}
    assert ready.status_code == 503
    assert ready.json()["error"]["code"] == "SERVICE_UNAVAILABLE"
    assert not app.state.started


async def test_readiness_requires_completed_startup() -> None:
    app = create_app(Settings(environment="testing", _env_file=None))

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        assert (await client.get("/health")).status_code == 200
        assert (await client.get("/ready")).status_code == 503


async def test_local_openapi_lists_only_implemented_operational_routes() -> None:
    app = create_app(Settings(environment="local", _env_file=None))

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        assert (await client.get("/docs")).status_code == 200
        schema = await client.get("/openapi.json")

    assert schema.status_code == 200
    paths = schema.json()["paths"]
    assert {"/health", "/ready", "/api/v1/auth/login", "/api/v1/auth/csrf"} <= paths.keys()


async def test_testing_environment_disables_local_documentation() -> None:
    app = create_app(Settings(environment="testing", _env_file=None))

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        assert (await client.get("/docs")).status_code == 404
        assert (await client.get("/openapi.json")).status_code == 404
