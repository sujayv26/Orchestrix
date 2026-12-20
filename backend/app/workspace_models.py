"""Storage for restricted workspace administration audit records."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, ForeignKeyConstraint, Index, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models import Base


class WorkspaceAuditEvent(Base):
    """Append-only history for workspace administration and its task side effects."""

    __tablename__ = "workspace_audit_events"
    __table_args__ = (
        ForeignKeyConstraint(
            ["workspace_id", "project_id"],
            ["projects.workspace_id", "projects.id"],
            name="fk_workspace_audit_scoped_project",
            ondelete="RESTRICT",
        ),
        Index("ix_workspace_audit_workspace_created", "workspace_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=func.gen_random_uuid())
    workspace_id: Mapped[UUID] = mapped_column(
        ForeignKey("workspaces.id", name="fk_workspace_audit_workspace", ondelete="RESTRICT")
    )
    project_id: Mapped[UUID | None]
    actor_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", name="fk_workspace_audit_actor", ondelete="RESTRICT")
    )
    action: Mapped[str] = mapped_column(String(50))
    entity_id: Mapped[UUID]
    correlation_id: Mapped[UUID]
    details: Mapped[dict[str, object]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
