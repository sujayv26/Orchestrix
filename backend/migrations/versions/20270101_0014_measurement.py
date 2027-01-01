"""Separate synthetic projects and add optional paired measurements."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "20270101_0014"
down_revision = "20270101_0013"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "sample_projects",
        sa.Column("project_id", sa.Uuid(), sa.ForeignKey("projects.id"), primary_key=True),
    )
    op.execute(
        "INSERT INTO sample_projects SELECT id FROM projects "
        "WHERE name='Sample - Checkout release' AND description LIKE 'Synthetic onboarding%'"
    )
    op.add_column(
        "product_activity", sa.Column("project_id", sa.Uuid(), sa.ForeignKey("projects.id"))
    )
    op.add_column("product_activity", sa.Column("measurements", JSONB()))
    op.create_index("ix_product_audit_time", "workspace_audit_events", ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_product_audit_time", table_name="workspace_audit_events")
    op.drop_column("product_activity", "measurements")
    op.drop_column("product_activity", "project_id")
    op.drop_table("sample_projects")
