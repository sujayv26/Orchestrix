"""Verify source identity and quoted code-point ranges against current permitted rows."""

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.evidence.repository import current_versions
from app.evidence.schemas import EvidenceMatch
from app.evidence.search import find_matches, keywords
from app.github.evidence import issue_scope, provenance
from app.models import Project
from app.proposal_models import Document, DocumentVersion


def citations(
    db: Session, project: Project, titles: list[str], github_only: bool
) -> list[EvidenceMatch]:
    terms = keywords(" ".join(titles))
    if not terms:
        return []
    matches = find_matches(
        db, project, terms, 10, source_type="github_issue" if github_only else None
    )
    if not matches:
        return []
    rows = db.execute(
        select(Document, DocumentVersion)
        .join(DocumentVersion, DocumentVersion.document_id == Document.id)
        .where(
            Document.project_id == project.id,
            Document.workspace_id == project.workspace_id,
            Document.archived_at.is_(None),
            DocumentVersion.project_id == project.id,
            DocumentVersion.id.in_([m.document_version_id for m in matches]),
            DocumentVersion.version == current_versions(),
            or_(Document.source_type == "manual_note", issue_scope(db, project.id)),
        )
    )
    allowed = {v.id: (d, v) for d, v in rows}
    meta = provenance(
        db, project.id, {key for key, (d, _) in allowed.items() if d.source_type == "github_issue"}
    )
    verified = []
    for match in matches:
        pair = allowed.get(match.document_version_id)
        if pair is None:
            continue
        doc, version = pair
        start, end = match.excerpt_start, match.excerpt_end
        if (
            doc.id != match.document_id
            or match.project_id != project.id
            or doc.title != match.document_title
            or version.version != match.version
            or doc.source_type != match.source_type
            or (github_only and doc.source_type != "github_issue")
            or match.github != meta.get(version.id)
            or (doc.source_type == "github_issue" and not match.github)
            or start is None
            or end is None
            or not 0 <= start < end <= len(version.content)
            or version.content[start:end] != match.excerpt
        ):
            continue
        if match.excerpt and any(title.casefold() in match.excerpt.casefold() for title in titles):
            verified.append(match)
    return verified[:5]
