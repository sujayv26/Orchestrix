"""Bounded manager access to project-scoped plan history."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.errors import APIError
from app.plans.repository import keyset_page
from app.plans.schemas import ListQuery, PageMeta, PlanPage
from app.plans.service import authorized_project
from app.proposals.schemas import OperationKind
from app.workspace_models import WorkspaceAuditEvent
from app.workspaces import MANAGER_ROLES

_PROJECT_ACTIONS = (
    "project.created",
    "project.updated",
    "project.archived",
    "task.created",
    "task.updated",
    "task.archived",
    "task.assignment_cleared",
    "dependency.created",
    "dependency.removed",
    "document.created",
    "document.version_created",
    "document.archived",
    "github.connected",
    "github.disconnected",
    "github.imported",
    "github.synchronized",
    "proposal.created",
    "proposal.edited",
    "proposal.validated",
    "proposal.invalid",
    "proposal.submitted",
    "proposal.stale",
    "proposal.refreshed",
    "proposal.revised",
    "proposal.applied",
    "proposal.rejected",
    "proposal.changes_requested",
)
_AUDIT_FIELDS = frozenset(
    {
        "name",
        "title",
        "description",
        "status",
        "priority",
        "assigned_to",
        "start_at",
        "due_at",
        "duration_minutes",
        "completed_at",
        "archived_at",
        "prerequisite_task_id",
        "dependent_task_id",
        "created_at",
        "state",
        "base_version",
        "predecessor_proposal_id",
        "validation_issue_count",
        "version",
        "version_id",
        "imported",
        "updated",
        "unchanged",
        "skipped",
    }
)


class AuditQuery(ListQuery):
    action: Annotated[str, Field(min_length=1, max_length=50)] | None = None
    actor_id: UUID | None = None
    proposal_id: UUID | None = None
    from_at: AwareDatetime | None = Field(default=None, alias="from")
    to_at: AwareDatetime | None = Field(default=None, alias="to")


class AppliedOperationView(BaseModel):
    operation_index: int
    operation: OperationKind
    entity_id: UUID
    before: dict[str, str | int | None] | None
    after: dict[str, str | int | None] | None


class AuditView(BaseModel):
    id: UUID
    workspace_id: UUID
    project_id: UUID
    actor_id: UUID
    action: str
    entity_id: UUID
    before: dict[str, str | int | None] | None
    after: dict[str, str | int | None] | None
    project_version_before: int | None
    project_version_after: int | None
    created_at: datetime
    correlation_id: UUID
    proposal_id: UUID | None
    decision_id: UUID | None
    review_reason: str | None
    operations: list[AppliedOperationView] | None


def _public_values(values: object) -> dict[str, str | int | None] | None:
    if not isinstance(values, dict):
        return None
    return {
        key: value
        for key, value in values.items()
        if key in _AUDIT_FIELDS and (value is None or isinstance(value, (str, int)))
    }


def _public_record(record: WorkspaceAuditEvent, project_id: UUID) -> AuditView:
    details = record.details
    before = details.get("project_version_before")
    after = details.get("project_version_after")
    legacy_version = details.get("project_version")
    operations = details.get("operations")
    review_reason = details.get("review_reason")
    if (
        record.action == "task.assignment_cleared"
        and after is None
        and isinstance(legacy_version, int)
    ):
        before, after = legacy_version - 1, legacy_version
    return AuditView(
        id=record.id,
        workspace_id=record.workspace_id,
        project_id=project_id,
        actor_id=record.actor_id,
        action=record.action,
        entity_id=record.entity_id,
        before=_public_values(details.get("before")),
        after=_public_values(details.get("after")),
        project_version_before=before if isinstance(before, int) else None,
        project_version_after=after if isinstance(after, int) else None,
        created_at=record.created_at,
        correlation_id=record.correlation_id,
        proposal_id=record.proposal_id,
        decision_id=record.decision_id,
        review_reason=review_reason if isinstance(review_reason, str) else None,
        operations=[
            AppliedOperationView.model_validate(
                {
                    "operation_index": operation["operation_index"],
                    "operation": operation["operation"],
                    "entity_id": operation["entity_id"],
                    "before": _public_values(operation.get("before")),
                    "after": _public_values(operation.get("after")),
                }
            )
            for operation in operations
            if isinstance(operation, dict)
        ]
        if isinstance(operations, list)
        else None,
    )


def list_audit(
    db: Session,
    project_id: UUID,
    actor_id: UUID,
    filters: AuditQuery,
) -> PlanPage[AuditView]:
    with db.begin():
        project = authorized_project(
            db, project_id, actor_id, roles=MANAGER_ROLES, include_archived=True
        )
        if (
            filters.from_at is not None
            and filters.to_at is not None
            and filters.from_at > filters.to_at
        ):
            raise APIError(422, "INVALID_AUDIT_DATES")
        statement = select(WorkspaceAuditEvent).where(
            WorkspaceAuditEvent.workspace_id == project.workspace_id,
            WorkspaceAuditEvent.project_id == project.id,
            WorkspaceAuditEvent.action.in_(_PROJECT_ACTIONS),
        )
        if filters.action is not None:
            statement = statement.where(WorkspaceAuditEvent.action == filters.action)
        if filters.actor_id is not None:
            statement = statement.where(WorkspaceAuditEvent.actor_id == filters.actor_id)
        if filters.proposal_id is not None:
            statement = statement.where(
                (WorkspaceAuditEvent.proposal_id == filters.proposal_id)
                | (
                    WorkspaceAuditEvent.proposal_id.is_(None)
                    & WorkspaceAuditEvent.action.startswith("proposal.")
                    & (WorkspaceAuditEvent.entity_id == filters.proposal_id)
                )
            )
        if filters.from_at is not None:
            statement = statement.where(WorkspaceAuditEvent.created_at >= filters.from_at)
        if filters.to_at is not None:
            statement = statement.where(WorkspaceAuditEvent.created_at <= filters.to_at)
        records, cursor = keyset_page(
            db,
            statement,
            WorkspaceAuditEvent.created_at,
            WorkspaceAuditEvent.id,
            filters,
            f"audit:{project.workspace_id}:{project.id}",
            descending=True,
        )
        return PlanPage[AuditView](
            data=[_public_record(record, project.id) for record in records],
            meta=PageMeta(next_cursor=cursor),
        )
