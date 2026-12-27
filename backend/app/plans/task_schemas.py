"""Typed task requests, responses and summary counts."""

from datetime import UTC, datetime
from enum import StrEnum
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints, field_validator

from app.plans.schemas import Description, ListQuery, PlanInput, SearchTerm


class TaskStatus(StrEnum):
    TODO = "todo"
    IN_PROGRESS = "in_progress"
    BLOCKED = "blocked"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class TaskPriority(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


TaskTitle = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=250)]
Duration = Annotated[int, Field(strict=True, ge=1, le=2147483647)]
TaskSort = Literal["created_at", "-created_at", "title", "-title"]


class TaskSchedule(PlanInput):
    start_at: AwareDatetime | None = None
    due_at: AwareDatetime | None = None
    duration_minutes: Duration | None = None

    @field_validator("start_at", "due_at", mode="before")
    @classmethod
    def require_dates(cls, value: object) -> object:
        if isinstance(value, str):
            return datetime.fromisoformat(value)
        if value is not None and not isinstance(value, datetime):
            raise ValueError("Use a date and time with a UTC offset")
        return value

    @field_validator("start_at", "due_at")
    @classmethod
    def utc(cls, value: datetime | None) -> datetime | None:
        return value.astimezone(UTC) if value is not None else None


class TaskCreate(TaskSchedule):
    title: TaskTitle
    description: Description | None = None
    status: TaskStatus = TaskStatus.TODO
    priority: TaskPriority = TaskPriority.MEDIUM
    assigned_to: UUID | None = None


class TaskPatch(TaskSchedule):
    title: TaskTitle | None = None
    description: Description | None = None
    status: TaskStatus | None = None
    priority: TaskPriority | None = None
    assigned_to: UUID | None = None

    @field_validator("title", "status", "priority")
    @classmethod
    def require_values(cls, value: str | None) -> str:
        if value is None:
            raise ValueError("This field cannot be null")
        return value


class TaskView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    project_id: UUID
    workspace_id: UUID
    title: str
    description: str | None
    status: TaskStatus
    priority: TaskPriority
    assigned_to: UUID | None
    start_at: datetime | None
    due_at: datetime | None
    duration_minutes: int | None
    completed_at: datetime | None
    created_by: UUID
    created_at: datetime
    updated_at: datetime
    archived_at: datetime | None


class TaskQuery(ListQuery):
    q: SearchTerm | None = None
    status: TaskStatus | None = None
    priority: TaskPriority | None = None
    assigned_to: UUID | None = None
    sort: TaskSort = "-created_at"
    include_archived: bool = False


class EligibleAssignee(BaseModel):
    user_id: UUID
    full_name: str


class TaskCounts(BaseModel):
    total_active_tasks: int
    todo: int
    in_progress: int
    blocked: int
    completed: int
    cancelled: int


class WorkspaceCounts(TaskCounts):
    total_active_projects: int
