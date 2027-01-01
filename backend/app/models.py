"""Foundational SQLAlchemy mappings and PostgreSQL constraints."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    LargeBinary,
    MetaData,
    String,
    Text,
    UniqueConstraint,
    false,
    func,
    text,
    true,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    """Declarative model registry used by Alembic."""

    metadata = MetaData(naming_convention={"pk": "pk_%(table_name)s"})


class EntityTimestamps:
    """Database-generated creation times and ORM-managed update times."""

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class User(EntityTimestamps, Base):
    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("email", name="uq_users_email"),
        UniqueConstraint("auth_provider", "external_subject", name="uq_users_external_identity"),
        CheckConstraint(
            "email <> '' AND email = lower(btrim(email))", name="ck_users_email_normalized"
        ),
        CheckConstraint(
            "password_hash IS NULL OR starts_with(password_hash, '$argon2id$')",
            name="ck_users_argon2id_hash",
        ),
        CheckConstraint(
            "(auth_provider IS NULL AND external_subject IS NULL) OR "
            "(auth_provider IS NOT NULL AND external_subject IS NOT NULL "
            "AND btrim(auth_provider) <> '' AND btrim(external_subject) <> '')",
            name="ck_users_external_identity_pair",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=func.gen_random_uuid())
    full_name: Mapped[str] = mapped_column(String(150))
    email: Mapped[str] = mapped_column(String(255))
    password_hash: Mapped[str | None] = mapped_column(Text)
    auth_provider: Mapped[str | None] = mapped_column(String(50))
    external_subject: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(server_default=true())


class VerifiedEmail(Base):
    __tablename__ = "verified_emails"
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    email: Mapped[str] = mapped_column(String(254))
    verified_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class EmailChallenge(Base):
    __tablename__ = "email_challenges"
    __table_args__ = (
        CheckConstraint("purpose IN ('register','reset')", name="ck_challenge_purpose"),
        Index("ix_email_challenges_expiry", "expires_at"),
    )
    identity: Mapped[bytes] = mapped_column(LargeBinary, primary_key=True)
    purpose: Mapped[str] = mapped_column(String(8), primary_key=True)
    digest: Mapped[bytes] = mapped_column(LargeBinary)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    user_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))


class AuthSession(Base):
    __tablename__ = "auth_sessions"
    __table_args__ = (
        UniqueConstraint("token_digest", name="uq_auth_sessions_token_digest"),
        CheckConstraint("octet_length(token_digest) = 32", name="ck_auth_sessions_digest_size"),
        CheckConstraint(
            "created_at <= last_seen_at AND last_seen_at <= expires_at AND created_at < expires_at",
            name="ck_auth_sessions_times",
        ),
        CheckConstraint(
            "(revoked_at IS NULL AND revocation_reason IS NULL) OR "
            "(revoked_at IS NOT NULL AND revoked_at >= created_at "
            "AND revocation_reason IS NOT NULL "
            "AND revocation_reason IN ('logout', 'rotation', 'inactive'))",
            name="ck_auth_sessions_revocation",
        ),
        Index("ix_auth_sessions_user_id", "user_id"),
        Index("ix_auth_sessions_expires_at", "expires_at"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=func.gen_random_uuid())
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", name="fk_auth_sessions_user", ondelete="RESTRICT")
    )
    token_digest: Mapped[bytes] = mapped_column(LargeBinary)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revocation_reason: Mapped[str | None] = mapped_column(String(20))


class Workspace(EntityTimestamps, Base):
    __tablename__ = "workspaces"

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=func.gen_random_uuid())
    name: Mapped[str] = mapped_column(String(150))
    description: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", name="fk_workspaces_created_by_users", ondelete="RESTRICT")
    )
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Membership(Base):
    __tablename__ = "memberships"
    __table_args__ = (
        CheckConstraint("role IN ('manager', 'contributor', 'viewer')", name="ck_memberships_role"),
        CheckConstraint(
            "NOT is_workspace_admin OR (role = 'manager' AND revoked_at IS NULL)",
            name="ck_memberships_active_admin",
        ),
        Index("ix_memberships_user_workspace", "user_id", "workspace_id"),
    )

    workspace_id: Mapped[UUID] = mapped_column(
        ForeignKey("workspaces.id", name="fk_memberships_workspace", ondelete="RESTRICT"),
        primary_key=True,
    )
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", name="fk_memberships_user", ondelete="RESTRICT"), primary_key=True
    )
    role: Mapped[str] = mapped_column(String(30))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_workspace_admin: Mapped[bool] = mapped_column(server_default=false())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Project(EntityTimestamps, Base):
    __tablename__ = "projects"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_projects_workspace_id"),
        CheckConstraint(
            "status IN ('planned', 'active', 'on_hold', 'completed', 'archived')",
            name="ck_projects_status",
        ),
        CheckConstraint("version > 0", name="ck_projects_positive_version"),
        CheckConstraint(
            "(status = 'archived') = (archived_at IS NOT NULL)", name="ck_projects_archive_state"
        ),
        Index("ix_projects_workspace_status", "workspace_id", "status"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=func.gen_random_uuid())
    workspace_id: Mapped[UUID] = mapped_column(
        ForeignKey("workspaces.id", name="fk_projects_workspace", ondelete="RESTRICT")
    )
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(30))
    version: Mapped[int] = mapped_column(BigInteger, server_default=text("1"))
    created_by: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", name="fk_projects_created_by_users", ondelete="RESTRICT")
    )
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    tasks: Mapped[list["Task"]] = relationship(back_populates="project", passive_deletes="all")


class Task(EntityTimestamps, Base):
    __tablename__ = "tasks"
    __table_args__ = (
        UniqueConstraint("project_id", "id", name="uq_tasks_project_id"),
        ForeignKeyConstraint(
            ["workspace_id", "project_id"],
            ["projects.workspace_id", "projects.id"],
            name="fk_tasks_workspace_project",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "assigned_to"],
            ["memberships.workspace_id", "memberships.user_id"],
            name="fk_tasks_workspace_assignee",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "status IN ('todo', 'in_progress', 'blocked', 'completed', 'cancelled')",
            name="ck_tasks_status",
        ),
        CheckConstraint(
            "priority IN ('low', 'medium', 'high', 'critical')", name="ck_tasks_priority"
        ),
        CheckConstraint("duration_minutes > 0", name="ck_tasks_positive_duration"),
        Index("ix_tasks_project_status", "project_id", "status"),
        Index("ix_tasks_project_assignee", "project_id", "assigned_to"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=func.gen_random_uuid())
    workspace_id: Mapped[UUID]
    project_id: Mapped[UUID]
    title: Mapped[str] = mapped_column(String(250))
    description: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(30))
    priority: Mapped[str] = mapped_column(String(20))
    assigned_to: Mapped[UUID | None]
    start_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    duration_minutes: Mapped[int | None]
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", name="fk_tasks_created_by_users", ondelete="RESTRICT")
    )
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    project: Mapped[Project] = relationship(back_populates="tasks")


class TaskDependency(Base):
    """A directed edge from a prerequisite to a dependent in one project."""

    __tablename__ = "task_dependencies"
    __table_args__ = (
        ForeignKeyConstraint(
            ["project_id", "prerequisite_task_id"],
            ["tasks.project_id", "tasks.id"],
            name="fk_task_dependencies_prerequisite",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["project_id", "dependent_task_id"],
            ["tasks.project_id", "tasks.id"],
            name="fk_task_dependencies_dependent",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "project_id",
            "prerequisite_task_id",
            "dependent_task_id",
            name="uq_task_dependencies_edge",
        ),
        CheckConstraint(
            "prerequisite_task_id <> dependent_task_id", name="ck_task_dependencies_distinct_tasks"
        ),
        Index("ix_task_dependencies_project_dependent", "project_id", "dependent_task_id"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=func.gen_random_uuid())
    project_id: Mapped[UUID] = mapped_column(
        ForeignKey("projects.id", name="fk_task_dependencies_project", ondelete="RESTRICT")
    )
    prerequisite_task_id: Mapped[UUID]
    dependent_task_id: Mapped[UUID]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Invitation(Base):
    __tablename__ = "workspace_invitations"
    __table_args__ = (
        UniqueConstraint("workspace_id", "recipient", name="uq_invite_recipient"),
        Index("ix_invitation_recipient", "recipient", "expires_at"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=func.gen_random_uuid())
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id"))
    sender: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    recipient: Mapped[bytes] = mapped_column(LargeBinary)
    role: Mapped[str] = mapped_column(String(30))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Activity(Base):
    """An idempotent activity fact. Never persist input, email or model output here."""

    __tablename__ = "product_activity"
    project_id: Mapped[UUID | None] = mapped_column(ForeignKey("projects.id"))
    measurements: Mapped[dict[str, object] | None] = mapped_column(JSONB(none_as_null=True))
    __table_args__ = (
        Index("ix_activity_time", "at"),
        Index("ix_activity_actor", "actor", "at"),
        Index("ix_activity_space", "space", "at"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True)
    actor: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    space: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id"))
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    kind: Mapped[str] = mapped_column(String(32))
    outcome: Mapped[str] = mapped_column(String(20))
    duration_ms: Mapped[int] = mapped_column(BigInteger, default=0)
    tokens: Mapped[int] = mapped_column(BigInteger, default=0)
    micro_usd: Mapped[int] = mapped_column(BigInteger, default=0)


class SampleProject(Base):
    __tablename__ = "sample_projects"
    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id"), primary_key=True)
