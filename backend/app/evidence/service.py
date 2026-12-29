"""Authorize project notes and serialize evidence edits with human review."""

from datetime import UTC, datetime
from hashlib import sha256
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, load_only

from app.api.errors import APIError
from app.evidence import repository
from app.evidence.schemas import NoteCreate, NoteUpdate, NoteView, VersionSummary, VersionView
from app.github.evidence import provenance
from app.models import Project
from app.plans.repository import keyset_page
from app.plans.schemas import ListQuery, PageMeta, PlanPage
from app.plans.service import authorized_project
from app.proposal_models import Document, DocumentVersion
from app.proposals.repository import latest_versions
from app.workspaces import CONTRIBUTOR_ROLES, MANAGER_ROLES, WorkspaceChange


def _editable_project(
    db: Session, project_id: UUID, actor: WorkspaceChange, *, archive: bool = False
) -> Project:
    project = authorized_project(
        db,
        project_id,
        actor.actor_id,
        roles=MANAGER_ROLES if archive else CONTRIBUTOR_ROLES,
        lock=True,
        include_archived=True,
    )
    if project.archived_at is not None:
        raise APIError(409, "PROJECT_ARCHIVED")
    return project


def _note(db: Session, project: Project, document_id: UUID, *, archived: bool = False) -> Document:
    query = (
        select(Document).where(*repository.note_scope(project))
        if archived
        else repository.active_notes(project)
    )
    document = db.scalar(query.where(Document.id == document_id))
    if document is None:
        raise APIError(404, "RESOURCE_NOT_FOUND")
    return document


def _view(document: Document, version: DocumentVersion) -> NoteView:
    return NoteView(
        id=document.id,
        project_id=document.project_id,
        title=document.title,
        created_by=document.created_by,
        created_at=document.created_at,
        updated_at=version.created_at,
        archived_at=document.archived_at,
        current=VersionSummary.model_validate(version),
    )


def _audit(
    db: Session,
    project: Project,
    actor: WorkspaceChange,
    action: str,
    document: Document,
    *,
    version: DocumentVersion | None = None,
) -> None:
    actor.audit(
        db,
        project.workspace_id,
        action,
        document.id,
        {
            "project_version_before": project.version,
            "project_version_after": project.version,
            "after": {"version": version.version, "version_id": str(version.id)}
            if version
            else None,
        },
        project_id=project.id,
    )


def _append(
    db: Session, document: Document, actor: WorkspaceChange, number: int, content: str, digest: str
) -> DocumentVersion:
    version = DocumentVersion(
        document_id=document.id,
        project_id=document.project_id,
        version=number,
        content=content,
        content_hash=digest,
        created_by=actor.actor_id,
        created_at=func.clock_timestamp(),
    )
    db.add(version)
    db.flush()
    return version


def create_note(
    db: Session, project_id: UUID, actor: WorkspaceChange, data: NoteCreate
) -> tuple[NoteView, bool]:
    with db.begin():
        project = _editable_project(db, project_id, actor)
        digest = sha256(data.content.encode()).hexdigest()
        duplicate = repository.identical_note(db, project, data.title, digest, data.content)
        if duplicate is not None:
            return _view(*duplicate), False
        document = Document(
            project_id=project.id,
            workspace_id=project.workspace_id,
            title=data.title,
            source_type=data.source_type,
            created_by=actor.actor_id,
        )
        db.add(document)
        db.flush()
        version = _append(db, document, actor, 1, data.content, digest)
        _audit(db, project, actor, "document.created", document, version=version)
        return _view(document, version), True


def append_version(
    db: Session, project_id: UUID, document_id: UUID, actor: WorkspaceChange, data: NoteUpdate
) -> tuple[VersionView, bool]:
    with db.begin():
        project = _editable_project(db, project_id, actor)
        document = _note(db, project, document_id)
        current = latest_versions(db, project.id, {document.id})[document.id]
        if current.content == data.content:
            return VersionView.model_validate(current), False
        if current.version != data.expected_version:
            raise APIError(
                409, "DOCUMENT_VERSION_CONFLICT", details={"current_version": current.version}
            )
        if current.version == 2_147_483_647:
            raise APIError(409, "DOCUMENT_VERSION_LIMIT")
        version = _append(
            db,
            document,
            actor,
            current.version + 1,
            data.content,
            sha256(data.content.encode()).hexdigest(),
        )
        _audit(db, project, actor, "document.version_created", document, version=version)
        return VersionView.model_validate(version), True


def archive_note(db: Session, project_id: UUID, document_id: UUID, actor: WorkspaceChange) -> None:
    with db.begin():
        project = _editable_project(db, project_id, actor, archive=True)
        document = _note(db, project, document_id, archived=True)
        if document.archived_at is None:
            document.archived_at = datetime.now(UTC)
            _audit(db, project, actor, "document.archived", document)


def list_notes(db: Session, project_id: UUID, actor: UUID, query: ListQuery) -> PlanPage[NoteView]:
    with db.begin():
        db.connection(execution_options={"isolation_level": "REPEATABLE READ"})
        project = authorized_project(db, project_id, actor, include_archived=True)
        documents, cursor = repository.list_notes(db, project, query)
        versions = latest_versions(db, project.id, {document.id for document in documents})
        return PlanPage(
            data=[
                _view(document, versions[document.id])
                for document in documents
                if document.id in versions
            ],
            meta=PageMeta(next_cursor=cursor),
        )


def get_note(db: Session, project_id: UUID, document_id: UUID, actor: UUID) -> NoteView:
    with db.begin():
        db.connection(execution_options={"isolation_level": "REPEATABLE READ"})
        project = authorized_project(db, project_id, actor, include_archived=True)
        document = _note(db, project, document_id)
        version = latest_versions(db, project.id, {document.id}).get(document.id)
        if version is None:
            raise APIError(404, "RESOURCE_NOT_FOUND")
        return _view(document, version)


def list_versions(
    db: Session, project_id: UUID, document_id: UUID, actor: UUID, query: ListQuery
) -> PlanPage[VersionSummary]:
    with db.begin():
        db.connection(execution_options={"isolation_level": "REPEATABLE READ"})
        project = authorized_project(db, project_id, actor, include_archived=True)
        document = _note(db, project, document_id)
        statement = repository.versions_for(document).options(
            load_only(
                DocumentVersion.id,
                DocumentVersion.document_id,
                DocumentVersion.project_id,
                DocumentVersion.version,
                DocumentVersion.created_by,
                DocumentVersion.created_at,
            )
        )
        versions, cursor = keyset_page(
            db,
            statement,
            DocumentVersion.created_at,
            DocumentVersion.id,
            query,
            f"note-versions:{project.id}:{document.id}",
            descending=True,
        )
        return PlanPage(
            data=[VersionSummary.model_validate(row) for row in versions],
            meta=PageMeta(next_cursor=cursor),
        )


def get_version(
    db: Session, project_id: UUID, document_id: UUID, version_id: UUID, actor: UUID
) -> VersionView:
    with db.begin():
        db.connection(execution_options={"isolation_level": "REPEATABLE READ"})
        project = authorized_project(db, project_id, actor, include_archived=True)
        github = provenance(db, project.id, {version_id}).get(version_id)
        if github:
            version = db.scalar(
                select(DocumentVersion)
                .join(Document, Document.id == DocumentVersion.document_id)
                .where(
                    DocumentVersion.id == version_id,
                    DocumentVersion.document_id == document_id,
                    Document.archived_at.is_(None),
                )
            )
            if version is None:
                raise APIError(404, "RESOURCE_NOT_FOUND")
            return VersionView.model_validate(version).model_copy(update={"github": github})
        document = _note(db, project, document_id)
        version = db.scalar(
            repository.versions_for(document).where(DocumentVersion.id == version_id)
        )
        if version is None:
            raise APIError(404, "RESOURCE_NOT_FOUND")
        return VersionView.model_validate(version)
