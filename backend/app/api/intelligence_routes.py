"""Read-only project intelligence endpoints."""

from uuid import UUID

from fastapi import APIRouter, Request, Response
from fastapi.concurrency import run_in_threadpool

from app.api.auth_routes import Actor, DBSession, current_user
from app.api.browser_security import Browser
from app.api.errors import APIError
from app.api.evidence_routes import EvidenceRoute
from app.api.github_access import authorize
from app.intelligence import provider, service
from app.intelligence.schemas import Answer, Question, Report

router = APIRouter(
    prefix="/projects/{project_id}", tags=["intelligence"], route_class=EvidenceRoute
)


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


@router.post("/questions")
async def ask(
    project_id: UUID,
    data: Question,
    request: Request,
    response: Response,
    actor: Actor,
    db: DBSession,
    security: Browser,
) -> dict[str, Answer]:
    response.headers["Cache-Control"] = "no-store"
    await run_in_threadpool(service.preflight, db, project_id, actor.id)
    intent = await provider.interpret(data.question, UUID(request.state.correlation_id))
    user = await run_in_threadpool(current_user, request, security, db)
    if user.id != actor.id:
        raise APIError(401, "AUTHENTICATION_REQUIRED")
    if intent.kind not in ("reviews", "changes", "unclear"):
        await run_in_threadpool(authorize, request, db, security, actor.id, project_id)
    result = await run_in_threadpool(
        service.answer, db, project_id, actor.id, intent, data.question
    )
    return {"data": result}
