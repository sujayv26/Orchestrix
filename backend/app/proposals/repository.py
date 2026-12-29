"""Scoped persistence queries for proposals, citations and request receipts."""

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import ColumnElement, case, func, or_, select
from sqlalchemy.orm import Session

from app.github.evidence import issue_scope
from app.plans.repository import keyset_page
from app.proposal_models import (
    ApprovalDecision,
    Document,
    DocumentVersion,
    Proposal,
    ProposalSource,
)
from app.proposals.schemas import ProposalQuery, ProposalState
from app.workspace_models import WorkspaceAuditEvent

PENDING_STATES = (
    ProposalState.DRAFT,
    ProposalState.VALIDATED,
    ProposalState.IN_REVIEW,
)


def project_of(db: Session, proposal_id: UUID) -> UUID | None:
    return db.scalar(select(Proposal.project_id).where(Proposal.id == proposal_id))


def proposal_by_id(
    db: Session, project_id: UUID, proposal_id: UUID, *, lock: bool = False
) -> Proposal | None:
    query = select(Proposal).where(Proposal.id == proposal_id, Proposal.project_id == project_id)
    if lock:
        query = query.with_for_update()
    return db.scalar(query)


def list_proposals(
    db: Session,
    project_id: UUID,
    version: int,
    filters: ProposalQuery,
    *,
    contributor: UUID | None,
) -> tuple[list[Proposal], str | None]:
    query = select(Proposal).where(Proposal.project_id == project_id)
    if contributor is not None:
        query = query.where(
            or_(Proposal.created_by == contributor, Proposal.entered_review_at.is_not(None))
        )
    if filters.state is not None:
        state: ColumnElement[str] = case(
            (
                (
                    Proposal.state.in_(PENDING_STATES)
                    | (
                        (Proposal.state == ProposalState.INVALID)
                        & Proposal.entered_review_at.is_(None)
                    )
                )
                & (Proposal.base_version != version),
                ProposalState.STALE,
            ),
            else_=Proposal.state,
        )
        query = query.where(state == filters.state)
    return keyset_page(
        db,
        query,
        Proposal.created_at,
        Proposal.id,
        filters,
        f"proposals:{project_id}:{contributor}",
        descending=True,
    )


def versions_for_inputs(
    db: Session, project_id: UUID, ids: set[UUID], *, workspace_id: UUID
) -> dict[UUID, int]:
    if not ids:
        return {}
    rows = db.execute(
        select(DocumentVersion.id, func.char_length(DocumentVersion.content))
        .join(Document, Document.id == DocumentVersion.document_id)
        .where(
            DocumentVersion.id.in_(ids),
            DocumentVersion.project_id == project_id,
            Document.project_id == project_id,
            Document.workspace_id == workspace_id,
            or_(Document.source_type != "github_issue", issue_scope(db, project_id)),
            Document.archived_at.is_(None),
        )
    ).tuples()
    return dict(rows.all())


def source_rows(
    db: Session, proposal: Proposal
) -> Sequence[tuple[ProposalSource, DocumentVersion, Document]]:
    return (
        db.execute(
            select(ProposalSource, DocumentVersion, Document)
            .join(DocumentVersion, DocumentVersion.id == ProposalSource.document_version_id)
            .join(Document, Document.id == DocumentVersion.document_id)
            .where(
                ProposalSource.project_id == proposal.project_id,
                ProposalSource.proposal_id == proposal.id,
            )
            .order_by(
                ProposalSource.document_version_id,
                ProposalSource.excerpt_start,
                ProposalSource.excerpt_end,
                ProposalSource.id,
            )
        )
        .tuples()
        .all()
    )


def latest_versions(
    db: Session, project_id: UUID, document_ids: set[UUID]
) -> dict[UUID, DocumentVersion]:
    if not document_ids:
        return {}
    rows = db.scalars(
        select(DocumentVersion)
        .where(
            DocumentVersion.project_id == project_id, DocumentVersion.document_id.in_(document_ids)
        )
        .distinct(DocumentVersion.document_id)
        .order_by(DocumentVersion.document_id, DocumentVersion.version.desc())
    )
    return {version.document_id: version for version in rows}


def review_decision(db: Session, proposal: Proposal) -> ApprovalDecision | None:
    return db.scalar(
        select(ApprovalDecision).where(
            ApprovalDecision.project_id == proposal.project_id,
            ApprovalDecision.proposal_id == proposal.id,
        )
    )


def review_audit(db: Session, decision: ApprovalDecision) -> WorkspaceAuditEvent:
    return db.scalars(
        select(WorkspaceAuditEvent).where(
            WorkspaceAuditEvent.project_id == decision.project_id,
            WorkspaceAuditEvent.proposal_id == decision.proposal_id,
            WorkspaceAuditEvent.decision_id == decision.id,
        )
    ).one()
