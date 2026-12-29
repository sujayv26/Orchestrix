"""Authenticated planning, retry and original-source endpoints."""

from uuid import UUID

from fastapi import APIRouter, Request, Response
from fastapi.concurrency import run_in_threadpool

from app.api.auth_routes import Actor, DBSession
from app.api.browser_security import Browser
from app.api.errors import APIError
from app.api.github_access import authorize
from app.api.proposal_routes import ProposalActor, RequestKey
from app.evidence.semantic import request_embeddings
from app.planning import service
from app.planning.schemas import (
    BlockerRequest,
    BlockerRetry,
    BriefRequest,
    BriefRetry,
    PlanningResponse,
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
    await run_in_threadpool(
        authorize,
        request,
        db,
        security,
        actor.actor_id,
        None if isinstance(data, BriefRetry) else data.project_id,
        source_id=data.source_version_id if isinstance(data, BriefRetry) else None,
    )
    reserved = await run_in_threadpool(service.reserve, db, data, actor, key)
    if isinstance(reserved, service.PreparedRun):
        mode = reserved.options.evidence_mode or security.settings.planning_evidence_mode
        embeddings = request_embeddings(request)
        prepared = (
            await run_in_threadpool(service.enrich_evidence, db, reserved, actor, mode, embeddings)
            if mode != "keyword" and embeddings is not None
            else reserved
        )
        if isinstance(prepared, APIError):
            outcome = await run_in_threadpool(service.finish, db, reserved, actor, prepared)
        else:
            generated = await service.call_provider(prepared, actor.correlation_id)
            if db.info.get("github_permit"):
                await run_in_threadpool(
                    authorize, request, db, security, actor.actor_id, prepared.key[0]
                )
            outcome = await run_in_threadpool(service.finish, db, prepared, actor, generated)
    else:
        outcome = reserved
    result = outcome.reply()
    response.status_code = 201 if result.status == "draft" else 200
    response.headers["Cache-Control"] = "no-store"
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
