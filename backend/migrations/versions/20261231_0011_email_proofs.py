"""Record verified identities separately from existing synthetic and legacy users."""

import sqlalchemy as sa
from alembic import op

revision = "20261231_0011"
down_revision = "20261229_0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "verified_emails",
        sa.Column(
            "user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
        ),
        sa.Column("email", sa.String(254), nullable=False),
        sa.Column(
            "verified_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_table(
        "email_challenges",
        sa.Column("identity", sa.LargeBinary(), primary_key=True),
        sa.Column("purpose", sa.String(8), primary_key=True),
        sa.Column("digest", sa.LargeBinary(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE")),
        sa.CheckConstraint("purpose IN ('register','reset')", name="ck_challenge_purpose"),
    )
    op.create_index("ix_email_challenges_expiry", "email_challenges", ["expires_at"])


def downgrade() -> None:
    op.drop_table("email_challenges")
    op.drop_table("verified_emails")
