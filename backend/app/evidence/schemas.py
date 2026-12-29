"""Public contracts for manually entered project notes."""

from datetime import datetime
from typing import Annotated, Literal
from unicodedata import category
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints

from app.plans.schemas import PlanInput

MAX_NOTE_LENGTH = 16_000
EvidenceMode = Literal["keyword", "semantic", "hybrid"]


def accepted_text(value: str) -> str:
    """Validate text without changing the code-point offsets of the saved original."""
    value.encode("utf-8")
    if not value.strip() or any(category(char) == "Cc" and char not in "\t\n\r" for char in value):
        raise ValueError("Provide nonblank Unicode text without control characters")
    return value


class NoteContent(PlanInput):
    content: Annotated[
        str,
        StringConstraints(min_length=1, max_length=MAX_NOTE_LENGTH),
        AfterValidator(accepted_text),
    ]


class NoteCreate(NoteContent):
    title: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1, max_length=250),
        AfterValidator(accepted_text),
    ]
    source_type: Literal["manual_note"] = "manual_note"


class NoteUpdate(NoteContent):
    expected_version: Annotated[int, Field(strict=True, ge=1, le=2_147_483_647)]


class VersionSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    document_id: UUID
    project_id: UUID
    version: int
    created_by: UUID
    created_at: datetime


class GitHubSource(BaseModel):
    repository: str
    repository_id: str
    number: str
    external_id: str
    source_url: str
    title: str
    state: Literal["open", "closed"]
    updated_at: datetime


class VersionView(VersionSummary):
    github: GitHubSource | None = None
    content: str


class NoteView(BaseModel):
    id: UUID
    project_id: UUID
    title: str
    source_type: Literal["manual_note"] = "manual_note"
    created_by: UUID
    created_at: datetime
    updated_at: datetime
    archived_at: datetime | None
    current: VersionSummary


class SearchQuery(PlanInput):
    q: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1, max_length=256),
        AfterValidator(accepted_text),
    ]
    limit: Annotated[int, Field(strict=True, ge=1, le=20)] = 10
    mode: EvidenceMode = "keyword"
    source_type: Literal["manual_note", "github_issue"] | None = None


class EvidenceReference(BaseModel):
    project_id: UUID
    document_id: UUID
    document_title: str
    document_version_id: UUID
    version: int
    source_type: Literal["manual_note", "github_issue"] = "manual_note"
    github: GitHubSource | None = None
    excerpt_start: int | None = None
    excerpt_end: int | None = None
    chunk_id: UUID | None = None


class EvidenceMatch(EvidenceReference):
    excerpt: str | None = None


class SearchResponse(BaseModel):
    data: list[EvidenceMatch]


class EvidenceCapabilities(BaseModel):
    modes: list[EvidenceMode]
    indexing: bool


class IndexResult(BaseModel):
    document_version_id: UUID
    chunks: int
    created: bool
