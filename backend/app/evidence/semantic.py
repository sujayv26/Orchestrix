"""Authorize optional retrieval and publish immutable version embeddings."""

from collections.abc import Collection
from uuid import UUID

from fastapi import Request
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.api.errors import APIError
from app.evidence import semantic_store
from app.evidence.embeddings import Embeddings, EmbeddingUnavailable
from app.evidence.repository import current_versions, note_scope
from app.evidence.schemas import (
    MAX_NOTE_LENGTH,
    EvidenceCapabilities,
    EvidenceMatch,
    EvidenceMode,
    IndexResult,
)
from app.evidence.search import find_matches, parse_identifier
from app.models import Project
from app.plans.service import authorized_project
from app.proposal_models import Document, DocumentVersion
from app.workspaces import CONTRIBUTOR_ROLES, READ_ROLES, Role, require_workspace

_OPTIONAL_SQL_FAILURES = {"42P01", "42703", "42704", "42883", "42501", "57014"}
_MIN_SIMILARITY = 0.60
_HYBRID_DEPTH = 20
_RRF_CONSTANT = 60


def request_embeddings(request: Request) -> Embeddings | None:
    runtime: Embeddings | None = request.app.state.evidence_embeddings
    return runtime


def _optional_database_error(error: DBAPIError) -> bool:
    return str(getattr(error.orig, "sqlstate", "")) in _OPTIONAL_SQL_FAILURES


def capabilities(
    db: Session, project_id: UUID, actor: UUID, runtime: Embeddings | None
) -> EvidenceCapabilities:
    """Report configured project retrieval and indexing without calling an embedding model."""
    try:
        with db.begin():
            project = authorized_project(db, project_id, actor, include_archived=True)
            if runtime is None or not semantic_store.provisioned(db):
                return EvidenceCapabilities(modes=["keyword"], indexing=False)
            access = require_workspace(db, project.workspace_id, actor)
            return EvidenceCapabilities(
                modes=["keyword", "semantic", "hybrid"],
                indexing=(
                    project.archived_at is None and access.membership.role in CONTRIBUTOR_ROLES
                ),
            )
    except DBAPIError as error:
        if not _optional_database_error(error):
            raise
        return EvidenceCapabilities(modes=["keyword"], indexing=False)


def _current_index_source(
    db: Session, project: Project, document_id: UUID, version_id: UUID
) -> DocumentVersion:
    current = db.scalar(
        select(DocumentVersion)
        .join(Document, Document.id == DocumentVersion.document_id)
        .where(
            *note_scope(project),
            Document.id == document_id,
            Document.archived_at.is_(None),
            DocumentVersion.project_id == project.id,
            DocumentVersion.version == current_versions(),
        )
    )
    if current is None:
        raise APIError(404, "RESOURCE_NOT_FOUND")
    if current.id != version_id:
        raise APIError(
            409, "DOCUMENT_VERSION_CONFLICT", details={"current_version": current.version}
        )
    if not current.content.strip() or len(current.content) > MAX_NOTE_LENGTH:
        raise APIError(422, "DOCUMENT_NOT_INDEXABLE")
    return current


def index_version(
    db: Session,
    actor: UUID,
    project_id: UUID,
    document_id: UUID,
    version_id: UUID,
    runtime: Embeddings | None,
) -> IndexResult:
    """Read, compute without a DB transaction, then reauthorize and publish atomically."""
    try:
        with db.begin():
            project = authorized_project(db, project_id, actor, roles=CONTRIBUTOR_ROLES)
            source = _current_index_source(db, project, document_id, version_id)
            if runtime is None or not semantic_store.provisioned(db):
                raise EmbeddingUnavailable()
            model = runtime.provider.model
            count = semantic_store.chunk_count(db, project.id, version_id, model)
            if count:
                return IndexResult(document_version_id=version_id, chunks=count, created=False)
            original = source.content

        chunks = runtime.passages(original)

        with db.begin():
            project = authorized_project(db, project_id, actor, roles=CONTRIBUTOR_ROLES, lock=True)
            current = _current_index_source(db, project, document_id, version_id)
            if current.content != original:
                raise APIError(
                    409, "DOCUMENT_VERSION_CONFLICT", details={"current_version": current.version}
                )
            count = semantic_store.chunk_count(db, project.id, version_id, model)
            if count:
                return IndexResult(document_version_id=version_id, chunks=count, created=False)
            semantic_store.write_chunks(db, project.id, version_id, model, chunks)
            return IndexResult(document_version_id=version_id, chunks=len(chunks), created=True)
    except (EmbeddingUnavailable, ImportError):
        raise APIError(503, "SEMANTIC_RETRIEVAL_UNAVAILABLE") from None
    except DBAPIError as error:
        if not _optional_database_error(error):
            raise
        raise APIError(503, "SEMANTIC_RETRIEVAL_UNAVAILABLE") from None


def fuse_matches(
    keyword: list[EvidenceMatch],
    semantic: list[EvidenceMatch],
    limit: int,
) -> list[EvidenceMatch]:
    """Combine independent ranks and prefer the keyword excerpt on shared versions."""
    scores: dict[UUID, float] = {}
    references: dict[UUID, EvidenceMatch] = {}
    keyword_rank = {hit.document_version_id: rank for rank, hit in enumerate(keyword, 1)}
    for lane in (keyword, semantic):
        seen: set[UUID] = set()
        for hit in lane:
            version = hit.document_version_id
            if version in seen:
                continue
            seen.add(version)
            scores[version] = scores.get(version, 0) + 1 / (_RRF_CONSTANT + len(seen))
            references.setdefault(version, hit)
    ordered = sorted(scores, key=lambda key: (-scores[key], keyword_rank.get(key, 21), key))
    return [references[key] for key in ordered[:limit]]


def ranked_search(
    db: Session,
    project_id: UUID,
    actor: UUID,
    query: str,
    terms: list[str],
    limit: int,
    mode: EvidenceMode,
    runtime: Embeddings | None,
    *,
    roles: Collection[Role] = READ_ROLES,
    exact_ids: bool = True,
) -> tuple[list[EvidenceMatch], EvidenceMode]:
    identifier = parse_identifier(query) if exact_ids else None
    if runtime is not None and identifier is None and mode != "keyword":
        model = runtime.provider.model
        try:
            with db.begin():
                project = authorized_project(
                    db, project_id, actor, roles=roles, include_archived=True
                )
                db.execute(text("SET LOCAL statement_timeout = '1000ms'"))
                has_vectors = semantic_store.provisioned(db) and semantic_store.has_current_vectors(
                    db, project, model
                )
            if has_vectors:
                vector = runtime.query(query)
                with db.begin():
                    db.connection(execution_options={"isolation_level": "REPEATABLE READ"})
                    project = authorized_project(
                        db, project_id, actor, roles=roles, include_archived=True
                    )
                    db.execute(text("SET LOCAL statement_timeout = '1000ms'"))
                    if semantic_store.has_current_vectors(db, project, model):
                        vector_hits = semantic_store.nearest_matches(
                            db,
                            project,
                            model,
                            vector,
                            _HYBRID_DEPTH if mode == "hybrid" else limit,
                            min_similarity=_MIN_SIMILARITY,
                        )
                        if mode == "hybrid":
                            lexical_hits = find_matches(db, project, terms, _HYBRID_DEPTH)
                            return fuse_matches(lexical_hits, vector_hits, limit), "hybrid"
                        return vector_hits, "semantic"
        except (EmbeddingUnavailable, ImportError):
            pass
        except DBAPIError as error:
            if not _optional_database_error(error):
                raise

    with db.begin():
        db.connection(execution_options={"isolation_level": "REPEATABLE READ"})
        project = authorized_project(db, project_id, actor, roles=roles, include_archived=True)
        return find_matches(db, project, terms, limit, identifier=identifier), "keyword"
