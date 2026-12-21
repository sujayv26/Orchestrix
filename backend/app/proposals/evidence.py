"""Pin authorized document versions and preserve scoped fixture evidence."""

from hashlib import sha256
from uuid import UUID

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.api.errors import APIError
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


def blocker_fixture(db: Session, project: Project, actor: UUID, task_id: UUID) -> ProposalContent:
    task = find_task(db, project, task_id)
    if task is None or task.archived_at is not None or task.title != "Authentication":
        raise APIError(422, "INVALID_TASK_REFERENCE")
    document = Document(
        workspace_id=project.workspace_id,
        project_id=project.id,
        title="Synthetic authentication blocker",
        source_type="blocker_report",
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
    for source, version, document in repository.source_rows(db, proposal):
        if document.archived_at is not None or (
            source.excerpt_end is not None and source.excerpt_end > len(version.content)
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
            )
        )
    return sources, unavailable_required


def preserved_sources(db: Session, proposal: Proposal) -> list[SourceInput]:
    return [
        SourceInput(
            document_version_id=source.document_version_id,
            is_required=source.is_required,
            excerpt_start=source.excerpt_start,
            excerpt_end=source.excerpt_end,
        )
        for source, _, _ in repository.source_rows(db, proposal)
    ]
