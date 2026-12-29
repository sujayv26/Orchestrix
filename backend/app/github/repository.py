"""Project current GitHub issues and append their immutable source versions."""

from hashlib import sha256
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session, load_only

from app.api.errors import APIError
from app.core.config import RepositoryGrant
from app.github.models import RevisionData, Snapshot, SyncRun
from app.github.provider import Batch, Issue
from app.github.schemas import IssueQuery, Summary
from app.plans.repository import keyset_page
from app.plans.schemas import PageMeta, PlanPage
from app.proposal_models import Document, DocumentVersion


def latest_run(db: Session, project_id: UUID, connection_id: UUID) -> SyncRun | None:
    return db.scalar(
        select(SyncRun)
        .where(SyncRun.project_id == project_id, SyncRun.connection_id == connection_id)
        .order_by(SyncRun.id.desc())
        .limit(1)
    )


def snapshot(row: Snapshot) -> dict[str, object]:
    return dict(
        title=row.title,
        state=row.state,
        body=row.body,
        updated_at=row.updated_at.isoformat(),
        labels=row.labels,
        assignees=row.assignees,
    )


def persist(
    db: Session, grant: RepositoryGrant, actor: UUID, batch: Batch, *, sync: bool
) -> tuple[int, int, int]:
    """Append immutable versions and update the projection under the project lock."""
    project_id = grant.project_id
    incoming: dict[int, Issue] = {}
    numbers: dict[int, int] = {}
    for issue in batch.issues:
        prev = incoming.get(issue.id)
        if numbers.setdefault(issue.number, issue.id) != issue.id or (
            prev and prev.number != issue.number
        ):
            raise APIError(409, "GITHUB_IDENTITY_CONFLICT")
        if prev is None or issue.updated_at > prev.updated_at:
            incoming[issue.id] = issue
    existing = db.scalars(
        select(Snapshot).where(
            Snapshot.project_id == project_id,
            Snapshot.repository_id == grant.repository_id,
            Snapshot.external_id.in_(incoming.keys()) | Snapshot.number.in_(numbers.keys()),
        )
    )
    by_id = {s.external_id: s for s in existing}
    by_number = {s.number: s.external_id for s in by_id.values()}
    versions = dict(
        db.execute(
            select(DocumentVersion.document_id, func.max(DocumentVersion.version))
            .where(
                DocumentVersion.project_id == project_id,
                DocumentVersion.document_id.in_([s.id for s in by_id.values()]),
            )
            .group_by(DocumentVersion.document_id)
        )
        .tuples()
        .all()
    )
    new = updated = 0
    pending: list[DocumentVersion] = []
    revisions: list[RevisionData] = []
    for issue in incoming.values():
        row = by_id.get(issue.id)
        if (row and row.number != issue.number) or by_number.get(
            issue.number, issue.id
        ) != issue.id:
            raise APIError(409, "GITHUB_IDENTITY_CONFLICT")
        if row is None:
            row = Snapshot(
                id=uuid4(),
                project_id=project_id,
                repository_id=grant.repository_id,
                external_id=issue.id,
                number=issue.number,
                created_at=issue.created_at,
            )
            db.add(row)
            db.add(
                Document(
                    id=row.id,
                    workspace_id=grant.workspace_id,
                    project_id=project_id,
                    title=f"GitHub #{issue.number}",
                    source_type="github_issue",
                    external_source_id=str(issue.id),
                    source_url=f"https://github.com/{grant.repository}/issues/{issue.number}",
                    created_by=actor,
                )
            )
            new += 1
        elif not sync or issue.updated_at <= row.updated_at:
            continue
        else:
            updated += 1
        row.title = issue.title
        row.state = issue.state
        row.body = issue.body
        row.updated_at = issue.updated_at
        row.labels = [label.name for label in issue.labels]
        row.assignees = [a.login for a in issue.assignees]
        content = f"{row.title}\n\n{row.body or ''}\n\nState: {row.state}"
        version_id = uuid4()
        revisions.append(
            RevisionData(version_id=version_id, project_id=project_id, payload=snapshot(row))
        )
        pending.append(
            DocumentVersion(
                id=version_id,
                document_id=row.id,
                project_id=project_id,
                version=versions.get(row.id, 0) + 1,
                content=content,
                content_hash=sha256(content.encode()).hexdigest(),
                created_by=actor,
            )
        )
    db.flush()
    db.add_all(pending)
    db.flush()
    db.add_all(revisions)
    return new, updated, len(incoming) - new - updated


def summary(row: Snapshot) -> Summary:
    return Summary(
        id=row.id,
        number=str(row.number),
        title=row.title,
        state=row.state,
        imported_at=row.imported_at,
    )


def list_issues(
    db: Session, project_id: UUID, repository_id: int, query: IssueQuery
) -> PlanPage[Summary]:
    statement = (
        select(Snapshot)
        .where(Snapshot.project_id == project_id, Snapshot.repository_id == repository_id)
        .options(
            load_only(
                Snapshot.id, Snapshot.number, Snapshot.title, Snapshot.state, Snapshot.imported_at
            )
        )
    )
    if query.state:
        statement = statement.where(Snapshot.state == query.state)
    rows, cursor = keyset_page(
        db,
        statement,
        Snapshot.imported_at,
        Snapshot.id,
        query,
        f"github:{project_id}:{repository_id}",
        descending=True,
    )
    return PlanPage(data=[summary(row) for row in rows], meta=PageMeta(next_cursor=cursor))
