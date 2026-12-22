"""Durable reservations and replay results for planning calls."""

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
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models import Base


class PlanningAttempt(Base):
    __tablename__ = "planning_attempts"
    __table_args__ = (
        ForeignKeyConstraint(
            ["project_id", "source_version_id"],
            ["document_versions.project_id", "document_versions.id"],
            name="fk_planning_attempt_source",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "operation IN ('plan', 'blocker', 'retry_plan', 'retry_blocker')",
            name="ck_planning_attempt_operation",
        ),
        CheckConstraint("base_version > 0", name="ck_planning_attempt_base_version"),
        Index("ix_planning_attempt_source", "project_id", "source_version_id", "expires_at"),
    )

    project_id: Mapped[UUID] = mapped_column(primary_key=True)
    actor_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", name="fk_planning_attempt_actor", ondelete="RESTRICT"),
        primary_key=True,
    )
    operation: Mapped[str] = mapped_column(String(20), primary_key=True)
    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    fingerprint: Mapped[str] = mapped_column(String(64))
    source_version_id: Mapped[UUID]
    base_version: Mapped[int] = mapped_column(BigInteger)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    options: Mapped[dict[str, object]] = mapped_column(JSONB)
    outcome: Mapped[dict[str, object] | None] = mapped_column(JSONB(none_as_null=True))
