"""Add server-managed authentication sessions."""

import sqlalchemy as sa
from alembic import op

revision = "20261220_0002"
down_revision = "20261220_0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "auth_sessions",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("token_digest", sa.LargeBinary(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revocation_reason", sa.String(20), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_auth_sessions"),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_auth_sessions_user", ondelete="RESTRICT"
        ),
        sa.UniqueConstraint("token_digest", name="uq_auth_sessions_token_digest"),
        sa.CheckConstraint("octet_length(token_digest) = 32", name="ck_auth_sessions_digest_size"),
        sa.CheckConstraint(
            "created_at <= last_seen_at AND last_seen_at <= expires_at AND created_at < expires_at",
            name="ck_auth_sessions_times",
        ),
        sa.CheckConstraint(
            "(revoked_at IS NULL AND revocation_reason IS NULL) OR "
            "(revoked_at IS NOT NULL AND revoked_at >= created_at "
            "AND revocation_reason IS NOT NULL "
            "AND revocation_reason IN ('logout', 'rotation', 'inactive'))",
            name="ck_auth_sessions_revocation",
        ),
    )
    op.create_index("ix_auth_sessions_user_id", "auth_sessions", ["user_id"])
    op.create_index("ix_auth_sessions_expires_at", "auth_sessions", ["expires_at"])


def downgrade() -> None:
    op.drop_table("auth_sessions")
