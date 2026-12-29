"""Read-only project intelligence endpoints."""

from uuid import UUID

from fastapi import APIRouter, Request, Response

from app.api.auth_routes import Actor, DBSession
from app.api.browser_security import Browser
from app.api.github_access import authorize
from app.intelligence import service
from app.intelligence.schemas import Report

router = APIRouter(prefix="/projects/{project_id}", tags=["intelligence"])


@router.get("/reports")
@router.post("/reports")
def report(
    project_id: UUID,
    request: Request,
    response: Response,
    actor: Actor,
    db: DBSession,
    security: Browser,
) -> dict[str, Report]:
    response.headers["Cache-Control"] = "no-store"
    authorize(request, db, security, actor.id, project_id)
    return {"data": service.report(db, project_id, actor.id)}
