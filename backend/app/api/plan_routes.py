"""Project plan HTTP routes under the authenticated business router."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Header, Query, Request, Response

from app.analytics import record_read
from app.api.auth_routes import Actor, DBSession
from app.plans import dependency_service, impact_service, service, task_service
from app.plans.audit import AuditQuery, AuditView, list_audit
from app.plans.dependency_schemas import (
    DependencyCreate,
    DependencyQuery,
    DependencyView,
    ProjectGraph,
)
from app.plans.impact_schemas import TaskImpact
from app.plans.schemas import (
    PlanPage,
    PlanResult,
    ProjectCreate,
    ProjectPatch,
    ProjectQuery,
    ProjectView,
    VersionMeta,
)
from app.plans.task_schemas import (
    EligibleAssignee,
    TaskCounts,
    TaskCreate,
    TaskPatch,
    TaskQuery,
    TaskView,
    WorkspaceCounts,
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


@router.post("/projects/{project_id}/tasks", status_code=201)
def create_task(
    request: Request,
    response: Response,
    project_id: UUID,
    data: TaskCreate,
    actor: Actor,
    db: DBSession,
    expected: ExpectedVersion = None,
) -> PlanResult[TaskView]:
    result = task_service.create_task(db, project_id, _actor(request, actor), expected or (), data)
    response.headers["X-Project-Version"] = str(result.meta.project_version)
    return result


@router.get("/projects/{project_id}/tasks")
def list_tasks(
    response: Response,
    project_id: UUID,
    filters: Annotated[TaskQuery, Query()],
    actor: Actor,
    db: DBSession,
) -> PlanPage[TaskView]:
    results = task_service.list_tasks(db, project_id, actor.id, filters)
    response.headers["X-Project-Version"] = str(results.meta.project_version)
    return results


@router.get("/projects/{project_id}/tasks/{task_id}")
def get_task(
    response: Response,
    project_id: UUID,
    task_id: UUID,
    actor: Actor,
    db: DBSession,
    include_archived: bool = False,
) -> PlanResult[TaskView]:
    result = task_service.get_task(
        db, project_id, task_id, actor.id, include_archived=include_archived
    )
    response.headers["X-Project-Version"] = str(result.meta.project_version)
    return result


@router.get("/projects/{project_id}/eligible-assignees")
def list_eligible_assignees(
    project_id: UUID,
    actor: Actor,
    db: DBSession,
    after: UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[EligibleAssignee]:
    return task_service.list_eligible_assignees(db, project_id, actor.id, after, limit)


@router.patch("/projects/{project_id}/tasks/{task_id}")
def edit_task(
    request: Request,
    response: Response,
    project_id: UUID,
    task_id: UUID,
    data: TaskPatch,
    actor: Actor,
    db: DBSession,
    expected: ExpectedVersion = None,
) -> PlanResult[TaskView]:
    result = task_service.edit_task(
        db, project_id, task_id, _actor(request, actor), expected or (), data
    )
    response.headers["X-Project-Version"] = str(result.meta.project_version)
    return result


@router.delete("/projects/{project_id}/tasks/{task_id}", status_code=204)
def archive_task(
    request: Request,
    response: Response,
    project_id: UUID,
    task_id: UUID,
    actor: Actor,
    db: DBSession,
    expected: ExpectedVersion = None,
) -> None:
    version = task_service.archive_task(
        db, project_id, task_id, _actor(request, actor), expected or ()
    )
    response.headers["X-Project-Version"] = str(version)


@router.post("/projects/{project_id}/dependencies", status_code=201)
def create_dependency(
    request: Request,
    response: Response,
    project_id: UUID,
    data: DependencyCreate,
    actor: Actor,
    db: DBSession,
    expected: ExpectedVersion = None,
) -> PlanResult[DependencyView]:
    result = dependency_service.create_dependency(
        db, project_id, _actor(request, actor), expected or (), data
    )
    response.headers["X-Project-Version"] = str(result.meta.project_version)
    return result


@router.get("/projects/{project_id}/dependencies")
def list_dependencies(
    response: Response,
    project_id: UUID,
    filters: Annotated[DependencyQuery, Query()],
    actor: Actor,
    db: DBSession,
) -> PlanPage[DependencyView]:
    result = dependency_service.list_dependencies(db, project_id, actor.id, filters)
    response.headers["X-Project-Version"] = str(result.meta.project_version)
    return result


@router.delete("/projects/{project_id}/dependencies/{dependency_id}", status_code=204)
def remove_dependency(
    request: Request,
    response: Response,
    project_id: UUID,
    dependency_id: UUID,
    actor: Actor,
    db: DBSession,
    expected: ExpectedVersion = None,
) -> None:
    version = dependency_service.remove_dependency(
        db, project_id, dependency_id, _actor(request, actor), expected or ()
    )
    response.headers["X-Project-Version"] = str(version)


@router.get("/projects/{project_id}/graph")
def get_graph(
    response: Response,
    project_id: UUID,
    actor: Actor,
    db: DBSession,
    include_archived: bool = False,
) -> PlanResult[ProjectGraph]:
    result = dependency_service.get_graph(
        db, project_id, actor.id, include_archived=include_archived
    )
    response.headers["X-Project-Version"] = str(result.meta.project_version)
    return result


@router.get("/projects/{project_id}/tasks/{task_id}/impact")
def get_task_impact(
    response: Response,
    project_id: UUID,
    task_id: UUID,
    actor: Actor,
    db: DBSession,
) -> PlanResult[TaskImpact]:
    result = impact_service.analyze_task_impact(db, project_id, task_id, actor.id)
    record_read(db, actor.id, project_id, "impact")
    response.headers["X-Project-Version"] = str(result.meta.project_version)
    return result


@router.get("/projects/{project_id}/dashboard")
def project_summary(
    response: Response,
    project_id: UUID,
    actor: Actor,
    db: DBSession,
) -> PlanResult[TaskCounts]:
    result = task_service.project_summary(db, project_id, actor.id)
    response.headers["X-Project-Version"] = str(result.meta.project_version)
    return result


@router.get("/workspaces/{workspace_id}/summary")
def workspace_summary(workspace_id: UUID, actor: Actor, db: DBSession) -> WorkspaceCounts:
    return task_service.workspace_summary(db, workspace_id, actor.id)


@router.get("/projects/{project_id}/audit")
def project_audit(
    project_id: UUID,
    filters: Annotated[AuditQuery, Query()],
    actor: Actor,
    db: DBSession,
) -> PlanPage[AuditView]:
    return list_audit(db, project_id, actor.id, filters)
