"""Authenticated planning, retry and original-source endpoints."""

from uuid import UUID

from fastapi import APIRouter, Request, Response

from app.agents.workflow import Plan
from app.api.auth_routes import Actor, DBSession
from app.api.browser_security import Browser
from app.api.proposal_routes import ProposalActor, RequestKey
from app.api.workflows import run_workflow
from app.evidence.semantic import request_embeddings
from app.planning import service
from app.planning.schemas import (
    BlockerRequest,
    BlockerRetry,
    BriefRequest,
    BriefRetry,
    PlanningResponse,
    PlanningResult,
    SourceResponse,
)

router = APIRouter(tags=["AI planning"])


async def _execute(
    data: service.RequestData,
    actor: ProposalActor,
    db: DBSession,
    key: RequestKey,
    request: Request,
    response: Response,
    security: Browser,
) -> PlanningResponse:
    command = Plan(data, key, security.settings.planning_evidence_mode, request_embeddings(request))
    result = await run_workflow(command, actor, db, request, response, security)
    assert isinstance(result, PlanningResult)
    response.status_code = 201 if result.status == "draft" else 200
    return PlanningResponse(data=result)


@router.post("/plans", status_code=201, responses={200: {"model": PlanningResponse}})
async def generate_plan(
    data: BriefRequest,
    actor: ProposalActor,
    db: DBSession,
    key: RequestKey,
    request: Request,
    response: Response,
    security: Browser,
) -> PlanningResponse:
    return await _execute(data, actor, db, key, request, response, security)


@router.post("/plans/retry", status_code=201, responses={200: {"model": PlanningResponse}})
async def retry_plan(
    data: BriefRetry,
    actor: ProposalActor,
    db: DBSession,
    key: RequestKey,
    request: Request,
    response: Response,
    security: Browser,
) -> PlanningResponse:
    return await _execute(data, actor, db, key, request, response, security)


@router.post("/updates", status_code=201, responses={200: {"model": PlanningResponse}})
async def analyze_update(
    data: BlockerRequest,
    actor: ProposalActor,
    db: DBSession,
    key: RequestKey,
    request: Request,
    response: Response,
    security: Browser,
) -> PlanningResponse:
    return await _execute(data, actor, db, key, request, response, security)


@router.post("/updates/retry", status_code=201, responses={200: {"model": PlanningResponse}})
async def retry_update(
    data: BlockerRetry,
    actor: ProposalActor,
    db: DBSession,
    key: RequestKey,
    request: Request,
    response: Response,
    security: Browser,
) -> PlanningResponse:
    return await _execute(data, actor, db, key, request, response, security)


@router.get("/projects/{project_id}/planning-sources/{source_version_id}")
def planning_source(
    project_id: UUID, source_version_id: UUID, actor: Actor, db: DBSession, response: Response
) -> SourceResponse:
    response.headers["Cache-Control"] = "no-store"
    return SourceResponse(data=service.read_original(db, project_id, source_version_id, actor.id))
