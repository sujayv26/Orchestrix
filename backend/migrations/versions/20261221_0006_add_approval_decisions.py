"""Persist human review decisions and link them to project audit history."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "20261221_0006"
down_revision = "20261221_0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("proposals", sa.Column("reviewed_sources", postgresql.JSONB()))
    op.create_table(
        "approval_decisions",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), primary_key=True),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("proposal_id", sa.Uuid(), nullable=False),
        sa.Column("decided_by", sa.Uuid(), nullable=False),
        sa.Column("decision", sa.String(30), nullable=False),
        sa.Column("reason", sa.Text()),
        sa.Column("reviewed_project_version", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(
            ["project_id", "proposal_id"],
            ["proposals.project_id", "proposals.id"],
            name="fk_approval_decisions_proposal",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["decided_by"],
            ["users.id"],
            name="fk_approval_decisions_actor",
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint("proposal_id", name="uq_approval_decisions_proposal"),
        sa.UniqueConstraint("project_id", "proposal_id", "id", name="uq_approval_decisions_scope"),
        sa.CheckConstraint(
            "(decision = 'approved' AND reason IS NULL) OR "
            "(decision IN ('rejected', 'changes_requested') AND "
            "reason IS NOT NULL AND reason ~ '[^[:space:]]' AND char_length(reason) <= 5000)",
            name="ck_approval_decisions_type_reason",
        ),
        sa.CheckConstraint("reviewed_project_version > 0", name="ck_approval_decisions_version"),
    )
    audit = "workspace_audit_events"
    op.add_column(audit, sa.Column("proposal_id", sa.Uuid()))
    op.add_column(audit, sa.Column("decision_id", sa.Uuid()))
    op.create_foreign_key(
        "fk_workspace_audit_proposal",
        audit,
        "proposals",
        ["project_id", "proposal_id"],
        ["project_id", "id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "fk_workspace_audit_decision",
        audit,
        "approval_decisions",
        ["project_id", "proposal_id", "decision_id"],
        ["project_id", "proposal_id", "id"],
        ondelete="RESTRICT",
    )
    op.create_check_constraint(
        "ck_workspace_audit_review_scope",
        audit,
        "(proposal_id IS NULL OR (project_id IS NOT NULL AND entity_id = proposal_id)) AND "
        "((action IN ('proposal.applied', 'proposal.rejected', 'proposal.changes_requested') "
        "AND proposal_id IS NOT NULL AND decision_id IS NOT NULL) OR "
        "(action NOT IN ('proposal.applied', 'proposal.rejected', 'proposal.changes_requested') "
        "AND decision_id IS NULL))",
    )
    op.create_index(
        "uq_workspace_audit_applied_proposal",
        audit,
        ["proposal_id"],
        unique=True,
        postgresql_where=sa.text("action = 'proposal.applied'"),
    )
    op.create_index("uq_workspace_audit_decision", audit, ["decision_id"], unique=True)


def downgrade() -> None:
    # Keep committed review history and replay outcomes attached to official plan changes.
    op.execute(
        """DO $$ BEGIN
        LOCK TABLE approval_decisions IN ACCESS EXCLUSIVE MODE;
        IF EXISTS (SELECT 1 FROM approval_decisions) THEN
            RAISE EXCEPTION 'Cannot downgrade approval history with recorded decisions';
        END IF;
        END $$"""
    )
    audit = "workspace_audit_events"
    op.drop_index("uq_workspace_audit_decision", table_name=audit)
    op.drop_index("uq_workspace_audit_applied_proposal", table_name=audit)
    op.drop_constraint("ck_workspace_audit_review_scope", audit, type_="check")
    op.drop_constraint("fk_workspace_audit_decision", audit, type_="foreignkey")
    op.drop_constraint("fk_workspace_audit_proposal", audit, type_="foreignkey")
    op.drop_column(audit, "decision_id")
    op.drop_column(audit, "proposal_id")
    op.drop_table("approval_decisions")
    op.drop_column("proposals", "reviewed_sources")
