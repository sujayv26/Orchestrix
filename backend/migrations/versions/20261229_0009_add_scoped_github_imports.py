"""Add project-scoped GitHub connections, import receipts and issue snapshots.

Revision ID: 20261229_0009
Revises: 20261222_0008
Create Date: 2026-12-29 03:08:53.978171

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261229_0009"
down_revision: str | Sequence[str] | None = "20261222_0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "github_connections",
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("repository_id", sa.BigInteger(), nullable=False),
        sa.Column("repository", sa.String(length=140), nullable=False),
        sa.Column("connection_id", sa.Uuid(), nullable=True),
        sa.Column("connected_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("repository_id > 0", name="ck_github_repository"),
        sa.ForeignKeyConstraint(
            ["workspace_id", "project_id"],
            ["projects.workspace_id", "projects.id"],
            name="fk_github_project",
        ),
        sa.PrimaryKeyConstraint("project_id", name=op.f("pk_github_connections")),
        sa.UniqueConstraint("project_id", "repository_id", name="uq_github_scope"),
        sa.UniqueConstraint("repository_id", name="uq_github_repository"),
    )
    op.create_table(
        "github_imports",
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("actor_id", sa.Uuid(), nullable=False),
        sa.Column("request_id", sa.Uuid(), nullable=False),
        sa.Column("connection_id", sa.Uuid(), nullable=False),
        sa.Column("page", sa.Integer(), nullable=False),
        sa.Column("scanned", sa.Integer(), nullable=False),
        sa.Column("imported", sa.Integer(), nullable=False),
        sa.Column("skipped", sa.Integer(), nullable=False),
        sa.Column("next_page", sa.Integer(), nullable=True),
        sa.Column(
            "imported_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"], name="fk_github_actor"),
        sa.ForeignKeyConstraint(
            ["project_id"], ["github_connections.project_id"], name="fk_github_import_project"
        ),
        sa.PrimaryKeyConstraint(
            "project_id", "actor_id", "request_id", name=op.f("pk_github_imports")
        ),
    )
    op.create_table(
        "github_issues",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("repository_id", sa.BigInteger(), nullable=False),
        sa.Column("external_id", sa.BigInteger(), nullable=False),
        sa.Column("number", sa.BigInteger(), nullable=False),
        sa.Column("title", sa.String(length=512), nullable=False),
        sa.Column("body", sa.String(length=65536), nullable=True),
        sa.Column("state", sa.String(length=6), nullable=False),
        sa.Column("labels", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("assignees", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "imported_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "number > 0 AND external_id > 0 AND state IN ('open','closed') "
            "AND updated_at >= created_at",
            name="ck_github_issue",
        ),
        sa.ForeignKeyConstraint(
            ["project_id", "repository_id"],
            ["github_connections.project_id", "github_connections.repository_id"],
            name="fk_github_issue_connection",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_github_issues")),
        sa.UniqueConstraint("repository_id", "external_id", name="uq_github_issue"),
        sa.UniqueConstraint("repository_id", "number", name="uq_github_number"),
    )
    op.create_index(
        "ix_github_issue_page", "github_issues", ["project_id", "imported_at", "id"], unique=False
    )


def downgrade() -> None:
    op.drop_index("ix_github_issue_page", table_name="github_issues")
    op.drop_table("github_issues")
    op.drop_table("github_imports")
    op.drop_table("github_connections")
