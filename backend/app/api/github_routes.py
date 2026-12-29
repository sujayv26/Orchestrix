"""Versioned project routes for manual, read-only GitHub access."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request

from app.api.auth_routes import Actor, DBSession, current_user
from app.api.browser_security import Browser
from app.api.errors import APIError
from app.github.schemas import (
    Detail,
    ImportRequest,
    IssueQuery,
    Result,
    Revision,
    Selection,
    Status,
    Summary,
    SyncRequest,
    SyncResult,
)
from app.github.service import Workspace
from app.plans.schemas import PlanPage
from app.workspaces import WorkspaceChange

router = APIRouter(prefix="/projects/{project_id}/integrations/github", tags=["github"])


def workspace(
    project_id: UUID, request: Request, actor: Actor, db: DBSession, security: Browser
) -> Workspace:
    def reauthenticate() -> None:
        if current_user(request, security, db).id != actor.id:
            raise APIError(401, "AUTHENTICATION_REQUIRED")

    return Workspace(
        db,
        project_id,
        WorkspaceChange(actor.id, UUID(request.state.correlation_id)),
        request.app.state.github,
        reauthenticate,
    )


Scoped = Annotated[Workspace, Depends(workspace)]


@router.get("")
def status(scope: Scoped) -> dict[str, Status]:
    return {"data": scope.status()}


@router.post("/verify")
def verify(data: Selection, scope: Scoped) -> dict[str, Status]:
    return {"data": scope.verify(data, connect=False)}


@router.put("/connection")
def connect(data: Selection, scope: Scoped) -> dict[str, Status]:
    return {"data": scope.verify(data, connect=True)}


@router.delete("/connection/{connection_id}")
def disconnect(connection_id: UUID, scope: Scoped) -> dict[str, Status]:
    return {"data": scope.disconnect(connection_id)}


@router.post("/imports")
def manual_import(data: ImportRequest, scope: Scoped) -> dict[str, Result]:
    return {"data": scope.ingest(data)}


@router.post("/sync")
def synchronize(data: SyncRequest, scope: Scoped) -> dict[str, SyncResult]:
    return {"data": scope.synchronize(data)}


@router.get("/sync")
def sync_history(
    scope: Scoped, before: Annotated[int, Query(gt=0, le=2**63 - 1)] | None = None
) -> dict[str, list[SyncResult]]:
    return {"data": scope.runs(before)}


@router.get("/issues/{issue_id}/versions")
def revisions(
    issue_id: UUID, scope: Scoped, before: Annotated[int, Query(gt=0, le=2**31 - 1)] | None = None
) -> dict[str, list[Revision]]:
    return {"data": scope.revisions(issue_id, before)}


@router.get("/issues")
def issues(scope: Scoped, query: Annotated[IssueQuery, Query()]) -> PlanPage[Summary]:
    return scope.issues(query)


@router.get("/issues/{issue_id}")
def detail(scope: Scoped, issue_id: UUID) -> dict[str, Detail]:
    return {"data": scope.detail(issue_id)}
