"""Root application liveness and readiness probes."""

from hmac import compare_digest
from typing import Literal

from fastapi import APIRouter, HTTPException, Request, Response, status
from pydantic import BaseModel

from app.api.errors import ErrorEnvelope
from app.core.database import Database

router = APIRouter(tags=["operations"])


class Liveness(BaseModel):
    status: Literal["healthy"] = "healthy"
    service: Literal["orchestrix-api"] = "orchestrix-api"


class Readiness(BaseModel):
    status: Literal["ready"] = "ready"
    checks: dict[str, Literal["ready"]]


@router.get("/health")
async def health() -> Liveness:
    """Confirm the application process can serve requests."""
    return Liveness()


@router.get("/ready", responses={503: {"model": ErrorEnvelope}})
async def ready(request: Request) -> Readiness:
    """Check completed application startup and required PostgreSQL connectivity."""
    database: Database | None = request.app.state.database
    started = request.app.state.started
    connected = bool(started and database is not None and await database.is_ready())
    request.app.state.metrics.probe(started, connected)
    if not connected:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE)
    return Readiness(checks={"application": "ready", "database": "ready"})


@router.get("/metrics", include_in_schema=False)
async def export_metrics(request: Request) -> Response:
    """Disabled by default. Browser sessions never authorize a scrape."""
    secret = request.app.state.browser_security.settings.metrics_token
    supplied = request.headers.get("authorization", "")
    if not secret or not compare_digest(
        supplied.encode(), b"Bearer " + secret.get_secret_value().encode()
    ):
        raise HTTPException(404)
    return Response(
        request.app.state.metrics.render(),
        media_type="text/plain; version=0.0.4",
        headers={"Cache-Control": "no-store"},
    )
