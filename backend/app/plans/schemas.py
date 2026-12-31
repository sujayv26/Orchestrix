"""Typed HTTP contracts for project plans."""

from datetime import datetime
from typing import Annotated, Generic, Literal, TypeVar
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

T = TypeVar("T")
ProjectStatus = Literal["planned", "active", "on_hold", "completed", "archived"]
EditableProjectStatus = Literal["planned", "active", "on_hold", "completed"]
ProjectName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Description = Annotated[str, Field(max_length=5000)]
ProjectSort = Literal["created_at", "-created_at", "name", "-name"]
PageLimit = Annotated[int, Field(ge=1, le=100)]
SearchTerm = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class PlanInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    @field_validator("*")
    @classmethod
    def reject_nul(cls, value: object) -> object:
        if isinstance(value, str) and "\x00" in value:
            raise ValueError("Text contains an invalid character")
        return value


class ProjectCreate(PlanInput):
    sample: bool = Field(default=False, strict=True)
    name: ProjectName
    description: Description | None = None
    status: EditableProjectStatus = "planned"


class ProjectPatch(PlanInput):
    name: ProjectName | None = None
    description: Description | None = None
    status: EditableProjectStatus | None = None

    @field_validator("name", "status")
    @classmethod
    def require_values(cls, value: str | None) -> str:
        if value is None:
            raise ValueError("This field cannot be null")
        return value


class ProjectView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    workspace_id: UUID
    name: str
    description: str | None
    status: ProjectStatus
    version: int
    created_by: UUID
    created_at: datetime
    updated_at: datetime
    archived_at: datetime | None


class VersionMeta(BaseModel):
    project_version: int


class PlanResult(BaseModel, Generic[T]):
    data: T
    meta: VersionMeta


class ListQuery(PlanInput):
    limit: PageLimit = 50
    cursor: Annotated[str, Field(min_length=1, max_length=2048)] | None = None


class ProjectQuery(ListQuery):
    q: SearchTerm | None = None
    status: ProjectStatus | None = None
    sort: ProjectSort = "-created_at"
    include_archived: bool = False


class PageMeta(BaseModel):
    next_cursor: str | None
    project_version: int | None = Field(default=None)


class PlanPage(BaseModel, Generic[T]):
    data: list[T]
    meta: PageMeta
