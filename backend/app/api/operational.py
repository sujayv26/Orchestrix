"""Root application liveness and readiness probes."""

from typing import Literal

from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel

from app.api.errors import ErrorEnvelope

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
    """Check application startup. Database checks are added in Milestone 1.3."""
    if not request.app.state.started:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE)
    return Readiness(checks={"application": "ready"})
