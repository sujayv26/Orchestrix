"""Project-scoped proposal and evidence persistence."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
    literal_column,
    text,
    true,
)
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql.elements import ColumnElement

from app.models import Base, EntityTimestamps


class Document(Base):
    __tablename__ = "documents"
    __table_args__ = (
        UniqueConstraint("project_id", "id", name="uq_documents_project_id"),
        ForeignKeyConstraint(
            ["workspace_id", "project_id"],
            ["projects.workspace_id", "projects.id"],
            name="fk_documents_workspace_project",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "source_type IN ('manual_note', 'project_brief', 'blocker_report', "
            "'github_issue', 'uploaded_document')",
            name="ck_documents_source_type",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=func.gen_random_uuid())
    workspace_id: Mapped[UUID]
    project_id: Mapped[UUID]
    title: Mapped[str] = mapped_column(String(250))
    source_type: Mapped[str] = mapped_column(String(30))
    external_source_id: Mapped[str | None] = mapped_column(Text)
    source_url: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", name="fk_documents_creator", ondelete="RESTRICT")
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class DocumentVersion(Base):
    __tablename__ = "document_versions"
    __table_args__ = (
        UniqueConstraint("project_id", "id", name="uq_document_versions_project_id"),
        UniqueConstraint("document_id", "version", name="uq_document_versions_document_version"),
        ForeignKeyConstraint(
            ["project_id", "document_id"],
            ["documents.project_id", "documents.id"],
            name="fk_document_versions_document",
            ondelete="RESTRICT",
        ),
        CheckConstraint("version > 0", name="ck_document_versions_positive_version"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=func.gen_random_uuid())
    document_id: Mapped[UUID]
    project_id: Mapped[UUID]
    version: Mapped[int]
    content: Mapped[str] = mapped_column(Text)
    content_hash: Mapped[str] = mapped_column(Text)
    created_by: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", name="fk_document_versions_creator", ondelete="RESTRICT")
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


def document_keyword_vector() -> ColumnElement[str]:
    """Keep index and search expressions identical, including the text bound."""
    normalized = func.regexp_replace(
        func.left(DocumentVersion.content, literal_column("16000")),
        literal_column("'[^[:alnum:]]+'"),
        literal_column("' '"),
        literal_column("'g'"),
    )
    return func.to_tsvector(literal_column("'simple'::regconfig"), normalized, type_=TSVECTOR)


Base.metadata.tables["document_versions"].append_constraint(
    Index("ix_document_versions_keywords", document_keyword_vector(), postgresql_using="gin")
)
Index(
    "ix_documents_active_project_notes",
    Document.project_id,
    Document.created_at,
    Document.id,
    postgresql_where=Document.archived_at.is_(None) & (Document.source_type == "manual_note"),
)


class Proposal(EntityTimestamps, Base):
    __tablename__ = "proposals"
    __table_args__ = (
        UniqueConstraint("project_id", "id", name="uq_proposals_project_id"),
        ForeignKeyConstraint(
            ["project_id", "predecessor_proposal_id"],
            ["proposals.project_id", "proposals.id"],
            name="fk_proposals_predecessor",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "proposal_type IN ('initial_project_plan', 'task_update', 'blocker_impact', "
            "'dependency_change', 'schedule_adjustment')",
            name="ck_proposals_type",
        ),
        CheckConstraint(
            "state IN ('draft', 'validated', 'in_review', 'applied', 'invalid', 'rejected', "
            "'stale', 'changes_requested')",
            name="ck_proposals_state",
        ),
        CheckConstraint("base_version > 0", name="ck_proposals_base_version"),
        CheckConstraint("schema_version > 0", name="ck_proposals_schema_version"),
        CheckConstraint(
            "jsonb_typeof(proposed_changes) = 'array'", name="ck_proposals_operations_array"
        ),
        CheckConstraint("predecessor_proposal_id <> id", name="ck_proposals_distinct_predecessor"),
        CheckConstraint(
            "(state = 'applied' AND applied_at IS NOT NULL AND applied_version IS NOT NULL "
            "AND applied_version - 1 = base_version) OR "
            "(state <> 'applied' AND applied_at IS NULL AND applied_version IS NULL)",
            name="ck_proposals_applied_state",
        ),
        CheckConstraint(
            "(state NOT IN ('in_review', 'applied', 'rejected', 'changes_requested') "
            "OR entered_review_at IS NOT NULL) AND "
            "(state NOT IN ('draft', 'validated') OR entered_review_at IS NULL)",
            name="ck_proposals_review_entry",
        ),
        Index("ix_proposals_project_state", "project_id", "state"),
        Index("ix_proposals_project_created", "project_id", "created_at", "id"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=func.gen_random_uuid())
    project_id: Mapped[UUID] = mapped_column(
        ForeignKey("projects.id", name="fk_proposals_project", ondelete="RESTRICT")
    )
    proposal_type: Mapped[str] = mapped_column(String(40))
    title: Mapped[str] = mapped_column(String(250))
    summary: Mapped[str] = mapped_column(Text)
    proposed_changes: Mapped[list[dict[str, object]]] = mapped_column(JSONB)
    schema_version: Mapped[int]
    base_version: Mapped[int] = mapped_column(BigInteger)
    predecessor_proposal_id: Mapped[UUID | None]
    state: Mapped[str] = mapped_column(String(30))
    created_by: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", name="fk_proposals_creator", ondelete="RESTRICT")
    )
    entered_review_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    applied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    applied_version: Mapped[int | None] = mapped_column(BigInteger)
    validation_issues: Mapped[list[dict[str, object]]] = mapped_column(
        JSONB, server_default=text("'[]'::jsonb")
    )
    comparison: Mapped[dict[str, object] | None] = mapped_column(JSONB(none_as_null=True))
    reviewed_sources: Mapped[list[dict[str, object]] | None] = mapped_column(
        JSONB(none_as_null=True)
    )


class ProposalSource(Base):
    __tablename__ = "proposal_sources"
    __table_args__ = (
        ForeignKeyConstraint(
            ["project_id", "proposal_id"],
            ["proposals.project_id", "proposals.id"],
            name="fk_proposal_sources_proposal",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["project_id", "document_version_id"],
            ["document_versions.project_id", "document_versions.id"],
            name="fk_proposal_sources_version",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "(excerpt_start IS NULL AND excerpt_end IS NULL) OR "
            "(excerpt_start IS NOT NULL AND excerpt_end IS NOT NULL "
            "AND excerpt_start >= 0 AND excerpt_start < excerpt_end)",
            name="ck_proposal_sources_excerpt",
        ),
        CheckConstraint("chunk_id IS NULL", name="ck_proposal_sources_no_chunks"),
        Index("ix_proposal_sources_project_proposal", "project_id", "proposal_id"),
        Index("ix_proposal_sources_project_version", "project_id", "document_version_id"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=func.gen_random_uuid())
    proposal_id: Mapped[UUID]
    project_id: Mapped[UUID]
    document_version_id: Mapped[UUID]
    chunk_id: Mapped[UUID | None]
    is_required: Mapped[bool] = mapped_column(server_default=true())
    excerpt_start: Mapped[int | None]
    excerpt_end: Mapped[int | None]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ProposalRequest(Base):
    """Durable identity of a completed idempotent proposal action."""

    __tablename__ = "proposal_requests"
    __table_args__ = (
        ForeignKeyConstraint(
            ["project_id", "proposal_id"],
            ["proposals.project_id", "proposals.id"],
            name="fk_proposal_requests_proposal",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "operation IN ('create', 'submit', 'refresh', 'revision')",
            name="ck_proposal_requests_operation",
        ),
    )

    project_id: Mapped[UUID] = mapped_column(primary_key=True)
    actor_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", name="fk_proposal_requests_actor", ondelete="RESTRICT"),
        primary_key=True,
    )
    operation: Mapped[str] = mapped_column(String(20), primary_key=True)
    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    fingerprint: Mapped[str] = mapped_column(String(64))
    proposal_id: Mapped[UUID]


class ApprovalDecision(Base):
    """One historical human decision for an immutable review."""

    __tablename__ = "approval_decisions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["project_id", "proposal_id"],
            ["proposals.project_id", "proposals.id"],
            name="fk_approval_decisions_proposal",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("proposal_id", name="uq_approval_decisions_proposal"),
        UniqueConstraint("project_id", "proposal_id", "id", name="uq_approval_decisions_scope"),
        CheckConstraint(
            "(decision = 'approved' AND reason IS NULL) OR "
            "(decision IN ('rejected', 'changes_requested') AND "
            "reason IS NOT NULL AND reason ~ '[^[:space:]]' AND char_length(reason) <= 5000)",
            name="ck_approval_decisions_type_reason",
        ),
        CheckConstraint("reviewed_project_version > 0", name="ck_approval_decisions_version"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=func.gen_random_uuid())
    project_id: Mapped[UUID]
    proposal_id: Mapped[UUID]
    decided_by: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", name="fk_approval_decisions_actor", ondelete="RESTRICT")
    )
    decision: Mapped[str] = mapped_column(String(30))
    reason: Mapped[str | None] = mapped_column(Text)
    reviewed_project_version: Mapped[int] = mapped_column(BigInteger)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
