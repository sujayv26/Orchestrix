"""Add private invitations without touching existing memberships."""

import sqlalchemy as sa
from alembic import op

revision = "20270101_0012"
down_revision = "20261231_0011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "workspace_invitations",
        sa.Column("id", sa.Uuid(), primary_key=True, server_default=sa.func.gen_random_uuid()),
        sa.Column("workspace_id", sa.Uuid(), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("sender", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("recipient", sa.LargeBinary(), nullable=False),
        sa.Column("role", sa.String(30), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "recipient", name="uq_invite_recipient"),
    )
    op.create_index("ix_invitation_recipient", "workspace_invitations", ["recipient", "expires_at"])


def downgrade() -> None:
    op.drop_table("workspace_invitations")
