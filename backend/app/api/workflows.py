"""Adapt authenticated HTTP requests to the fixed graph capabilities."""

from uuid import UUID

from fastapi import Request, Response

from app.agents.events import HEADER, Execution
from app.agents.workflow import Plan, Read, Tools, execute, route_for
from app.api.auth_routes import DBSession, current_user
from app.api.browser_security import Browser
from app.api.errors import APIError
from app.api.github_access import authorize
from app.intelligence.schemas import Answer, Report
from app.planning.schemas import BlockerRetry, BriefRetry, PlanningResult
from app.workspaces import WorkspaceChange


async def run_workflow(
    command: Plan | Read,
    actor: WorkspaceChange,
    db: DBSession,
    request: Request,
    response: Response,
    security: Browser,
) -> PlanningResult | Report | Answer:
    def permit(project: UUID | None, source: UUID | None) -> None:
        authorize(request, db, security, actor.actor_id, project, source_id=source)

    def recheck() -> None:
        if current_user(request, security, db).id != actor.actor_id:
            raise APIError(401, "AUTHENTICATION_REQUIRED")

    route = route_for(command)
    trace = Execution(
        correlation_id=actor.correlation_id,
        route=route,
        provider="deterministic" if route == "report" else "offline_mock",
    )
    retry = isinstance(command, Plan) and isinstance(command.data, (BriefRetry, BlockerRetry))
    failed = True
    try:
        result = await execute(Tools(db, actor, command, permit, recheck), trace)
        failed = False
    except APIError as error:
        # Do not expose even counts from an interrupted or revoked request.
        if error.code in {
            "INVALID_AI_OUTPUT",
            "AI_PROVIDER_UNAVAILABLE",
            "QUESTION_TIMEOUT",
            "INVALID_QUESTION_INTERPRETATION",
            "QUESTION_UNAVAILABLE",
        }:
            for event in trace.events:
                event.count = None
            error.headers = {
                HEADER: trace.model_dump_json(exclude_none=True),
                "Cache-Control": "no-store",
            }
        raise
    finally:
        request.app.state.metrics.graph(trace, retry, failed)
    response.headers["Cache-Control"] = "no-store"
    response.headers[HEADER] = trace.model_dump_json(exclude_none=True)
    return result
