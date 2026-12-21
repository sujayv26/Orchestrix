"""Persist structured proposals, versioned sources and request outcomes."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "20261221_0005"
down_revision = "20261221_0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "documents",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=250), nullable=False),
        sa.Column("source_type", sa.String(length=30), nullable=False),
        sa.Column("external_source_id", sa.Text(), nullable=True),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "source_type IN ('manual_note', 'project_brief', 'blocker_report', "
            "'github_issue', 'uploaded_document')",
            name="ck_documents_source_type",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"], ["users.id"], name="fk_documents_creator", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "project_id"],
            ["projects.workspace_id", "projects.id"],
            name="fk_documents_workspace_project",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_documents")),
        sa.UniqueConstraint("project_id", "id", name="uq_documents_project_id"),
    )
    op.create_table(
        "proposals",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("proposal_type", sa.String(length=40), nullable=False),
        sa.Column("title", sa.String(length=250), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("proposed_changes", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("schema_version", sa.Integer(), nullable=False),
        sa.Column("base_version", sa.BigInteger(), nullable=False),
        sa.Column("predecessor_proposal_id", sa.Uuid(), nullable=True),
        sa.Column("state", sa.String(length=30), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column("entered_review_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("applied_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("applied_version", sa.BigInteger(), nullable=True),
        sa.Column(
            "validation_issues",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "comparison", postgresql.JSONB(none_as_null=True, astext_type=sa.Text()), nullable=True
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "(state = 'applied' AND applied_at IS NOT NULL AND applied_version IS "
            "NOT NULL AND applied_version - 1 = base_version) OR (state <> "
            "'applied' AND applied_at IS NULL AND applied_version IS NULL)",
            name="ck_proposals_applied_state",
        ),
        sa.CheckConstraint(
            "(state NOT IN ('in_review', 'applied', 'rejected', "
            "'changes_requested') OR entered_review_at IS NOT NULL) AND (state NOT "
            "IN ('draft', 'validated') OR entered_review_at IS NULL)",
            name="ck_proposals_review_entry",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(proposed_changes) = 'array'", name="ck_proposals_operations_array"
        ),
        sa.CheckConstraint(
            "proposal_type IN ('initial_project_plan', 'task_update', "
            "'blocker_impact', 'dependency_change', 'schedule_adjustment')",
            name="ck_proposals_type",
        ),
        sa.CheckConstraint(
            "state IN ('draft', 'validated', 'in_review', 'applied', 'invalid', "
            "'rejected', 'stale', 'changes_requested')",
            name="ck_proposals_state",
        ),
        sa.CheckConstraint("base_version > 0", name="ck_proposals_base_version"),
        sa.CheckConstraint(
            "predecessor_proposal_id <> id", name="ck_proposals_distinct_predecessor"
        ),
        sa.CheckConstraint("schema_version > 0", name="ck_proposals_schema_version"),
        sa.ForeignKeyConstraint(
            ["created_by"], ["users.id"], name="fk_proposals_creator", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["project_id", "predecessor_proposal_id"],
            ["proposals.project_id", "proposals.id"],
            name="fk_proposals_predecessor",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["project_id"], ["projects.id"], name="fk_proposals_project", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_proposals")),
        sa.UniqueConstraint("project_id", "id", name="uq_proposals_project_id"),
    )
    op.create_index(
        "ix_proposals_project_created",
        "proposals",
        ["project_id", "created_at", "id"],
        unique=False,
    )
    op.create_index(
        "ix_proposals_project_state", "proposals", ["project_id", "state"], unique=False
    )
    op.create_table(
        "document_versions",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("content_hash", sa.Text(), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("version > 0", name="ck_document_versions_positive_version"),
        sa.ForeignKeyConstraint(
            ["created_by"], ["users.id"], name="fk_document_versions_creator", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["project_id", "document_id"],
            ["documents.project_id", "documents.id"],
            name="fk_document_versions_document",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_document_versions")),
        sa.UniqueConstraint("document_id", "version", name="uq_document_versions_document_version"),
        sa.UniqueConstraint("project_id", "id", name="uq_document_versions_project_id"),
    )
    op.create_table(
        "proposal_requests",
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("actor_id", sa.Uuid(), nullable=False),
        sa.Column("operation", sa.String(length=20), nullable=False),
        sa.Column("key", sa.String(length=128), nullable=False),
        sa.Column("fingerprint", sa.String(length=64), nullable=False),
        sa.Column("proposal_id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "operation IN ('create', 'submit', 'refresh', 'revision')",
            name="ck_proposal_requests_operation",
        ),
        sa.ForeignKeyConstraint(
            ["actor_id"], ["users.id"], name="fk_proposal_requests_actor", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["project_id", "proposal_id"],
            ["proposals.project_id", "proposals.id"],
            name="fk_proposal_requests_proposal",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint(
            "project_id", "actor_id", "operation", "key", name=op.f("pk_proposal_requests")
        ),
    )
    op.create_table(
        "proposal_sources",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("proposal_id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("document_version_id", sa.Uuid(), nullable=False),
        sa.Column("chunk_id", sa.Uuid(), nullable=True),
        sa.Column("is_required", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("excerpt_start", sa.Integer(), nullable=True),
        sa.Column("excerpt_end", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "(excerpt_start IS NULL AND excerpt_end IS NULL) OR (excerpt_start IS "
            "NOT NULL AND excerpt_end IS NOT NULL AND excerpt_start >= 0 AND "
            "excerpt_start < excerpt_end)",
            name="ck_proposal_sources_excerpt",
        ),
        sa.CheckConstraint("chunk_id IS NULL", name="ck_proposal_sources_no_chunks"),
        sa.ForeignKeyConstraint(
            ["project_id", "document_version_id"],
            ["document_versions.project_id", "document_versions.id"],
            name="fk_proposal_sources_version",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["project_id", "proposal_id"],
            ["proposals.project_id", "proposals.id"],
            name="fk_proposal_sources_proposal",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_proposal_sources")),
    )
    op.create_index(
        "ix_proposal_sources_project_proposal",
        "proposal_sources",
        ["project_id", "proposal_id"],
        unique=False,
    )
    op.create_index(
        "ix_proposal_sources_project_version",
        "proposal_sources",
        ["project_id", "document_version_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_table("proposal_sources")
    op.drop_table("proposal_requests")
    op.drop_table("document_versions")
    op.drop_table("proposals")
    op.drop_table("documents")
