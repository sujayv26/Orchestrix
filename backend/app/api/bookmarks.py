"""Translate obsolete browser bookmarks to the React workspace. Never serve project data."""

from urllib.parse import urlencode
from uuid import UUID

from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse
from starlette.exceptions import HTTPException

from app.api.auth_routes import DBSession, current_user
from app.api.browser_security import Browser
from app.api.github_access import authorize
from app.plans import service as plans
from app.plans.audit import PROJECT_ACTIONS
from app.proposals import service as proposals
from app.proposals.schemas import ProposalState

router = APIRouter(prefix="/app", include_in_schema=False)
_READ = ["GET", "HEAD"]
_SECTIONS = {
    "": "",
    "documents": "/evidence",
    "dependencies": "/dependencies",
    "proposals": "/proposals",
    "audit": "/audit",
}


def _redirect(request: Request, path: str, **params: object) -> RedirectResponse:
    # Vite and a same-origin proxy preserve the browser host. Direct local API
    # bookmarks used the two documented backend ports before React took over.
    settings = request.app.state.browser_security.settings
    if settings.environment != "production" and request.url.hostname in {"127.0.0.1", "localhost"}:
        if request.url.port in {8000, 18034}:
            path = "http://127.0.0.1:5173" + path
    if params:
        path += "?" + urlencode(params)
    return RedirectResponse(
        path,
        status_code=303,
        headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"},
    )


@router.api_route("", methods=_READ)
@router.api_route("/", methods=_READ)
@router.api_route("/login", methods=_READ)
@router.api_route("/workspaces", methods=_READ)
def home(request: Request) -> RedirectResponse:
    return _redirect(request, "/")


@router.api_route("/workspaces/{workspace_id:uuid}", methods=_READ)
def workspace(request: Request, workspace_id: UUID) -> RedirectResponse:
    return _redirect(request, f"/workspaces/{workspace_id}")


def _filters(request: Request, section: str) -> dict[str, str]:
    """Only retain supported, validated selections. Discard cursors and return URLs."""
    query = request.query_params
    filters: dict[str, str] = {}
    if section == "proposals" and query.get("state") in set(ProposalState):
        filters["state"] = query["state"]
    if section == "audit" and query.get("action") in PROJECT_ACTIONS:
        filters["action"] = query["action"]
    keys = {"dependencies": ("task",), "audit": ("actor_id", "proposal_id")}
    for key in keys.get(section, ()):
        if key in query:
            try:
                filters[key.removesuffix("_id")] = str(UUID(query[key]))
            except ValueError:
                continue
    return filters


@router.api_route("/projects/{project_id:uuid}", methods=_READ)
@router.api_route("/projects/{project_id:uuid}/{section}", methods=_READ)
@router.api_route("/projects/{project_id:uuid}/documents/{document_id:uuid}", methods=_READ)
@router.api_route("/proposals/{proposal_id:uuid}", methods=_READ)
def project_bookmark(request: Request, security: Browser, db: DBSession) -> RedirectResponse:
    # Old links omit the workspace. Resolve it only through authenticated services.
    ids = request.path_params
    section = ids.get("section", "")
    if section not in _SECTIONS:
        raise HTTPException(404)
    try:
        actor = current_user(request, security, db)
        if proposal_id := ids.get("proposal_id"):
            authorize(request, db, security, actor.id, proposal_id=proposal_id)
            project_id = proposals.get(db, proposal_id, actor.id).data.project_id
        else:
            project_id = ids["project_id"]
        project = plans.get_project(db, project_id, actor.id, include_archived=True)
    except HTTPException as error:
        if error.status_code not in {401, 403, 404}:
            raise
        return home(request)

    base = f"/workspaces/{project.workspace_id}/projects/{project.id}"
    if proposal_id:
        return _redirect(request, base + "/proposals", proposal=proposal_id)
    if document_id := ids.get("document_id"):
        return _document(request, base + "/evidence", document_id)
    return _redirect(request, base + _SECTIONS[section], **_filters(request, section))


def _document(request: Request, path: str, document_id: UUID) -> RedirectResponse:
    query = request.query_params
    try:
        version = UUID(query["version"])
    except (KeyError, ValueError):
        return _redirect(request, path, document=document_id)
    params = {"document": str(document_id), "version": str(version)}
    start, end = query.get("start", ""), query.get("end", "")
    if start.isdecimal() and end.isdecimal() and max(len(start), len(end)) <= 9:
        if int(start) < int(end):
            params.update(start=str(int(start)), end=str(int(end)))
    return _redirect(request, path, **params)
