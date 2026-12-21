"""Reserve AI planning requests and replay safe outcomes across transactions."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "20261221_0007"
down_revision = "20261221_0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "planning_attempts",
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("actor_id", sa.Uuid(), nullable=False),
        sa.Column("operation", sa.String(20), nullable=False),
        sa.Column("key", sa.String(128), nullable=False),
        sa.Column("fingerprint", sa.String(64), nullable=False),
        sa.Column("source_version_id", sa.Uuid(), nullable=False),
        sa.Column("base_version", sa.BigInteger(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("options", postgresql.JSONB(), nullable=False),
        sa.Column("outcome", postgresql.JSONB(none_as_null=True), nullable=True),
        sa.PrimaryKeyConstraint("project_id", "actor_id", "operation", "key"),
        sa.ForeignKeyConstraint(
            ["project_id", "source_version_id"],
            ["document_versions.project_id", "document_versions.id"],
            name="fk_planning_attempt_source",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["actor_id"], ["users.id"], name="fk_planning_attempt_actor", ondelete="RESTRICT"
        ),
        sa.CheckConstraint(
            "operation IN ('plan', 'blocker', 'retry_plan', 'retry_blocker')",
            name="ck_planning_attempt_operation",
        ),
        sa.CheckConstraint("base_version > 0", name="ck_planning_attempt_base_version"),
    )
    op.create_index(
        "ix_planning_attempt_source",
        "planning_attempts",
        ["project_id", "source_version_id", "expires_at"],
    )


def downgrade() -> None:
    # Dropping a receipt would allow the same request to create another draft after re-upgrade.
    op.execute(
        """DO $$ BEGIN
        LOCK TABLE planning_attempts IN ACCESS EXCLUSIVE MODE;
        IF EXISTS (SELECT 1 FROM planning_attempts) THEN
            RAISE EXCEPTION 'Cannot downgrade planning history with recorded attempts';
        END IF;
        END $$"""
    )
    op.drop_table("planning_attempts")
