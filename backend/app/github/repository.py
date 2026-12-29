"""Store immutable first-import snapshots under the locked project."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, load_only

from app.api.errors import APIError
from app.github.models import Snapshot
from app.github.provider import Batch
from app.github.schemas import IssueQuery, Summary
from app.plans.repository import keyset_page
from app.plans.schemas import PageMeta, PlanPage


def insert_new(db: Session, project_id: UUID, repository_id: int, batch: Batch) -> int:
    ids = [issue.id for issue in batch.issues]
    numbers = [issue.number for issue in batch.issues]
    existing = db.execute(
        select(Snapshot.external_id, Snapshot.number).where(
            Snapshot.project_id == project_id,
            Snapshot.repository_id == repository_id,
            Snapshot.external_id.in_(ids) | Snapshot.number.in_(numbers),
        )
    )
    by_id = dict(existing.tuples().all())
    imported = 0
    for issue in batch.issues:
        if by_id.get(issue.id) == issue.number:
            continue
        if issue.id in by_id or issue.number in by_id.values():
            raise APIError(409, "GITHUB_IDENTITY_CONFLICT")
        by_id[issue.id] = issue.number
        db.add(
            Snapshot(
                project_id=project_id,
                repository_id=repository_id,
                external_id=issue.id,
                number=issue.number,
                title=issue.title,
                body=issue.body,
                state=issue.state,
                labels=[label.name for label in issue.labels],
                assignees=[a.login for a in issue.assignees],
                created_at=issue.created_at,
                updated_at=issue.updated_at,
            )
        )
        imported += 1
    return imported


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
