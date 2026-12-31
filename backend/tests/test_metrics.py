"""Ensure monitoring never exposes identifiers or browser credentials."""

from uuid import uuid4

from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.agents.events import Event, Execution
from app.core.config import Settings
from app.main import create_app


def test_metrics_are_private_and_bounded() -> None:
    token = uuid4().hex
    config = Settings(environment="testing", database_password=None, metrics_token=SecretStr(token))
    app = create_app(config)
    with TestClient(app) as client:
        assert client.get("/metrics").status_code == 404
        assert client.get("/metrics", headers={"Authorization": "Bearer bad"}).status_code == 404
        assert client.get("/ready").status_code == 503
        client.get("/api/v1/" + token)
        trace = Execution(
            correlation_id=uuid4(),
            route="brief",
            provider="offline_mock",
            events=[Event(tool="planner", status="failed")],
            ms=125,
        )
        app.state.metrics.graph(trace, True, True)
        app.state.metrics.failure("provider")
        response = client.get("/metrics", headers={"Authorization": "Bearer " + token})
        assert response.status_code == 200
        assert response.headers["cache-control"] == "no-store"
        assert token not in response.text and str(trace.correlation_id) not in response.text
        for sample in (
            "ready 0",
            "database_up 0",
            'requests_total{scope="api",status="4xx"} 1',
            'workflow_seconds_sum{route="brief"} 0.125',
            "workflow_retries_total 1",
            "workflow_failures_total 1",
            'tool_total{tool="planner",status="failed"} 1',
            'provider_failures_total{source="provider"} 1',
        ):
            assert sample in response.text


def test_disabled_by_default() -> None:
    with TestClient(create_app(Settings(environment="testing", metrics_token=None))) as client:
        assert client.get("/metrics").status_code == 404
