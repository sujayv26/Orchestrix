"""Authorized JSON endpoints for project notes and evidence."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Request, Response
from fastapi.routing import APIRoute
from starlette.types import Message, Receive, Scope, Send

from app.analytics import record_read
from app.api.auth_routes import Actor, DBSession
from app.api.browser_security import Browser
from app.api.errors import APIError
from app.api.github_access import authorize
from app.evidence import service
from app.evidence.schemas import (
    EvidenceCapabilities,
    EvidenceMode,
    IndexResult,
    NoteCreate,
    NoteUpdate,
    NoteView,
    SearchQuery,
    SearchResponse,
    VersionSummary,
    VersionView,
)
from app.evidence.search import keywords, search_notes
from app.evidence.semantic import capabilities, index_version, ranked_search, request_embeddings
from app.plans.schemas import ListQuery, PlanPage
from app.workspaces import WorkspaceChange

_MAX_JSON_BYTES = 200_000  # Includes JSON escaping for every code point in a maximum-size note.


class EvidenceRoute(APIRoute):
    async def handle(self, scope: Scope, receive: Receive, send: Send) -> None:
        size = 0

        async def bounded_receive() -> Message:
            nonlocal size
            message = await receive()
            size += len(message.get("body", b""))
            if size > _MAX_JSON_BYTES:
                raise APIError(413, "DOCUMENT_PAYLOAD_TOO_LARGE")
            return message

        await super().handle(scope, bounded_receive, send)


router = APIRouter(prefix="/projects/{project_id}", tags=["evidence"], route_class=EvidenceRoute)


def _change(actor: Actor, request: Request) -> WorkspaceChange:
    return WorkspaceChange(actor.id, UUID(request.state.correlation_id))


@router.get("/evidence/capabilities")
def evidence_capabilities(
    project_id: UUID, request: Request, response: Response, actor: Actor, db: DBSession
) -> dict[str, EvidenceCapabilities]:
    response.headers["Cache-Control"] = "no-store"
    return {"data": capabilities(db, project_id, actor.id, request_embeddings(request))}


@router.post("/evidence/search")
def search(
    project_id: UUID,
    data: SearchQuery,
    security: Browser,
    request: Request,
    response: Response,
    actor: Actor,
    db: DBSession,
) -> SearchResponse:
    response.headers["Cache-Control"] = "no-store"
    mode: EvidenceMode
    if data.source_type != "manual_note" and (data.mode != "semantic" or data.source_type):
        authorize(request, db, security, actor.id, project_id)
        if data.source_type == "github_issue" and "github_permit" not in db.info:
            raise APIError(403, "GITHUB_NOT_GRANTED")
    if data.mode == "keyword" or data.source_type:
        matches = search_notes(db, project_id, actor.id, data)
        mode = "keyword"
    else:
        matches, mode = ranked_search(
            db,
            project_id,
            actor.id,
            data.q,
            keywords(data.q),
            data.limit,
            data.mode,
            request_embeddings(request),
        )
    response.headers["X-Evidence-Retrieval"] = mode
    record_read(db, actor.id, project_id, "search")
    return SearchResponse(data=matches)


@router.post("/documents/{document_id}/versions/{version_id}/embeddings")
def index_note_version(
    project_id: UUID,
    document_id: UUID,
    version_id: UUID,
    request: Request,
    response: Response,
    actor: Actor,
    db: DBSession,
) -> dict[str, IndexResult]:
    result = index_version(
        db, actor.id, project_id, document_id, version_id, request_embeddings(request)
    )
    response.headers["Cache-Control"] = "no-store"
    response.status_code = 201 if result.created else 200
    return {"data": result}


@router.post("/documents", status_code=201)
def create_note(
    project_id: UUID,
    data: NoteCreate,
    request: Request,
    response: Response,
    actor: Actor,
    db: DBSession,
) -> dict[str, NoteView]:
    note, created = service.create_note(db, project_id, _change(actor, request), data)
    response.status_code = 201 if created else 200
    response.headers["Cache-Control"] = "no-store"
    return {"data": note}


@router.get("/documents")
def list_notes(
    project_id: UUID,
    query: Annotated[ListQuery, Query()],
    response: Response,
    actor: Actor,
    db: DBSession,
) -> PlanPage[NoteView]:
    response.headers["Cache-Control"] = "no-store"
    return service.list_notes(db, project_id, actor.id, query)


@router.get("/documents/{document_id}")
def get_note(
    project_id: UUID, document_id: UUID, response: Response, actor: Actor, db: DBSession
) -> dict[str, NoteView]:
    response.headers["Cache-Control"] = "no-store"
    return {"data": service.get_note(db, project_id, document_id, actor.id)}


@router.post("/documents/{document_id}/versions", status_code=201)
def append_version(
    project_id: UUID,
    document_id: UUID,
    data: NoteUpdate,
    request: Request,
    response: Response,
    actor: Actor,
    db: DBSession,
) -> dict[str, VersionView]:
    version, created = service.append_version(
        db, project_id, document_id, _change(actor, request), data
    )
    response.status_code = 201 if created else 200
    response.headers["Cache-Control"] = "no-store"
    return {"data": version}


@router.get("/documents/{document_id}/versions")
def list_versions(
    project_id: UUID,
    document_id: UUID,
    query: Annotated[ListQuery, Query()],
    response: Response,
    actor: Actor,
    db: DBSession,
) -> PlanPage[VersionSummary]:
    response.headers["Cache-Control"] = "no-store"
    return service.list_versions(db, project_id, document_id, actor.id, query)


@router.get("/documents/{document_id}/versions/{version_id}")
def get_version(
    request: Request,
    security: Browser,
    project_id: UUID,
    document_id: UUID,
    version_id: UUID,
    response: Response,
    actor: Actor,
    db: DBSession,
) -> dict[str, VersionView]:
    response.headers["Cache-Control"] = "no-store"
    authorize(request, db, security, actor.id, project_id)
    return {"data": service.get_version(db, project_id, document_id, version_id, actor.id)}


@router.delete("/documents/{document_id}", status_code=204)
def archive_note(
    project_id: UUID, document_id: UUID, request: Request, actor: Actor, db: DBSession
) -> Response:
    service.archive_note(db, project_id, document_id, _change(actor, request))
    return Response(status_code=204, headers={"Cache-Control": "no-store"})
