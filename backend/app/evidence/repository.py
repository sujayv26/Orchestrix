"""Scoped queries for note metadata and immutable versions."""

from sqlalchemy import Select, select
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnElement

from app.models import Project
from app.plans.repository import keyset_page
from app.plans.schemas import ListQuery
from app.proposal_models import Document, DocumentVersion


def note_scope(project: Project) -> tuple[ColumnElement[bool], ...]:
    return (
        Document.project_id == project.id,
        Document.workspace_id == project.workspace_id,
        Document.source_type == "manual_note",
    )


def active_notes(project: Project) -> Select[tuple[Document]]:
    return select(Document).where(*note_scope(project), Document.archived_at.is_(None))


def current_versions() -> ColumnElement[int]:
    return (
        select(DocumentVersion.version)
        .where(
            DocumentVersion.project_id == Document.project_id,
            DocumentVersion.document_id == Document.id,
        )
        .order_by(DocumentVersion.version.desc())
        .limit(1)
        .correlate(Document)
        .scalar_subquery()
    )


def list_notes(
    db: Session, project: Project, query: ListQuery
) -> tuple[list[Document], str | None]:
    return keyset_page(
        db,
        active_notes(project),
        Document.created_at,
        Document.id,
        query,
        f"notes:{project.id}",
        descending=True,
    )


def versions_for(document: Document) -> Select[tuple[DocumentVersion]]:
    return select(DocumentVersion).where(
        DocumentVersion.project_id == document.project_id,
        DocumentVersion.document_id == document.id,
    )


def identical_note(
    db: Session, project: Project, title: str, digest: str, content: str
) -> tuple[Document, DocumentVersion] | None:
    return (
        db.execute(
            select(Document, DocumentVersion)
            .join(DocumentVersion, DocumentVersion.document_id == Document.id)
            .where(
                *note_scope(project),
                Document.archived_at.is_(None),
                Document.title == title,
                DocumentVersion.project_id == project.id,
                DocumentVersion.version == current_versions(),
                DocumentVersion.content_hash == digest,
                DocumentVersion.content == content,
            )
            .order_by(Document.created_at, Document.id)
            .limit(1)
        )
        .tuples()
        .first()
    )
