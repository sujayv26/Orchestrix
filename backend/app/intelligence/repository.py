"""Aggregate only rows visible to the authorized caller in the current snapshot."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.github.evidence import Permit
from app.github.models import Connection, Snapshot
from app.github.repository import latest_run
from app.intelligence.schemas import Activity, IssueSummary
from app.models import Project
from app.plans.audit import PROJECT_ACTIONS
from app.proposal_models import Document, Proposal
from app.proposals.schemas import ProposalState
from app.workspace_models import WorkspaceAuditEvent
from app.workspaces import Role


def activity(db: Session, project: Project, start: datetime, end: datetime) -> list[Activity]:
    event = WorkspaceAuditEvent
    rows = db.execute(
        select(event.action, func.count(), func.max(event.created_at))
        .where(
            event.project_id == project.id,
            event.workspace_id == project.workspace_id,
            event.action.in_(PROJECT_ACTIONS),
            event.created_at.between(start, end),
        )
        .group_by(event.action)
        .order_by(func.max(event.created_at).desc(), event.action)
    )
    return [Activity(action=action, count=count, latest=latest) for action, count, latest in rows]


def reviews(db: Session, project: Project, actor: UUID, role: str) -> int | None:
    if role == Role.VIEWER:
        return None
    query = (
        select(func.count())
        .select_from(Proposal)
        .where(
            Proposal.project_id == project.id,
            Proposal.state == ProposalState.IN_REVIEW,
            Proposal.base_version == project.version,
        )
    )
    if role != Role.MANAGER:
        query = query.where(
            (Proposal.created_by == actor) | Proposal.entered_review_at.is_not(None)
        )
    return db.scalar(query) or 0


def notes(db: Session, project: Project) -> int:
    return (
        db.scalar(
            select(func.count())
            .select_from(Document)
            .where(
                Document.workspace_id == project.workspace_id,
                Document.project_id == project.id,
                Document.source_type == "manual_note",
                Document.archived_at.is_(None),
            )
        )
        or 0
    )


def issues(db: Session, project: Project, actor: UUID) -> IssueSummary | None:
    permit = db.info.get("github_permit")
    if not isinstance(permit, Permit) or permit.actor != actor:
        return None
    grant = permit.grant
    binding = db.get(Connection, project.id)
    if (
        binding is None
        or binding.connection_id != permit.generation
        or binding.workspace_id != project.workspace_id
        or grant.workspace_id != project.workspace_id
        or grant.repository_id != binding.repository_id
        or grant.repository != binding.repository
        or not permit.integration.provider
        or permit.integration.grants.get(project.id) != grant
        or actor not in grant.user_ids
    ):
        return None
    counts = {
        state: count
        for state, count in db.execute(
            select(Snapshot.state, func.count())
            .where(Snapshot.project_id == project.id, Snapshot.repository_id == grant.repository_id)
            .group_by(Snapshot.state)
        )
    }
    run = latest_run(db, project.id, permit.generation)
    return IssueSummary(
        open=counts.get("open", 0),
        closed=counts.get("closed", 0),
        synced_at=run.synced_at if run else None,
        has_more=bool(run and run.has_more),
    )
