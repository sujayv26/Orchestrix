"""Project plan HTTP routes under the authenticated business router."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Header, Query, Request, Response

from app.api.auth_routes import Actor, DBSession
from app.plans import service
from app.plans.schemas import (
    PlanPage,
    PlanResult,
    ProjectCreate,
    ProjectPatch,
    ProjectQuery,
    ProjectView,
    VersionMeta,
)
from app.workspaces import WorkspaceChange

router = APIRouter(tags=["projects and tasks"])
ExpectedVersion = Annotated[list[str] | None, Header(alias="X-Expected-Project-Version")]


def _actor(request: Request, actor: Actor) -> WorkspaceChange:
    return WorkspaceChange(actor.id, UUID(request.state.correlation_id))


def _project_result(response: Response, project: ProjectView) -> PlanResult[ProjectView]:
    response.headers["X-Project-Version"] = str(project.version)
    return PlanResult[ProjectView](data=project, meta=VersionMeta(project_version=project.version))


@router.post("/workspaces/{workspace_id}/projects", status_code=201)
def create_project(
    request: Request,
    response: Response,
    workspace_id: UUID,
    data: ProjectCreate,
    actor: Actor,
    db: DBSession,
) -> PlanResult[ProjectView]:
    return _project_result(
        response, service.create_project(db, workspace_id, _actor(request, actor), data)
    )


@router.get("/workspaces/{workspace_id}/projects")
def list_projects(
    workspace_id: UUID,
    filters: Annotated[ProjectQuery, Query()],
    actor: Actor,
    db: DBSession,
) -> PlanPage[ProjectView]:
    return service.list_projects(db, workspace_id, actor.id, filters)


@router.get("/projects/{project_id}")
def get_project(
    response: Response,
    project_id: UUID,
    actor: Actor,
    db: DBSession,
    include_archived: bool = False,
) -> PlanResult[ProjectView]:
    project = service.get_project(db, project_id, actor.id, include_archived=include_archived)
    return _project_result(response, project)


@router.patch("/projects/{project_id}")
def edit_project(
    request: Request,
    response: Response,
    project_id: UUID,
    data: ProjectPatch,
    actor: Actor,
    db: DBSession,
    expected: ExpectedVersion = None,
) -> PlanResult[ProjectView]:
    project = service.edit_project(db, project_id, _actor(request, actor), expected or (), data)
    return _project_result(response, project)


@router.delete("/projects/{project_id}", status_code=204)
def archive_project(
    request: Request,
    response: Response,
    project_id: UUID,
    actor: Actor,
    db: DBSession,
    expected: ExpectedVersion = None,
) -> None:
    version = service.archive_project(db, project_id, _actor(request, actor), expected or ())
    response.headers["X-Project-Version"] = str(version)
