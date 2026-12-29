"""Narrow integration contracts. GitHub identifiers are decimal strings on the wire."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.plans.schemas import ListQuery, PlanInput


class Selection(PlanInput):
    repository_id: str = Field(pattern=r"^[1-9][0-9]{0,18}$")


class ImportRequest(PlanInput):
    request_id: UUID
    connection_id: UUID
    page: int = Field(default=1, ge=1, le=1000, strict=True)


class SyncRequest(PlanInput):
    request_id: UUID
    connection_id: UUID


class SyncResult(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    request_id: UUID
    connection_id: UUID
    id: int
    synced_at: datetime
    scanned: int
    imported: int
    updated: int
    unchanged: int
    has_more: bool


class Status(BaseModel):
    available: bool
    simulated: bool = False
    repository: str | None = None
    repository_id: str | None = None
    connection_id: UUID | None = None
    connected_at: datetime | None = None
    can_configure: bool = False
    can_import: bool = False
    last_sync: SyncResult | None = None


class Result(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    request_id: UUID
    connection_id: UUID
    page: int
    scanned: int
    imported: int
    skipped: int
    next_page: int | None
    imported_at: datetime


class IssueQuery(ListQuery):
    state: Literal["open", "closed"] | None = None


class Summary(BaseModel):
    id: UUID
    number: str
    title: str
    state: str
    imported_at: datetime


class Detail(Summary):
    external_id: str
    repository: str
    repository_id: str
    source_url: str
    body: str | None
    labels: list[str]
    assignees: list[str]
    created_at: datetime
    updated_at: datetime


class Revision(Detail):
    version: int
    document_version_id: UUID
    captured_at: datetime
