"""Verify safe HTTP errors and correlation across responses and operational logs."""

import json
from uuid import UUID

import httpx
import pytest
from fastapi import HTTPException

from app.core.config import Settings
from app.main import create_app

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


async def test_http_errors_preserve_status_and_allow_header() -> None:
    app = create_app(Settings(environment="testing", _env_file=None))
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        missing = await client.get("/api/v1/nonexistent")
        wrong_method = await client.post("/health")
        unavailable = await client.get("/ready")

    assert missing.status_code == 404
    assert missing.json() == {
        "error": {"code": "RESOURCE_NOT_FOUND", "message": "Not Found", "details": {}}
    }
    assert wrong_method.status_code == 405
    assert wrong_method.headers["allow"] == "GET"
    assert wrong_method.json()["error"]["code"] == "METHOD_NOT_ALLOWED"
    assert unavailable.status_code == 503
    assert unavailable.json()["error"]["code"] == "SERVICE_UNAVAILABLE"
    for response in (missing, wrong_method, unavailable):
        assert UUID(response.headers["X-Correlation-ID"]).version == 4


async def test_validation_errors_have_safe_details() -> None:
    app = create_app(Settings(environment="testing", _env_file=None))

    @app.get("/validation-probe")
    async def requires_int(value: int) -> dict[str, int]:
        return {"value": value}

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.get("/validation-probe", params={"value": "private-test-value"})

    assert response.status_code == 422
    assert response.json() == {
        "error": {
            "code": "VALIDATION_ERROR",
            "message": "Request validation failed.",
            "details": {"error_count": 1},
        }
    }
    assert "private-test-value" not in response.text


async def test_http_exception_details_are_not_exposed() -> None:
    app = create_app(Settings(environment="testing", _env_file=None))

    @app.get("/failure-probe")
    async def reject() -> None:
        raise HTTPException(status_code=403, detail="private-http-detail")

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.get("/failure-probe")

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "ACCESS_DENIED"
    assert "private-http-detail" not in response.text


async def test_correlated_logs_do_not_include_caller_input_or_exception_message(
    capsys: pytest.CaptureFixture[str],
) -> None:
    app = create_app(Settings(environment="testing", log_level="INFO", _env_file=None))

    @app.get("/items/{item_id}")
    async def fail(item_id: str) -> None:
        raise RuntimeError(f"private-exception-{item_id}")

    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client,
    ):
        response = await client.get(
            "/items/private-path",
            params={"value": "private-query"},
            headers={"X-Correlation-ID": "caller-controlled"},
        )
        other = await client.get("/health")

    assert response.status_code == 500
    assert response.json() == {
        "error": {
            "code": "INTERNAL_ERROR",
            "message": "An unexpected error occurred.",
            "details": {},
        }
    }
    correlation_id = response.headers["X-Correlation-ID"]
    assert UUID(correlation_id).version == 4
    assert correlation_id != other.headers["X-Correlation-ID"]
    logs = capsys.readouterr().err
    records = [json.loads(line) for line in logs.splitlines()]
    correlated = [record for record in records if record.get("correlation_id") == correlation_id]
    assert [record["event"] for record in correlated] == ["request.failed", "request.completed"]
    assert correlated[1]["route"] == "/items/{item_id}"
    assert correlated[1]["status_code"] == 500
    assert correlated[1]["duration_ms"] >= 0
    assert "private" not in logs
    assert "caller-controlled" not in logs
    assert "private" not in response.text
