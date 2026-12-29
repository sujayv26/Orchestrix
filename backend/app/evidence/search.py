"""Bounded PostgreSQL keyword retrieval with exact original-text citations."""

import re
from uuid import UUID

from sqlalchemy import func, literal_column, or_, select
from sqlalchemy.orm import Session

from app.evidence.repository import current_versions
from app.evidence.schemas import MAX_NOTE_LENGTH, EvidenceMatch, SearchQuery
from app.github.evidence import issue_scope, provenance
from app.models import Project
from app.plans.service import authorized_project
from app.proposal_models import Document, DocumentVersion, document_keyword_vector

_WORD = re.compile(r"[^\W_]+")
_TERM_LIMIT = 16
_WORD_LIMIT = 64
_EXCERPT_SIZE = 480
_LEFT_CONTEXT = 90


def keywords(text: str) -> list[str]:
    """Extract ordered unique Unicode words from a bounded query or planning report."""
    words = dict.fromkeys(
        match.group().lower()
        for match in _WORD.finditer(text[:MAX_NOTE_LENGTH])
        if len(match.group()) <= _WORD_LIMIT
    )
    return list(words)[:_TERM_LIMIT]


def excerpt_for(text: str, terms: set[str]) -> tuple[int, int, str] | None:
    """Anchor the excerpt in the preserved text before applying its display bound."""
    for word in _WORD.finditer(text):
        if word.group().lower() in terms:
            start = max(0, word.start() - _LEFT_CONTEXT)
            end = min(len(text), start + _EXCERPT_SIZE)
            return start, end, text[start:end]
    return None


def parse_identifier(value: str) -> UUID | None:
    try:
        return UUID(value)
    except ValueError:
        return None


def find_matches(
    db: Session,
    project: Project,
    terms: list[str],
    limit: int,
    *,
    identifier: UUID | None = None,
    source_type: str | None = None,
) -> list[EvidenceMatch]:
    """Search only current authorized evidence in the already-authorized project snapshot."""
    if identifier is None and not terms:
        return []
    query = (
        select(
            Document.id,
            Document.title,
            Document.source_type,
            DocumentVersion.id,
            DocumentVersion.version,
            func.left(DocumentVersion.content, MAX_NOTE_LENGTH),
        )
        .join(DocumentVersion, DocumentVersion.document_id == Document.id)
        .where(
            Document.project_id == project.id,
            Document.workspace_id == project.workspace_id,
            or_(Document.source_type == "manual_note", issue_scope(db, project.id)),
            Document.archived_at.is_(None),
            DocumentVersion.project_id == project.id,
            DocumentVersion.version == current_versions(),
        )
    )
    if source_type:
        query = query.where(Document.source_type == source_type)
    if identifier is not None:
        query = query.where(or_(Document.id == identifier, DocumentVersion.id == identifier))
    else:
        # The tsquery grammar receives only word tokens and the server's OR separators.
        ts_query = func.to_tsquery(literal_column("'simple'::regconfig"), " | ".join(terms))
        vector = document_keyword_vector()
        query = query.where(vector.bool_op("@@")(ts_query)).order_by(
            func.ts_rank(vector, ts_query).desc()
        )
    rows = db.execute(query.order_by(Document.created_at.desc(), Document.id).limit(limit)).all()
    metadata = provenance(db, project.id, {r[3] for r in rows if r[2] == "github_issue"})
    matches = []
    words = set(terms)
    for document_id, title, kind, version_id, version, text in rows:
        if kind == "github_issue" and version_id not in metadata:
            continue
        span = excerpt_for(text, words)
        matches.append(
            EvidenceMatch(
                project_id=project.id,
                document_id=document_id,
                document_title=title,
                source_type="github_issue" if kind == "github_issue" else "manual_note",
                github=metadata.get(version_id),
                document_version_id=version_id,
                version=version,
                excerpt_start=span[0] if span else None,
                excerpt_end=span[1] if span else None,
                excerpt=span[2] if span else None,
            )
        )
    return matches


def search_notes(
    db: Session, project_id: UUID, actor: UUID, query: SearchQuery
) -> list[EvidenceMatch]:
    with db.begin():
        db.connection(execution_options={"isolation_level": "REPEATABLE READ"})
        project = authorized_project(db, project_id, actor, include_archived=True)
        identifier = parse_identifier(query.q)
        terms = [] if identifier is not None else keywords(query.q)
        return find_matches(
            db, project, terms, query.limit, identifier=identifier, source_type=query.source_type
        )
