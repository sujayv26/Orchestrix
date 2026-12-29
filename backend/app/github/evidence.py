"""Request-local proof of provider access and transactional checks of the binding."""

from dataclasses import dataclass
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import ColumnElement, false, select
from sqlalchemy.orm import Session

from app.core.config import RepositoryGrant
from app.evidence.schemas import GitHubSource
from app.github.models import Connection, RevisionData, Snapshot
from app.proposal_models import Document, DocumentVersion

if TYPE_CHECKING:
    from app.github.service import Integration


@dataclass(frozen=True)
class Permit:
    integration: "Integration"
    grant: RepositoryGrant
    actor: UUID
    generation: UUID


def issue_scope(db: Session, project_id: UUID) -> ColumnElement[bool]:
    """Correlate with the source query before ranking, limiting or validating pins."""
    permit = db.info.get("github_permit")
    if not isinstance(permit, Permit):
        return false()
    grant = permit.grant
    if (
        not permit.integration.provider
        or permit.integration.grants.get(project_id) != grant
        or permit.actor not in grant.user_ids
    ):
        return false()
    return (
        select(Snapshot.id)
        .join(Connection, Connection.project_id == Snapshot.project_id)
        .join(RevisionData, RevisionData.project_id == Snapshot.project_id)
        .where(
            Connection.project_id == project_id,
            Connection.workspace_id == grant.workspace_id,
            Connection.connection_id == permit.generation,
            Connection.repository_id == grant.repository_id,
            Connection.repository == grant.repository,
            Snapshot.repository_id == grant.repository_id,
            Snapshot.id == Document.id,
            Document.project_id == project_id,
            Document.workspace_id == grant.workspace_id,
            Document.source_type == "github_issue",
            DocumentVersion.project_id == project_id,
            DocumentVersion.document_id == Document.id,
            RevisionData.version_id == DocumentVersion.id,
        )
        .correlate(Document, DocumentVersion)
        .exists()
    )


def provenance(db: Session, project_id: UUID, ids: set[UUID]) -> dict[UUID, GitHubSource]:
    if not ids:
        return {}
    rows = db.execute(
        select(DocumentVersion.id, Snapshot, RevisionData.payload, Connection.repository)
        .select_from(DocumentVersion)
        .join(Document, Document.id == DocumentVersion.document_id)
        .join(Snapshot, Snapshot.id == Document.id)
        .join(RevisionData, RevisionData.version_id == DocumentVersion.id)
        .join(Connection, Connection.project_id == Snapshot.project_id)
        .where(DocumentVersion.id.in_(ids), issue_scope(db, project_id))
    )
    return {
        key: GitHubSource.model_validate(
            dict(
                repository=repo,
                repository_id=str(issue.repository_id),
                number=str(issue.number),
                external_id=str(issue.external_id),
                title=payload["title"],
                state=payload["state"],
                updated_at=payload["updated_at"],
                source_url=f"https://github.com/{repo}/issues/{issue.number}",
            )
        )
        for key, issue, payload, repo in rows
    }


def restricted(db: Session, project_id: UUID, ids: set[UUID]) -> set[UUID]:
    if not ids:
        return set()
    return set(
        db.scalars(
            select(DocumentVersion.id)
            .join(Document, Document.id == DocumentVersion.document_id)
            .where(
                DocumentVersion.id.in_(ids),
                Document.source_type == "github_issue",
                ~issue_scope(db, project_id),
            )
        )
    )
