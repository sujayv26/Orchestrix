"""Authorized proposal state transitions, comparison and immutable review submission."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.errors import APIError
from app.models import Project, User
from app.plans.schemas import PageMeta, PlanPage, PlanResult, VersionMeta
from app.plans.service import authorized_project
from app.proposal_models import Proposal, ProposalRequest
from app.proposals import evidence, repository, requests, validation
from app.proposals.requests import RequestOperation
from app.proposals.schemas import (
    BlockerFixture,
    Comparison,
    DecisionView,
    DraftPatch,
    ManualDraft,
    ProposalContent,
    ProposalDiff,
    ProposalQuery,
    ProposalState,
    ProposalSummary,
    ProposalType,
    ProposalView,
    SourceView,
    ValidationIssue,
    operation_list,
)
from app.workspaces import CONTRIBUTOR_ROLES, Role, WorkspaceChange, require_workspace

_EDITABLE = (ProposalState.DRAFT, ProposalState.INVALID, ProposalState.VALIDATED)


def _state(proposal: Proposal, project: Project) -> ProposalState:
    state = ProposalState(proposal.state)
    pending = state in repository.PENDING_STATES or (
        state == ProposalState.INVALID and proposal.entered_review_at is None
    )
    if pending and proposal.base_version != project.version:
        return ProposalState.STALE
    return state


def _project(db: Session, project_id: UUID, actor: UUID, *, lock: bool) -> tuple[Project, bool]:
    project = authorized_project(
        db, project_id, actor, roles=CONTRIBUTOR_ROLES, lock=lock, include_archived=True
    )
    access = require_workspace(db, project.workspace_id, actor, roles=CONTRIBUTOR_ROLES)
    return project, access.membership.role == Role.MANAGER


def _proposal(
    db: Session, project: Project, proposal_id: UUID, actor: UUID, manager: bool, *, edit: bool
) -> Proposal:
    proposal = repository.proposal_by_id(db, project.id, proposal_id, lock=edit)
    if proposal is None or (
        not manager and proposal.created_by != actor and proposal.entered_review_at is None
    ):
        raise APIError(404, "RESOURCE_NOT_FOUND")
    if edit and not manager and proposal.created_by != actor:
        raise APIError(403, "ACCESS_DENIED")
    return proposal


def _project_id(db: Session, proposal_id: UUID) -> UUID:
    project_id = repository.project_of(db, proposal_id)
    if project_id is None:
        raise APIError(404, "RESOURCE_NOT_FOUND")
    return project_id


def _require_active(project: Project) -> None:
    if project.archived_at is not None:
        raise APIError(409, "PROJECT_ARCHIVED")


def _lock_request(
    db: Session, project_id: UUID, actor: UUID, operation: RequestOperation, key: str
) -> tuple[Project, bool]:
    # Check scope before revealing a request collision, then recheck under the normal write locks.
    _project(db, project_id, actor, lock=False)
    requests.claim(db, project_id, actor, operation, key)
    return _project(db, project_id, actor, lock=True)


def _receipt(
    db: Session,
    proposal: Proposal,
    actor: UUID,
    operation: RequestOperation,
    key: str,
    fingerprint: str,
) -> None:
    db.add(
        ProposalRequest(
            project_id=proposal.project_id,
            actor_id=actor,
            operation=operation,
            key=key,
            fingerprint=fingerprint,
            proposal_id=proposal.id,
        )
    )


def audit_lifecycle(
    db: Session,
    change: WorkspaceChange,
    project: Project,
    proposal: Proposal,
    event: str,
    previous_state: str | None = None,
) -> None:
    change.audit(
        db,
        project.workspace_id,
        f"proposal.{event}",
        proposal.id,
        {
            "before": {"state": previous_state} if previous_state is not None else None,
            "after": {
                "state": proposal.state,
                "base_version": proposal.base_version,
                "predecessor_proposal_id": (
                    str(proposal.predecessor_proposal_id)
                    if proposal.predecessor_proposal_id
                    else None
                ),
                "validation_issue_count": len(proposal.validation_issues),
            },
            "project_version_before": project.version,
            "project_version_after": project.version,
        },
        project_id=project.id,
        proposal_id=proposal.id,
    )


def proposal_result(db: Session, project: Project, proposal: Proposal) -> PlanResult[ProposalView]:
    db.flush()
    summary = ProposalSummary.model_validate(proposal).model_copy(
        update={
            "state": _state(proposal, project),
            "author_name": db.scalar(select(User.full_name).where(User.id == proposal.created_by)),
        }
    )
    sources, unavailable = evidence.visible_sources(db, proposal)
    return PlanResult(
        data=ProposalView(
            **summary.model_dump(),
            operations=operation_list.validate_python(proposal.proposed_changes),
            sources=sources,
            unavailable_required_sources=unavailable,
            validation_issues=[
                ValidationIssue.model_validate(issue) for issue in proposal.validation_issues
            ],
        ),
        meta=VersionMeta(project_version=project.version),
    )


def _new_draft(
    db: Session,
    project: Project,
    actor: UUID,
    content: ProposalContent,
    predecessor: UUID | None = None,
) -> Proposal:
    proposal = Proposal(
        project_id=project.id,
        created_by=actor,
        state=ProposalState.DRAFT,
        base_version=project.version,
        proposal_type=content.proposal_type,
        title=content.title,
        summary=content.summary,
        schema_version=content.schema_version,
        predecessor_proposal_id=predecessor,
        proposed_changes=operation_list.dump_python(content.operations, mode="json"),
        validation_issues=[],
    )
    db.add(proposal)
    db.flush()
    evidence.replace_sources(db, project, proposal, content.sources)
    return proposal


def create(
    db: Session,
    project_id: UUID,
    actor: WorkspaceChange,
    data: ManualDraft | BlockerFixture,
    key: str,
) -> PlanResult[ProposalView]:
    digest = requests.fingerprint(data, None)
    with db.begin():
        project, manager = _lock_request(db, project_id, actor.actor_id, "create", key)
        replay_id = requests.replay(db, project.id, actor.actor_id, "create", key, digest)
        if replay_id is not None:
            return proposal_result(
                db, project, _proposal(db, project, replay_id, actor.actor_id, manager, edit=False)
            )
        _require_active(project)
        predecessor_id = None
        if isinstance(data, BlockerFixture):
            content = evidence.blocker_fixture(db, project, actor.actor_id, data.task_id)
        else:
            content = data
            predecessor_id = data.predecessor_proposal_id
            if predecessor_id is not None:
                predecessor = _proposal(
                    db, project, predecessor_id, actor.actor_id, manager, edit=True
                )
                if (
                    predecessor.state != ProposalState.INVALID
                    or predecessor.entered_review_at is None
                ):
                    raise APIError(409, "INVALID_PROPOSAL_STATE")
        proposal = _new_draft(db, project, actor.actor_id, content, predecessor_id)
        audit_lifecycle(db, actor, project, proposal, "created")
        _receipt(db, proposal, actor.actor_id, "create", key, digest)
        return proposal_result(db, project, proposal)


def stage_generated_draft(
    db: Session, project: Project, actor: WorkspaceChange, content: ProposalContent
) -> UUID:
    """Validate and save a draft inside the caller's authorized, version-checked transaction."""
    _require_active(project)
    validation.evaluate(
        db,
        project,
        content.proposal_type,
        content.operations,
        has_required_source=any(source.is_required for source in content.sources),
    )
    proposal = _new_draft(db, project, actor.actor_id, content)
    audit_lifecycle(db, actor, project, proposal, "created")
    return proposal.id


def list_project(
    db: Session, project_id: UUID, actor: UUID, filters: ProposalQuery
) -> PlanPage[ProposalSummary]:
    with db.begin():
        db.connection(execution_options={"isolation_level": "REPEATABLE READ"})
        project, manager = _project(db, project_id, actor, lock=False)
        items, cursor = repository.list_proposals(
            db, project.id, project.version, filters, contributor=None if manager else actor
        )
        author_names = {
            user_id: full_name
            for user_id, full_name in db.execute(
                select(User.id, User.full_name).where(
                    User.id.in_({item.created_by for item in items})
                )
            )
        }
        return PlanPage[ProposalSummary](
            data=[
                ProposalSummary.model_validate(item).model_copy(
                    update={
                        "state": _state(item, project),
                        "author_name": author_names.get(item.created_by),
                    }
                )
                for item in items
            ],
            meta=PageMeta(next_cursor=cursor, project_version=project.version),
        )


def get(db: Session, proposal_id: UUID, actor: UUID) -> PlanResult[ProposalView]:
    with db.begin():
        db.connection(execution_options={"isolation_level": "REPEATABLE READ"})
        project, manager = _project(db, _project_id(db, proposal_id), actor, lock=False)
        return proposal_result(
            db, project, _proposal(db, project, proposal_id, actor, manager, edit=False)
        )


def _require_editable(proposal: Proposal, project: Project) -> None:
    _require_active(project)
    state = _state(proposal, project)
    if state == ProposalState.STALE:
        raise APIError(409, "STALE_PROPOSAL", details={"current_project_version": project.version})
    if state not in _EDITABLE or proposal.entered_review_at is not None:
        raise APIError(409, "INVALID_PROPOSAL_STATE")


def edit(
    db: Session, proposal_id: UUID, actor: WorkspaceChange, data: DraftPatch
) -> PlanResult[ProposalView]:
    with db.begin():
        project, manager = _project(db, _project_id(db, proposal_id), actor.actor_id, lock=True)
        proposal = _proposal(db, project, proposal_id, actor.actor_id, manager, edit=True)
        _require_editable(proposal, project)
        previous = proposal.state
        if data.title is not None:
            proposal.title = data.title
        if data.summary is not None:
            proposal.summary = data.summary
        if data.operations is not None:
            proposal.proposed_changes = operation_list.dump_python(data.operations, mode="json")
        if data.sources is not None:
            evidence.replace_sources(db, project, proposal, data.sources)
        proposal.updated_at = datetime.now(UTC)
        proposal.state = ProposalState.DRAFT
        proposal.comparison = None
        proposal.validation_issues = []
        audit_lifecycle(db, actor, project, proposal, "edited", previous)
        return proposal_result(db, project, proposal)


def _compare(
    db: Session, project: Project, proposal: Proposal
) -> tuple[Comparison | None, list[ValidationIssue]]:
    sources, unavailable = evidence.visible_sources(db, proposal)
    if unavailable:
        return None, [ValidationIssue(code="REQUIRED_EVIDENCE_UNAVAILABLE")]
    try:
        return validation.evaluate(
            db,
            project,
            ProposalType(proposal.proposal_type),
            operation_list.validate_python(proposal.proposed_changes),
            has_required_source=any(source.is_required for source in sources),
        ), []
    except validation.InvalidOperation as failure:
        return None, [failure.issue]


def _save_comparison(
    proposal: Proposal, comparison: Comparison | None, issues: list[ValidationIssue]
) -> None:
    proposal.comparison = comparison.model_dump(mode="json") if comparison is not None else None
    proposal.validation_issues = [issue.model_dump() for issue in issues]


def _review_diff(
    db: Session,
    project: Project,
    proposal: Proposal,
    visible_evidence: tuple[list[SourceView], int] | None = None,
) -> ProposalDiff:
    state = _state(proposal, project)
    historical = proposal.entered_review_at is not None or state == ProposalState.STALE
    if historical:
        comparison = (
            Comparison.model_validate(proposal.comparison)
            if proposal.comparison is not None
            else None
        )
        issues = [ValidationIssue.model_validate(issue) for issue in proposal.validation_issues]
    else:
        comparison, issues = _compare(db, project, proposal)
    sources, unavailable = (
        evidence.visible_sources(db, proposal) if visible_evidence is None else visible_evidence
    )
    return ProposalDiff(
        proposal_id=proposal.id,
        state=state,
        base_version=proposal.base_version,
        project_version=project.version,
        historical=historical,
        comparison=comparison,
        sources=sources,
        unavailable_required_sources=unavailable,
        validation_issues=issues,
    )


def compare(db: Session, proposal_id: UUID, actor: UUID) -> PlanResult[ProposalDiff]:
    with db.begin():
        db.connection(execution_options={"isolation_level": "REPEATABLE READ"})
        project, manager = _project(db, _project_id(db, proposal_id), actor, lock=False)
        proposal = _proposal(db, project, proposal_id, actor, manager, edit=False)
        return PlanResult(
            data=_review_diff(db, project, proposal),
            meta=VersionMeta(project_version=project.version),
        )


def read_review(
    db: Session, proposal_id: UUID, actor: UUID, *, project_id: UUID | None = None
) -> tuple[ProposalView, ProposalDiff, DecisionView | None]:
    """Render the payload, comparison, and permitted decision from one authorized snapshot."""
    with db.begin():
        db.connection(execution_options={"isolation_level": "REPEATABLE READ"})
        project, manager = _project(
            db, project_id or _project_id(db, proposal_id), actor, lock=False
        )
        proposal = _proposal(db, project, proposal_id, actor, manager, edit=False)
        view = proposal_result(db, project, proposal).data
        decision = (
            repository.review_decision(db, proposal)
            if manager or view.created_by == actor
            else None
        )
        return (
            view,
            _review_diff(db, project, proposal, (view.sources, view.unavailable_required_sources)),
            DecisionView.model_validate(decision) if decision is not None else None,
        )


def validate(db: Session, proposal_id: UUID, actor: WorkspaceChange) -> PlanResult[ProposalView]:
    with db.begin():
        project, manager = _project(db, _project_id(db, proposal_id), actor.actor_id, lock=True)
        proposal = _proposal(db, project, proposal_id, actor.actor_id, manager, edit=True)
        _require_editable(proposal, project)
        previous = proposal.state
        comparison, issues = _compare(db, project, proposal)
        _save_comparison(proposal, comparison, issues)
        proposal.state = ProposalState.INVALID if issues else ProposalState.VALIDATED
        audit_lifecycle(db, actor, project, proposal, proposal.state, previous)
        return proposal_result(db, project, proposal)


def submit(
    db: Session, proposal_id: UUID, actor: WorkspaceChange, key: str
) -> PlanResult[ProposalView]:
    digest = requests.fingerprint(None, proposal_id)
    with db.begin():
        project, manager = _lock_request(
            db, _project_id(db, proposal_id), actor.actor_id, "submit", key
        )
        proposal = _proposal(db, project, proposal_id, actor.actor_id, manager, edit=True)
        if requests.replay(db, project.id, actor.actor_id, "submit", key, digest) is not None:
            return proposal_result(db, project, proposal)
        _require_editable(proposal, project)
        if proposal.state != ProposalState.VALIDATED:
            raise APIError(409, "INVALID_PROPOSAL_STATE")
        previous = proposal.state
        comparison, issues = _compare(db, project, proposal)
        _save_comparison(proposal, comparison, issues)
        if issues:
            proposal.state = ProposalState.INVALID
            audit_lifecycle(db, actor, project, proposal, "invalid", previous)
        else:
            proposal.state = ProposalState.IN_REVIEW
            proposal.entered_review_at = datetime.now(UTC)
            proposal.reviewed_sources = evidence.review_snapshot(db, proposal)
            audit_lifecycle(db, actor, project, proposal, "submitted", previous)
            _receipt(db, proposal, actor.actor_id, "submit", key, digest)
        return proposal_result(db, project, proposal)


def successor(
    db: Session,
    proposal_id: UUID,
    actor: WorkspaceChange,
    key: str,
    corrected: ProposalContent | None,
) -> PlanResult[ProposalView]:
    operation: RequestOperation = "refresh" if corrected is None else "revision"
    digest = requests.fingerprint(corrected, proposal_id)
    with db.begin():
        project, manager = _lock_request(
            db, _project_id(db, proposal_id), actor.actor_id, operation, key
        )
        original = _proposal(db, project, proposal_id, actor.actor_id, manager, edit=True)
        replay_id = requests.replay(db, project.id, actor.actor_id, operation, key, digest)
        if replay_id is not None:
            return proposal_result(
                db, project, _proposal(db, project, replay_id, actor.actor_id, manager, edit=False)
            )
        _require_active(project)
        if corrected is None:
            if _state(original, project) != ProposalState.STALE:
                raise APIError(409, "INVALID_PROPOSAL_STATE")
            content = ProposalContent(
                proposal_type=ProposalType(original.proposal_type),
                title=original.title,
                summary=original.summary,
                schema_version=original.schema_version,
                operations=operation_list.validate_python(original.proposed_changes),
                sources=evidence.refreshed_sources(db, original),
            )
            if original.state != ProposalState.STALE:
                previous = original.state
                original.state = ProposalState.STALE
                audit_lifecycle(db, actor, project, original, "stale", previous)
        else:
            if original.state != ProposalState.CHANGES_REQUESTED:
                raise APIError(409, "INVALID_PROPOSAL_STATE")
            content = corrected
        proposal = _new_draft(db, project, actor.actor_id, content, original.id)
        db.flush()
        comparison, issues = _compare(db, project, proposal)
        _save_comparison(proposal, comparison, issues)
        audit_lifecycle(
            db, actor, project, proposal, "refreshed" if corrected is None else "revised"
        )
        _receipt(db, proposal, actor.actor_id, operation, key, digest)
        return proposal_result(db, project, proposal)
