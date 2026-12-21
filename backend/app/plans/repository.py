"""Scoped SQLAlchemy queries for project and task plans."""

from base64 import b64decode, urlsafe_b64encode
from binascii import Error as Base64Error
from datetime import datetime
from hashlib import sha256
from json import dumps, loads
from typing import TypeVar
from uuid import UUID

from sqlalchemy import Select, literal, or_, select, tuple_
from sqlalchemy.orm import InstrumentedAttribute, Session

from app.api.errors import APIError
from app.models import Project
from app.plans.schemas import ListQuery, ProjectQuery

RowEntity = TypeVar("RowEntity")


def project_workspace(db: Session, project_id: UUID) -> UUID | None:
    return db.scalar(select(Project.workspace_id).where(Project.id == project_id))


def find_project(
    db: Session, project_id: UUID, workspace_id: UUID, *, lock: bool = False
) -> Project | None:
    statement = select(Project).where(
        Project.id == project_id, Project.workspace_id == workspace_id
    )
    if lock:
        statement = statement.with_for_update()
    return db.scalar(statement.execution_options(populate_existing=True))


def _cursor_scope(query: ListQuery, resource_scope: str) -> str:
    filters = query.model_dump_json(exclude={"limit", "cursor"})
    return sha256(f"{resource_scope}:{filters}".encode()).hexdigest()


def _cursor_anchor(cursor: str, scope: str, *, timestamp: bool) -> tuple[datetime | str, UUID]:
    try:
        stored_scope, value, raw_id = loads(b64decode(cursor, altchars=b"-_", validate=True))
        if stored_scope != scope or not isinstance(value, str) or not isinstance(raw_id, str):
            raise ValueError("Cursor scope or values do not match")
        identifier = UUID(raw_id)
        if timestamp:
            date = datetime.fromisoformat(value)
            if date.utcoffset() is None:
                raise ValueError("Cursor timestamp requires an offset")
            return date, identifier
        if "\x00" in value:
            raise ValueError("Cursor contains an invalid character")
        value.encode("utf-8")
        return value, identifier
    except (TypeError, ValueError, Base64Error, RecursionError):
        raise APIError(422, "INVALID_CURSOR") from None


def keyset_page(
    db: Session,
    statement: Select[tuple[RowEntity]],
    sort_key: InstrumentedAttribute[datetime] | InstrumentedAttribute[str],
    identity: InstrumentedAttribute[UUID],
    query: ListQuery,
    resource_scope: str,
    *,
    descending: bool,
) -> tuple[list[RowEntity], str | None]:
    """Use the same ordered pair for selection, ordering and cursor continuation."""
    scope = _cursor_scope(query, resource_scope)
    timestamp = sort_key.property.columns[0].type.python_type is datetime
    if query.cursor is not None:
        value, identifier = _cursor_anchor(query.cursor, scope, timestamp=timestamp)
        row_key = tuple_(sort_key, identity)
        anchor = tuple_(literal(value), literal(identifier))
        statement = statement.where(row_key < anchor if descending else row_key > anchor)
    if descending:
        statement = statement.order_by(sort_key.desc(), identity.desc())
    else:
        statement = statement.order_by(sort_key.asc(), identity.asc())
    rows = list(db.scalars(statement.limit(query.limit + 1)))
    if len(rows) <= query.limit:
        return rows, None
    rows.pop()
    last = rows[-1]
    key_value = getattr(last, sort_key.key)
    encoded_value = key_value.isoformat() if isinstance(key_value, datetime) else key_value
    payload = dumps((scope, encoded_value, str(getattr(last, identity.key))), ensure_ascii=False)
    return rows, urlsafe_b64encode(payload.encode()).decode("ascii")


def list_projects(
    db: Session, workspace_id: UUID, filters: ProjectQuery
) -> tuple[list[Project], str | None]:
    statement = select(Project).where(Project.workspace_id == workspace_id)
    if not filters.include_archived:
        statement = statement.where(Project.archived_at.is_(None))
    if filters.status is not None:
        statement = statement.where(Project.status == filters.status)
    if filters.q is not None:
        statement = statement.where(
            or_(
                Project.name.icontains(filters.q, autoescape=True),
                Project.description.icontains(filters.q, autoescape=True),
            )
        )
    key = Project.name if filters.sort.endswith("name") else Project.created_at
    return keyset_page(
        db,
        statement,
        key,
        Project.id,
        filters,
        f"projects:{workspace_id}",
        descending=filters.sort.startswith("-"),
    )
