"""Persist project-scoped directed task dependencies."""

import sqlalchemy as sa
from alembic import op

revision = "20261221_0004"
down_revision = "20261220_0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "task_dependencies",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("prerequisite_task_id", sa.Uuid(), nullable=False),
        sa.Column("dependent_task_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_task_dependencies"),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["projects.id"],
            name="fk_task_dependencies_project",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["project_id", "prerequisite_task_id"],
            ["tasks.project_id", "tasks.id"],
            name="fk_task_dependencies_prerequisite",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["project_id", "dependent_task_id"],
            ["tasks.project_id", "tasks.id"],
            name="fk_task_dependencies_dependent",
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint(
            "project_id",
            "prerequisite_task_id",
            "dependent_task_id",
            name="uq_task_dependencies_edge",
        ),
        sa.CheckConstraint(
            "prerequisite_task_id <> dependent_task_id", name="ck_task_dependencies_distinct_tasks"
        ),
    )
    op.create_index(
        "ix_task_dependencies_project_dependent",
        "task_dependencies",
        ["project_id", "dependent_task_id"],
    )


def downgrade() -> None:
    op.drop_table("task_dependencies")
