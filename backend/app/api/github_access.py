"""Verify optional GitHub access before opening a business transaction."""

from uuid import UUID

from fastapi import Request
from sqlalchemy import select

from app.api.auth_routes import Actor, DBSession, current_user
from app.api.browser_security import Browser
from app.api.errors import APIError
from app.api.github_routes import workspace
from app.github.evidence import Permit
from app.github.service import Integration
from app.proposal_models import DocumentVersion, Proposal


def authorize(
    request: Request,
    db: DBSession,
    security: Browser,
    actor_id: UUID,
    project_id: UUID | None = None,
    *,
    proposal_id: UUID | None = None,
    source_id: UUID | None = None,
) -> None:
    """An absent proof leaves notes usable but hides all GitHub text and citations."""
    db.info.pop("github_permit", None)
    integration: Integration = request.app.state.github
    if not integration.grants:
        return
    if project_id is None:
        with db.begin():
            if proposal_id:
                project_id = db.scalar(
                    select(Proposal.project_id).where(Proposal.id == proposal_id)
                )
            elif source_id:
                project_id = db.scalar(
                    select(DocumentVersion.project_id).where(DocumentVersion.id == source_id)
                )
    if not project_id:
        return
    grant = integration.grants.get(project_id)
    if grant is None or actor_id not in grant.user_ids:
        return
    actor = current_user(request, security, db)
    if actor.id != actor_id:
        raise APIError(401, "AUTHENTICATION_REQUIRED")
    scope = workspace(project_id, request, actor, db, security)
    try:
        generation = scope.verify_read()
    except APIError as error:
        if error.status_code == 401:
            raise
        return
    db.info["github_permit"] = Permit(integration, grant, actor_id, generation)


def proposal_permission(request: Request, actor: Actor, db: DBSession, security: Browser) -> None:
    if not request.app.state.github.grants:
        return
    params = request.path_params
    if "proposal_id" not in params and request.method == "GET":
        return
    try:
        project = UUID(str(params["project_id"])) if "project_id" in params else None
        proposal = UUID(str(params["proposal_id"])) if "proposal_id" in params else None
    except ValueError:
        return
    authorize(request, db, security, actor.id, project, proposal_id=proposal)
