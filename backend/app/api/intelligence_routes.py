"""Read-only project intelligence endpoints."""

from uuid import UUID

from fastapi import APIRouter, Request, Response

from app.agents.workflow import Read
from app.api.auth_routes import DBSession
from app.api.browser_security import Browser
from app.api.evidence_routes import EvidenceRoute
from app.api.proposal_routes import ProposalActor
from app.api.workflows import run_workflow
from app.intelligence.schemas import Answer, Question, Report

router = APIRouter(
    prefix="/projects/{project_id}", tags=["intelligence"], route_class=EvidenceRoute
)


@router.get("/reports")
@router.post("/reports")
async def report(
    project_id: UUID,
    request: Request,
    response: Response,
    actor: ProposalActor,
    db: DBSession,
    security: Browser,
) -> dict[str, Report]:
    result = await run_workflow(Read(project_id), actor, db, request, response, security)
    assert isinstance(result, Report)
    return {"data": result}


@router.post("/questions")
async def ask(
    project_id: UUID,
    data: Question,
    request: Request,
    response: Response,
    actor: ProposalActor,
    db: DBSession,
    security: Browser,
) -> dict[str, Answer]:
    result = await run_workflow(Read(project_id, data), actor, db, request, response, security)
    assert isinstance(result, Answer)
    return {"data": result}
