"""Single-worker admission and PostgreSQL transaction limits for the beta."""

from asyncio import timeout
from typing import Any

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session
from starlette.middleware.base import RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from app.api.errors import APIError, error_response
from app.core.config import Settings
from app.models import Membership, Project, Task, Workspace
from app.proposal_models import DocumentVersion


async def admit(request: Request, call_next: RequestResponseEndpoint) -> Response:
    state = request.app.state
    settings: Settings = state.browser_security.settings
    if not settings.saas_enabled or not request.url.path.startswith("/api/"):
        return await call_next(request)
    source = request.client.host if request.client else "unknown"
    if not state.api_limit.allow(
        (("source", source, settings.api_per_minute), ("all", "", settings.api_per_minute * 10))
    ):
        return error_response(
            429, "RATE_LIMIT_EXCEEDED", "Please retry later.", headers={"Retry-After": "60"}
        )
    # Navigating to the dashboard fans out into concurrent reads. Queue a short
    # burst within Uvicorn's connection ceiling instead of dropping the fifth read.
    try:
        async with timeout(2):
            await state.admission.acquire()
    except TimeoutError:
        return error_response(
            503, "SERVER_BUSY", "Please retry shortly.", headers={"Retry-After": "2"}
        )
    try:
        # Reject unframed writes and ambiguous framing before FastAPI buffers JSON.
        sizes = request.headers.getlist("content-length")
        if (
            "transfer-encoding" in request.headers
            or len(sizes) > 1
            or (request.method in {"PUT", "PATCH", "POST"} and not sizes)
            or (
                sizes
                and (
                    len(sizes[0]) > 10
                    or not sizes[0].isascii()
                    or not sizes[0].isdigit()
                    or int(sizes[0]) > settings.request_bytes
                )
            )
        ):
            return error_response(413, "BODY_LIMIT", "Use a smaller request with a content length.")
        return await call_next(request)
    finally:
        state.admission.release()


def enforce_storage(db: Session, context: Any) -> None:
    """Include batched sample and proposal writes and abort their entire transaction."""
    settings: Settings = db.info["settings"]
    checks = set()
    for row in db.new:
        if isinstance(row, Workspace):
            checks.add(("workspaces", row.created_by))
        elif isinstance(row, Project):
            checks.add(("projects", row.workspace_id))
        elif isinstance(row, Task):
            checks.add(("tasks", row.project_id))
        elif isinstance(row, DocumentVersion):
            checks.add(("evidence", row.project_id))
    for row in db.new.union(db.dirty):
        if isinstance(row, Membership) and not row.revoked_at:
            checks.add(("members", row.workspace_id))
    for kind, scope in sorted(checks):
        db.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
            {"key": f"{kind}:{scope}"},
        )
        count = select(func.count())
        if kind == "workspaces":
            query = count.where(Workspace.created_by == scope, Workspace.archived_at.is_(None))
            limit = settings.workspaces_per_owner
        elif kind == "members":
            query = count.where(Membership.workspace_id == scope, Membership.revoked_at.is_(None))
            limit = settings.members_per_workspace
        elif kind == "projects":
            query = count.where(Project.workspace_id == scope)
            limit = settings.projects_per_workspace
        elif kind == "tasks":
            query = count.where(Task.project_id == scope)
            limit = settings.tasks_per_project
        else:
            query = select(func.sum(func.octet_length(DocumentVersion.content))).where(
                DocumentVersion.project_id == scope
            )
            limit = settings.evidence_bytes_per_project
        if (db.scalar(query) or 0) > limit:
            raise APIError(409, kind.upper() + "_LIMIT")
