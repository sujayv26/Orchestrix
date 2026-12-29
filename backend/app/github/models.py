"""The issue row is a current projection. Document versions keep immutable source history."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models import Base


class Connection(Base):
    __tablename__ = "github_connections"
    __table_args__ = (
        ForeignKeyConstraint(
            ["workspace_id", "project_id"],
            ["projects.workspace_id", "projects.id"],
            name="fk_github_project",
        ),
        UniqueConstraint("repository_id", name="uq_github_repository"),
        UniqueConstraint("project_id", "repository_id", name="uq_github_scope"),
        CheckConstraint("repository_id > 0", name="ck_github_repository"),
    )
    project_id: Mapped[UUID] = mapped_column(primary_key=True)
    workspace_id: Mapped[UUID]
    repository_id: Mapped[int] = mapped_column(BigInteger)
    repository: Mapped[str] = mapped_column(String(140))
    # A new generation on reconnect invalidates in-flight imports and stale disconnects.
    connection_id: Mapped[UUID | None]
    connected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Snapshot(Base):
    __tablename__ = "github_issues"
    __table_args__ = (
        ForeignKeyConstraint(
            ["project_id", "repository_id"],
            ["github_connections.project_id", "github_connections.repository_id"],
            name="fk_github_issue_connection",
        ),
        UniqueConstraint("repository_id", "external_id", name="uq_github_issue"),
        UniqueConstraint("repository_id", "number", name="uq_github_number"),
        CheckConstraint(
            "number > 0 AND external_id > 0 AND state IN ('open','closed') "
            "AND updated_at >= created_at",
            name="ck_github_issue",
        ),
        Index("ix_github_issue_page", "project_id", "imported_at", "id"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=func.gen_random_uuid())
    project_id: Mapped[UUID]
    repository_id: Mapped[int] = mapped_column(BigInteger)
    external_id: Mapped[int] = mapped_column(BigInteger)
    number: Mapped[int] = mapped_column(BigInteger)
    title: Mapped[str] = mapped_column(String(512))
    body: Mapped[str | None] = mapped_column(String(65536))
    state: Mapped[str] = mapped_column(String(6))
    labels: Mapped[list[str]] = mapped_column(JSONB)
    assignees: Mapped[list[str]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    imported_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class RevisionData(Base):
    __tablename__ = "github_revisions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["project_id", "version_id"],
            ["document_versions.project_id", "document_versions.id"],
            name="fk_github_version",
        ),
    )
    version_id: Mapped[UUID] = mapped_column(primary_key=True)
    project_id: Mapped[UUID]
    payload: Mapped[dict[str, object]] = mapped_column(JSONB)


class SyncRun(Base):
    __tablename__ = "github_sync_runs"
    __table_args__ = (
        UniqueConstraint("project_id", "actor_id", "request_id", name="uq_sync_request"),
        CheckConstraint(
            "scanned BETWEEN 0 AND 50 AND imported >= 0 AND updated >= 0 "
            "AND unchanged >= 0 AND imported + updated + unchanged <= scanned "
            "AND next_page BETWEEN 1 AND 1000",
            name="ck_sync_counts",
        ),
        Index("ix_sync_history", "project_id", "id"),
    )
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    project_id: Mapped[UUID] = mapped_column(ForeignKey("github_connections.project_id"))
    actor_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    connection_id: Mapped[UUID]
    request_id: Mapped[UUID]
    synced_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.clock_timestamp()
    )
    scanned: Mapped[int]
    imported: Mapped[int]
    updated: Mapped[int]
    unchanged: Mapped[int]
    since: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    next_page: Mapped[int]
    has_more: Mapped[bool]


class Receipt(Base):
    __tablename__ = "github_imports"
    project_id: Mapped[UUID] = mapped_column(
        ForeignKey("github_connections.project_id", name="fk_github_import_project"),
        primary_key=True,
    )
    actor_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", name="fk_github_actor"), primary_key=True
    )
    request_id: Mapped[UUID] = mapped_column(primary_key=True)
    connection_id: Mapped[UUID]
    page: Mapped[int]
    scanned: Mapped[int]
    imported: Mapped[int]
    skipped: Mapped[int]
    next_page: Mapped[int | None]
    imported_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
