"""Bound daily workflow usage and index timestamped activity facts."""

import sqlalchemy as sa
from alembic import op

revision = "20270101_0013"
down_revision = "20270101_0012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "product_activity",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("actor", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("space", sa.Uuid(), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("kind", sa.String(32), nullable=False),
        sa.Column("outcome", sa.String(20), nullable=False),
        sa.Column("duration_ms", sa.BigInteger(), nullable=False),
        sa.Column("tokens", sa.BigInteger(), nullable=False),
        sa.Column("micro_usd", sa.BigInteger(), nullable=False),
    )
    for suffix, keys in (("time", ["at"]), ("actor", ["actor", "at"]), ("space", ["space", "at"])):
        op.create_index("ix_activity_" + suffix, "product_activity", keys)


def downgrade() -> None:
    op.drop_table("product_activity")
