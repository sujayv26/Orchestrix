"""Storage for restricted workspace administration audit records."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models import Base


class WorkspaceAuditEvent(Base):
    """Append-only history for workspace administration and its task side effects."""

    __tablename__ = "workspace_audit_events"
    __table_args__ = (
        ForeignKeyConstraint(
            ["workspace_id", "project_id"],
            ["projects.workspace_id", "projects.id"],
            name="fk_workspace_audit_scoped_project",
            ondelete="RESTRICT",
        ),
        Index("ix_product_audit_time", "created_at"),
        Index("ix_workspace_audit_workspace_created", "workspace_id", "created_at"),
        ForeignKeyConstraint(
            ["project_id", "proposal_id"],
            ["proposals.project_id", "proposals.id"],
            name="fk_workspace_audit_proposal",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["project_id", "proposal_id", "decision_id"],
            [
                "approval_decisions.project_id",
                "approval_decisions.proposal_id",
                "approval_decisions.id",
            ],
            name="fk_workspace_audit_decision",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "(proposal_id IS NULL OR (project_id IS NOT NULL AND entity_id = proposal_id)) AND "
            "((action IN ('proposal.applied', 'proposal.rejected', 'proposal.changes_requested') "
            "AND proposal_id IS NOT NULL AND decision_id IS NOT NULL) OR "
            "(action NOT IN "
            "('proposal.applied', 'proposal.rejected', 'proposal.changes_requested') "
            "AND decision_id IS NULL))",
            name="ck_workspace_audit_review_scope",
        ),
        Index(
            "uq_workspace_audit_applied_proposal",
            "proposal_id",
            unique=True,
            postgresql_where=text("action = 'proposal.applied'"),
        ),
        Index("uq_workspace_audit_decision", "decision_id", unique=True),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=func.gen_random_uuid())
    workspace_id: Mapped[UUID] = mapped_column(
        ForeignKey("workspaces.id", name="fk_workspace_audit_workspace", ondelete="RESTRICT")
    )
    project_id: Mapped[UUID | None]
    actor_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", name="fk_workspace_audit_actor", ondelete="RESTRICT")
    )
    action: Mapped[str] = mapped_column(String(50))
    entity_id: Mapped[UUID]
    proposal_id: Mapped[UUID | None]
    decision_id: Mapped[UUID | None]
    correlation_id: Mapped[UUID]
    details: Mapped[dict[str, object]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
