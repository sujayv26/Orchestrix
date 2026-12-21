"""Authorize and serialize human decisions on immutable proposal revisions."""

from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.api.errors import APIError
from app.models import Project
from app.plans import dependency_service as dependencies
from app.plans import task_service as tasks
from app.plans.dependency_schemas import DependencyCreate
from app.plans.schemas import PlanResult, VersionMeta
from app.plans.service import (
    authorized_project,
    check_project_version,
    expected_project_version,
    increment_project_version,
)
from app.proposal_models import ApprovalDecision, Proposal
from app.proposals import evidence, repository, service, validation
from app.proposals.schemas import (
    AddDependency,
    ApprovalOutcome,
    ArchiveTask,
    CreateTask,
    DecisionType,
    DecisionView,
    Operation,
    ProposalState,
    ProposalType,
    RemoveDependency,
    ReviewedProposalView,
    TaskReference,
    UpdateTask,
    operation_list,
)
from app.workspace_models import WorkspaceAuditEvent
from app.workspaces import MANAGER_ROLES, WorkspaceChange

_DECISION_STATES = {
    DecisionType.APPROVED: ProposalState.APPLIED,
    DecisionType.REJECTED: ProposalState.REJECTED,
    DecisionType.CHANGES_REQUESTED: ProposalState.CHANGES_REQUESTED,
}


def _lock_review(
    db: Session, proposal_id: UUID, reviewer: UUID
) -> tuple[Project, Proposal, ApprovalDecision | None]:
    project_id = repository.project_of(db, proposal_id)
    if project_id is None:
        raise APIError(404, "RESOURCE_NOT_FOUND")
    authorized_project(db, project_id, reviewer, roles=MANAGER_ROLES, include_archived=True)
    project = authorized_project(
        db, project_id, reviewer, roles=MANAGER_ROLES, lock=True, include_archived=True
    )
    proposal = repository.proposal_by_id(db, project.id, proposal_id, lock=True)
    if proposal is None:
        raise APIError(404, "RESOURCE_NOT_FOUND")
    return project, proposal, repository.review_decision(db, proposal)


def _pending_review(project: Project, proposal: Proposal) -> APIError | None:
    if proposal.state == ProposalState.STALE or (
        proposal.state == ProposalState.IN_REVIEW and proposal.base_version != project.version
    ):
        return APIError(
            409,
            "STALE_PROPOSAL",
            details={
                "proposal_base_version": proposal.base_version,
                "current_project_version": project.version,
            },
        )
    if proposal.state != ProposalState.IN_REVIEW:
        raise APIError(409, "INVALID_PROPOSAL_STATE")
    if project.archived_at is not None:
        raise APIError(409, "PROJECT_ARCHIVED")
    return None


def _approval_result(
    proposal: Proposal, decision: ApprovalDecision, event: WorkspaceAuditEvent
) -> PlanResult[ApprovalOutcome]:
    applied = proposal.applied_version
    if applied is None or proposal.state != ProposalState.APPLIED:
        raise RuntimeError("Approval has no committed application state")
    outcome = ApprovalOutcome.model_validate(
        {
            "proposal_id": proposal.id,
            "previous_version": decision.reviewed_project_version,
            "project_version": applied,
            "audit_event_id": event.id,
            "review_decision": DecisionView.model_validate(decision),
            "resolved_task_ids": event.details["resolved_task_ids"],
        }
    )
    return PlanResult(data=outcome, meta=VersionMeta(project_version=applied))


def _resolved(reference: TaskReference, task_ids: dict[str, UUID]) -> UUID:
    return reference if isinstance(reference, UUID) else task_ids[reference]


def _apply_operations(
    db: Session, project: Project, actor: UUID, operations: list[Operation]
) -> tuple[dict[str, UUID], list[dict[str, object]]]:
    task_ids: dict[str, UUID] = {}
    changes: list[dict[str, object]] = []

    def record(
        index: int, entity: UUID, before: dict[str, object] | None, after: dict[str, object] | None
    ) -> None:
        if before != after:
            changes.append(
                {
                    "operation_index": index,
                    "operation": operations[index].operation,
                    "entity_id": str(entity),
                    "before": before,
                    "after": after,
                }
            )

    for index, operation in enumerate(operations):
        if isinstance(operation, CreateTask):
            task = tasks.stage_create_task(db, project, actor, operation.task)
            task_ids[operation.temporary_id] = task.id
            record(index, task.id, None, tasks.task_values(task))
        elif isinstance(operation, UpdateTask):
            task, before, after = tasks.stage_update_task(
                db, project, operation.task_id, operation.changes
            )
            record(index, task.id, before, after)
        elif isinstance(operation, ArchiveTask):
            task, before, after = tasks.stage_archive_task(db, project, operation.task_id)
            record(index, task.id, before, after)
    for index, operation in enumerate(operations):
        if isinstance(operation, RemoveDependency):
            edge = dependencies.stage_remove_dependency(db, project, operation.dependency_id)
            record(index, edge.id, dependencies.dependency_values(edge), None)
    for index, operation in enumerate(operations):
        if isinstance(operation, AddDependency):
            edge = dependencies.stage_add_dependency(
                db,
                project,
                DependencyCreate(
                    prerequisite_task_id=_resolved(operation.prerequisite_task_id, task_ids),
                    dependent_task_id=_resolved(operation.dependent_task_id, task_ids),
                ),
            )
            record(index, edge.id, None, dependencies.dependency_values(edge))
    return task_ids, changes


def _record_decision(
    db: Session,
    proposal: Proposal,
    actor: UUID,
    decision_type: DecisionType,
    version: int,
    *,
    reason: str | None = None,
) -> ApprovalDecision:
    decision = ApprovalDecision(
        project_id=proposal.project_id,
        proposal_id=proposal.id,
        decided_by=actor,
        decision=decision_type,
        reason=reason,
        reviewed_project_version=version,
    )
    db.add(decision)
    db.flush()
    proposal.state = _DECISION_STATES[decision_type]
    proposal.updated_at = decision.created_at
    if decision_type == DecisionType.APPROVED:
        proposal.applied_at = decision.created_at
        proposal.applied_version = version + 1
    return decision


def _record_audit(
    db: Session,
    project: Project,
    proposal: Proposal,
    actor: WorkspaceChange,
    decision: ApprovalDecision,
    *,
    application: dict[str, object] | None = None,
) -> WorkspaceAuditEvent:
    event = actor.audit(
        db,
        project.workspace_id,
        f"proposal.{proposal.state}",
        proposal.id,
        {
            "before": {"state": ProposalState.IN_REVIEW},
            "after": {"state": proposal.state, "base_version": proposal.base_version},
            "project_version_before": decision.reviewed_project_version,
            "project_version_after": project.version,
            "review_reason": decision.reason,
            **(application or {}),
        },
        project_id=project.id,
        proposal_id=proposal.id,
        decision_id=decision.id,
    )
    db.flush()
    return event


def _preflight(
    db: Session, project: Project, proposal: Proposal, actor: WorkspaceChange, expected: int
) -> list[Operation] | APIError:
    stale = _pending_review(project, proposal)
    if stale is not None:
        # Persist the lifecycle-only outcome before any official mutation is staged.
        if proposal.state == ProposalState.IN_REVIEW:
            proposal.state = ProposalState.STALE
            proposal.updated_at = datetime.now(UTC)
            service.audit_lifecycle(db, actor, project, proposal, "stale", ProposalState.IN_REVIEW)
        return stale

    check_project_version(project, expected)
    evidence_issue = evidence.review_issue(db, project, proposal, check_current=True)
    if evidence_issue == "PROPOSAL_EVIDENCE_CHANGED":
        proposal.state = ProposalState.STALE
        proposal.updated_at = datetime.now(UTC)
        service.audit_lifecycle(db, actor, project, proposal, "stale", ProposalState.IN_REVIEW)
        return APIError(409, evidence_issue)
    if evidence_issue is not None:
        raise APIError(409, evidence_issue)

    try:
        if proposal.schema_version != 1:
            raise validation.InvalidOperation("UNSUPPORTED_PROPOSAL_SCHEMA")
        try:
            operations = operation_list.validate_python(proposal.proposed_changes)
        except ValidationError:
            raise validation.InvalidOperation("INVALID_PROPOSAL_PAYLOAD") from None
        validation.evaluate(
            db,
            project,
            ProposalType(proposal.proposal_type),
            operations,
            has_required_source=any(
                pin.get("is_required") is True for pin in (proposal.reviewed_sources or [])
            ),
        )
    except validation.InvalidOperation as failure:
        proposal.state = ProposalState.INVALID
        proposal.updated_at = datetime.now(UTC)
        proposal.validation_issues = [failure.issue.model_dump()]
        service.audit_lifecycle(db, actor, project, proposal, "invalid", ProposalState.IN_REVIEW)
        details: dict[str, str | int] = {"issue": failure.issue.code}
        if failure.issue.operation_index is not None:
            details["operation_index"] = failure.issue.operation_index
        return APIError(409, "INVALID_PROPOSAL_OPERATIONS", details=details)
    return operations


def approve(
    db: Session, proposal_id: UUID, actor: WorkspaceChange, precondition: Sequence[str]
) -> PlanResult[ApprovalOutcome]:
    with db.begin():
        project, proposal, decision = _lock_review(db, proposal_id, actor.actor_id)
        expected = expected_project_version(precondition)
        if decision is not None:
            if (
                decision.decision != DecisionType.APPROVED
                or decision.decided_by != actor.actor_id
                or decision.reviewed_project_version != expected
            ):
                raise APIError(409, "PROPOSAL_ALREADY_REVIEWED")
            issue = evidence.review_issue(db, project, proposal, check_current=False)
            if issue is not None:
                raise APIError(409, issue)
            return _approval_result(proposal, decision, repository.review_audit(db, decision))

        operations = _preflight(db, project, proposal, actor, expected)
        if not isinstance(operations, APIError):
            resolved, changes = _apply_operations(db, project, actor.actor_id, operations)
            if not changes:
                raise APIError(409, "NO_MEANINGFUL_PROPOSAL_CHANGES")
            previous = increment_project_version(project)
            decision = _record_decision(
                db, proposal, actor.actor_id, DecisionType.APPROVED, previous
            )
            event = _record_audit(
                db,
                project,
                proposal,
                actor,
                decision,
                application={
                    "operations": changes,
                    "resolved_task_ids": {key: str(value) for key, value in resolved.items()},
                },
            )
            return _approval_result(proposal, decision, event)
    raise operations


def close_review(
    db: Session,
    proposal_id: UUID,
    actor: WorkspaceChange,
    decision_type: Literal[DecisionType.REJECTED, DecisionType.CHANGES_REQUESTED],
    reason: str,
) -> PlanResult[ReviewedProposalView]:
    with db.begin():
        project, proposal, decision = _lock_review(db, proposal_id, actor.actor_id)
        if decision is None:
            stale = _pending_review(project, proposal)
            if stale is not None:
                raise stale
            decision = _record_decision(
                db, proposal, actor.actor_id, decision_type, project.version, reason=reason
            )
            event = _record_audit(db, project, proposal, actor, decision)
        else:
            if (
                decision.decision != decision_type
                or decision.decided_by != actor.actor_id
                or decision.reason != reason
            ):
                raise APIError(409, "PROPOSAL_ALREADY_REVIEWED")
            event = repository.review_audit(db, decision)
        original = service.proposal_result(db, project, proposal)
        return PlanResult(
            data=ReviewedProposalView(
                **original.data.model_dump(),
                review_decision=DecisionView.model_validate(decision),
                audit_event_id=event.id,
            ),
            meta=original.meta,
        )
