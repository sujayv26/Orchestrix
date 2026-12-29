"""Pin authorized document versions and preserve scoped fixture evidence."""

from hashlib import sha256
from uuid import UUID

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.api.errors import APIError
from app.github.evidence import provenance, restricted
from app.models import Project
from app.plans.task_repository import find_task
from app.plans.task_schemas import TaskPatch, TaskStatus
from app.proposal_models import Document, DocumentVersion, Proposal, ProposalSource
from app.proposals import repository
from app.proposals.schemas import ProposalContent, ProposalType, SourceInput, SourceView, UpdateTask

_FIXTURE_CONTENT = (
    "[Synthetic demo fixture] Authentication is reported blocked while the integration "
    "configuration is being reviewed. The report contains no verified delay estimate."
)
_FIXTURE_SOURCE = "orchestrix:fixture:authentication_blocker"


def blocker_fixture(db: Session, project: Project, actor: UUID, task_id: UUID) -> ProposalContent:
    task = find_task(db, project, task_id)
    if task is None or task.archived_at is not None or task.title != "Authentication":
        raise APIError(422, "INVALID_TASK_REFERENCE")
    document = Document(
        workspace_id=project.workspace_id,
        project_id=project.id,
        title="Synthetic authentication blocker",
        source_type="blocker_report",
        external_source_id=_FIXTURE_SOURCE,
        created_by=actor,
    )
    db.add(document)
    db.flush()
    version = DocumentVersion(
        document_id=document.id,
        project_id=project.id,
        version=1,
        content=_FIXTURE_CONTENT,
        content_hash=sha256(_FIXTURE_CONTENT.encode()).hexdigest(),
        created_by=actor,
    )
    db.add(version)
    db.flush()
    return ProposalContent(
        proposal_type=ProposalType.BLOCKER_IMPACT,
        title="Review synthetic authentication blocker",
        summary="Propose blocking Authentication and inspect the downstream dependency paths.",
        operations=[
            UpdateTask(
                operation="update_task",
                task_id=task_id,
                changes=TaskPatch(status=TaskStatus.BLOCKED),
            )
        ],
        sources=[
            SourceInput(
                document_version_id=version.id, excerpt_start=0, excerpt_end=len(_FIXTURE_CONTENT)
            )
        ],
    )


def replace_sources(
    db: Session, project: Project, proposal: Proposal, sources: list[SourceInput]
) -> None:
    versions = repository.versions_for_inputs(
        db,
        project.id,
        {source.document_version_id for source in sources},
        workspace_id=project.workspace_id,
    )
    anchors: set[tuple[UUID, int | None, int | None]] = set()
    for source in sources:
        length = versions.get(source.document_version_id)
        if length is None or (source.excerpt_end is not None and source.excerpt_end > length):
            raise APIError(422, "INVALID_SOURCE_REFERENCE")
        key = (source.document_version_id, source.excerpt_start, source.excerpt_end)
        if key in anchors:
            raise APIError(422, "DUPLICATE_SOURCE_REFERENCE")
        anchors.add(key)

    db.execute(
        delete(ProposalSource).where(
            ProposalSource.proposal_id == proposal.id, ProposalSource.project_id == project.id
        )
    )
    db.add_all(
        ProposalSource(project_id=project.id, proposal_id=proposal.id, **source.model_dump())
        for source in sources
    )


def visible_sources(db: Session, proposal: Proposal) -> tuple[list[SourceView], int]:
    sources: list[SourceView] = []
    unavailable_required = 0
    rows = repository.source_rows(db, proposal)
    metadata = provenance(
        db, proposal.project_id, {v.id for _, v, d in rows if d.source_type == "github_issue"}
    )
    for source, version, document in rows:
        if (
            (document.source_type == "github_issue" and version.id not in metadata)
            or document.archived_at is not None
            or (source.excerpt_end is not None and source.excerpt_end > len(version.content))
        ):
            unavailable_required += source.is_required
            continue
        excerpt = (
            version.content[source.excerpt_start : source.excerpt_end]
            if source.excerpt_start is not None
            else None
        )
        sources.append(
            SourceView(
                document_version_id=source.document_version_id,
                is_required=source.is_required,
                excerpt_start=source.excerpt_start,
                excerpt_end=source.excerpt_end,
                document_id=document.id,
                document_title=document.title,
                version=version.version,
                excerpt=excerpt,
                source_type=document.source_type,
                github=metadata.get(version.id),
                is_synthetic=document.external_source_id == _FIXTURE_SOURCE
                or (
                    document.source_type == "blocker_report" and version.content == _FIXTURE_CONTENT
                ),
            )
        )
    return sources, unavailable_required


def _source_pin(source: ProposalSource, version: DocumentVersion) -> dict[str, object]:
    return {
        "id": str(source.id),
        "document_version_id": str(version.id),
        "is_required": source.is_required,
        "excerpt_start": source.excerpt_start,
        "excerpt_end": source.excerpt_end,
        "content_hash": sha256(version.content.encode()).hexdigest(),
    }


def review_snapshot(db: Session, proposal: Proposal) -> list[dict[str, object]]:
    return [
        _source_pin(source, version) for source, version, _ in repository.source_rows(db, proposal)
    ]


def review_issue(
    db: Session, project: Project, proposal: Proposal, *, check_current: bool
) -> str | None:
    rows = repository.source_rows(db, proposal)
    if restricted(
        db,
        project.id,
        {v.id for s, v, d in rows if s.is_required and d.source_type == "github_issue"},
    ):
        return "REQUIRED_EVIDENCE_UNAVAILABLE"
    if any(
        source.is_required
        and (
            document.archived_at is not None
            or document.workspace_id != project.workspace_id
            or (source.excerpt_end is not None and source.excerpt_end > len(version.content))
        )
        for source, version, document in rows
    ):
        return "REQUIRED_EVIDENCE_UNAVAILABLE"
    if proposal.reviewed_sources != [_source_pin(source, version) for source, version, _ in rows]:
        return "PROPOSAL_EVIDENCE_CHANGED"
    if check_current:
        current = repository.latest_versions(
            db,
            project.id,
            {version.document_id for source, version, _ in rows if source.is_required},
        )
        if any(
            source.is_required
            and (
                version.document_id not in current
                or current[version.document_id].content != version.content
            )
            for source, version, _ in rows
        ):
            return "PROPOSAL_EVIDENCE_CHANGED"
    return None


def refreshed_sources(db: Session, proposal: Proposal) -> list[SourceInput]:
    rows = repository.source_rows(db, proposal)
    if restricted(
        db, proposal.project_id, {v.id for _, v, d in rows if d.source_type == "github_issue"}
    ):
        raise APIError(409, "REQUIRED_EVIDENCE_UNAVAILABLE")
    latest = repository.latest_versions(db, proposal.project_id, {doc.id for _, _, doc in rows})
    anchors: dict[tuple[UUID, int | None, int | None], SourceInput] = {}
    for source, version, document in rows:
        current = latest[document.id]
        same_content = current.content == version.content
        start = source.excerpt_start if same_content else None
        end = source.excerpt_end if same_content else None
        anchor = (current.id, start, end)
        previous = anchors.get(anchor)
        anchors[anchor] = SourceInput(
            document_version_id=current.id,
            is_required=source.is_required or (previous is not None and previous.is_required),
            excerpt_start=start,
            excerpt_end=end,
        )
    return list(anchors.values())
