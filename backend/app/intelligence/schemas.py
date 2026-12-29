from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel

from app.evidence.schemas import EvidenceMatch
from app.plans.dependency_schemas import GraphNode, TaskLabel
from app.plans.task_schemas import TaskStatus


class Activity(BaseModel):
    action: str
    count: int
    latest: datetime


class IssueSummary(BaseModel):
    open: int
    closed: int
    synced_at: datetime | None
    has_more: bool


class Impact(BaseModel):
    task: GraphNode
    path: list[TaskLabel]
    risk: Literal["potential", "structural_only"]


class Report(BaseModel):
    project_id: UUID
    project_version: int
    as_of: datetime
    week_start: datetime
    statuses: dict[TaskStatus, int]
    blockers: list[GraphNode]
    downstream_count: int
    potential_count: int
    impacts: list[Impact]
    schedule: Literal["not_assessed"] = "not_assessed"
    in_review: int | None
    notes: int
    issues: IssueSummary | None
    evidence: list[EvidenceMatch]
    activity: list[Activity] | None
