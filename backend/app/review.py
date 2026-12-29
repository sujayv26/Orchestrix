"""Same-origin HTML views over the existing Orchestrix read services."""

from collections.abc import Callable, Coroutine
from pathlib import Path
from typing import Annotated, TypedDict
from urllib.parse import urlencode
from uuid import UUID, uuid4

from fastapi import APIRouter, FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException
from starlette.responses import RedirectResponse, Response

from app.api.auth_routes import Actor, DBSession
from app.api.browser_security import Browser
from app.api.errors import APIError
from app.api.github_access import authorize
from app.auth import SafeUser
from app.evidence import service as evidence
from app.evidence.semantic import request_embeddings
from app.plans import dependency_service, impact_service, task_service
from app.plans import service as plans
from app.plans.audit import AuditQuery, list_audit
from app.plans.schemas import ListQuery, ProjectQuery, ProjectView
from app.plans.task_schemas import TaskQuery
from app.proposals import service as proposals
from app.proposals.schemas import ProposalQuery, ProposalState
from app.workspaces import Role, list_accessible_workspaces, require_workspace

_ROOT = Path(__file__).resolve().parent / "review_ui"
_TEMPLATES = Jinja2Templates(directory=str(_ROOT / "templates"))
_HEADERS = {
    "Cache-Control": "no-store",
    "Content-Security-Policy": (
        "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
        "form-action 'self'; base-uri 'none'; frame-ancestors 'none'"
    ),
    "Referrer-Policy": "same-origin",
    "X-Content-Type-Options": "nosniff",
}
_PAGE_ERRORS = {
    403: "Your current workspace role cannot access this page.",
    404: "This item is unavailable. It may have been removed or your access may have changed.",
    409: "The plan changed. Reload the page to check its current state.",
    422: "Check the selected filters or page link and try again.",
    503: "The service is temporarily unavailable. Try again in a moment.",
}


def _page(request: Request, template: str, *, status: int = 200, **context: object) -> Response:
    return _TEMPLATES.TemplateResponse(
        request, template, context, status_code=status, headers=_HEADERS
    )


class ReviewPageRoute(APIRoute):
    """Render safe HTML for page errors while leaving REST error contracts intact."""

    def get_route_handler(self) -> Callable[[Request], Coroutine[object, object, Response]]:
        handler = super().get_route_handler()

        async def handle(request: Request) -> Response:
            try:
                return await handler(request)
            except HTTPException as exc:
                if exc.status_code == 401:
                    cookie = request.app.state.browser_security.session_cookie
                    location = "/app/login?expired=1" if cookie in request.cookies else "/app/login"
                    return RedirectResponse(location, status_code=303, headers=_HEADERS)
                message = _PAGE_ERRORS.get(exc.status_code, "The page could not be loaded.")
                return _page(request, "error.html", status=exc.status_code, message=message)
            except RequestValidationError:
                return _page(request, "error.html", status=422, message=_PAGE_ERRORS[422])

        return handle


router = APIRouter(prefix="/app", route_class=ReviewPageRoute, include_in_schema=False)


class ProjectContext(TypedDict):
    project: ProjectView
    workspace_name: str
    role: Role
    actor: SafeUser


def mount_review(app: FastAPI) -> None:
    app.mount("/app/assets", StaticFiles(directory=_ROOT / "assets"), name="review-assets")
    app.include_router(router)


def _next(request: Request, cursor: str | UUID | None, key: str = "cursor") -> str | None:
    if cursor is None:
        return None
    params = [(name, value) for name, value in request.query_params.multi_items() if name != key]
    return f"?{urlencode([*params, (key, str(cursor))])}"


def _workspace(db: Session, workspace_id: UUID, actor: SafeUser) -> tuple[str, Role]:
    with db.begin():
        access = require_workspace(db, workspace_id, actor.id)
        return access.workspace.name, Role(access.membership.role)


def _project_context(
    db: Session, project_id: UUID, actor: SafeUser, *, include_archived: bool = False
) -> ProjectContext:
    project = plans.get_project(db, project_id, actor.id, include_archived=include_archived)
    workspace_name, role = _workspace(db, project.workspace_id, actor)
    return {"project": project, "workspace_name": workspace_name, "role": role, "actor": actor}


@router.get("")
def start() -> RedirectResponse:
    return RedirectResponse("/app/workspaces", status_code=303, headers=_HEADERS)


@router.get("/login")
def login_page(request: Request, expired: bool = False) -> Response:
    return _page(request, "login.html", expired=expired)


@router.get("/workspaces")
def workspaces_page(
    request: Request, actor: Actor, db: DBSession, after: UUID | None = None
) -> Response:
    workspaces = list_accessible_workspaces(db, actor.id, after, 51)
    cursor = workspaces[49].workspace.id if len(workspaces) == 51 else None
    return _page(
        request,
        "workspaces.html",
        actor=actor,
        workspaces=workspaces[:50],
        next_url=_next(request, cursor, "after"),
    )


@router.get("/workspaces/{workspace_id}")
def workspace_page(
    request: Request,
    workspace_id: UUID,
    actor: Actor,
    db: DBSession,
    filters: Annotated[ProjectQuery, Query()],
) -> Response:
    name, role = _workspace(db, workspace_id, actor)
    page = plans.list_projects(db, workspace_id, actor.id, filters)
    return _page(
        request,
        "workspace.html",
        actor=actor,
        name=name,
        role=role,
        projects=page.data,
        next_url=_next(request, page.meta.next_cursor),
    )


@router.get("/projects/{project_id}")
def overview_page(
    request: Request,
    project_id: UUID,
    actor: Actor,
    db: DBSession,
    filters: Annotated[TaskQuery, Query()],
) -> Response:
    context = _project_context(db, project_id, actor, include_archived=filters.include_archived)
    page = task_service.list_tasks(db, project_id, actor.id, filters)
    counts = (
        task_service.project_summary(db, project_id, actor.id).data
        if context["project"].archived_at is None
        else None
    )
    fixture = next(
        (task for task in page.data if task.title == "Authentication" and task.archived_at is None),
        None,
    )
    return _page(
        request,
        "overview.html",
        **context,
        tab="overview",
        tasks=page.data,
        counts=counts,
        task_version=page.meta.project_version,
        include_archived=filters.include_archived,
        next_url=_next(request, page.meta.next_cursor),
        fixture=fixture,
        fixture_key=uuid4(),
    )


@router.get("/projects/{project_id}/documents")
def documents_page(
    request: Request,
    project_id: UUID,
    actor: Actor,
    db: DBSession,
    query: Annotated[ListQuery, Query()],
) -> Response:
    context = _project_context(db, project_id, actor, include_archived=True)
    page = evidence.list_notes(db, project_id, actor.id, query)
    return _page(
        request,
        "documents.html",
        **context,
        tab="documents",
        notes=page.data,
        semantic_enabled=request_embeddings(request) is not None,
        next_url=_next(request, page.meta.next_cursor),
    )


@router.get("/projects/{project_id}/documents/{document_id}")
def document_page(
    request: Request,
    project_id: UUID,
    document_id: UUID,
    actor: Actor,
    db: DBSession,
    version: UUID | None = None,
    cursor: Annotated[str | None, Query(min_length=1, max_length=2048)] = None,
    start: Annotated[int | None, Query(ge=0)] = None,
    end: Annotated[int | None, Query(gt=0)] = None,
) -> Response:
    context = _project_context(db, project_id, actor, include_archived=True)
    document = evidence.get_note(db, project_id, document_id, actor.id)
    page = evidence.list_versions(db, project_id, document_id, actor.id, ListQuery(cursor=cursor))
    selected = evidence.get_version(
        db, project_id, document_id, version or document.current.id, actor.id
    )
    highlight = None
    if start is not None or end is not None:
        if (
            version is None
            or start is None
            or end is None
            or not start < end <= len(selected.content)
        ):
            raise APIError(422, "INVALID_SOURCE_REFERENCE")
        highlight = (selected.content[:start], selected.content[start:end], selected.content[end:])
    return _page(
        request,
        "document.html",
        **context,
        tab="documents",
        note=document,
        selected=selected,
        versions=page.data,
        semantic_enabled=request_embeddings(request) is not None,
        next_url=_next(request, page.meta.next_cursor),
        highlight=highlight,
    )


@router.get("/projects/{project_id}/dependencies")
def dependencies_page(
    request: Request, project_id: UUID, actor: Actor, db: DBSession, task: UUID | None = None
) -> Response:
    context = _project_context(db, project_id, actor)
    graph = dependency_service.get_graph(db, project_id, actor.id, include_archived=False)
    impact = impact_service.analyze_task_impact(db, project_id, task, actor.id) if task else None
    return _page(
        request,
        "dependencies.html",
        **context,
        tab="dependencies",
        graph=graph.data,
        graph_version=graph.meta.project_version,
        nodes={node.id: node for node in graph.data.nodes},
        impact=impact.data if impact else None,
    )


@router.get("/projects/{project_id}/proposals")
def proposals_page(
    request: Request,
    project_id: UUID,
    actor: Actor,
    db: DBSession,
    filters: Annotated[ProposalQuery, Query()],
) -> Response:
    page = proposals.list_project(db, project_id, actor.id, filters)
    context = _project_context(db, project_id, actor, include_archived=True)
    return _page(
        request,
        "proposals.html",
        **context,
        tab="proposals",
        proposals=page.data,
        proposal_states=list(ProposalState),
        state=filters.state,
        next_url=_next(request, page.meta.next_cursor),
    )


@router.get("/proposals/{proposal_id}")
def proposal_page(
    request: Request, proposal_id: UUID, actor: Actor, db: DBSession, security: Browser
) -> Response:
    authorize(request, db, security, actor.id, proposal_id=proposal_id)
    view, diff, decision = proposals.read_review(db, proposal_id, actor.id)
    context = _project_context(db, view.project_id, actor, include_archived=True)
    can_edit = context["role"] == Role.MANAGER or view.created_by == actor.id
    return _page(
        request,
        "proposal.html",
        **context,
        tab="proposals",
        proposal=view,
        diff=diff,
        decision=decision,
        can_edit=can_edit,
        request_key=uuid4(),
        revision_payload={
            "proposal_type": view.proposal_type,
            "title": view.title,
            "summary": view.summary,
            "schema_version": view.schema_version,
            "operations": view.model_dump(mode="json")["operations"],
            "sources": [
                source.model_dump(
                    mode="json",
                    include={"document_version_id", "is_required", "excerpt_start", "excerpt_end"},
                )
                for source in view.sources
            ],
        },
    )


@router.get("/projects/{project_id}/audit")
def audit_page(
    request: Request,
    project_id: UUID,
    actor: Actor,
    db: DBSession,
    filters: Annotated[AuditQuery, Query()],
) -> Response:
    page = list_audit(db, project_id, actor.id, filters)
    context = _project_context(db, project_id, actor, include_archived=True)
    return _page(
        request,
        "audit.html",
        **context,
        tab="audit",
        events=page.data,
        filters=filters,
        next_url=_next(request, page.meta.next_cursor),
    )
