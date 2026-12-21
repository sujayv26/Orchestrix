"""Typed results for read-only task dependency impact analysis."""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel

from app.plans.dependency_schemas import GraphNode, TaskLabel

TaskRisk = Literal["potential", "structural_only"]


class AffectedTask(GraphNode):
    risk: TaskRisk
    dependency_distance: int
    dependency_path: list[TaskLabel]


class ScheduleAssessment(BaseModel):
    status: Literal["not_assessed"] = "not_assessed"


class TaskImpact(BaseModel):
    project_id: UUID
    project_version: int
    starting_task: GraphNode
    downstream_count: int
    potentially_at_risk_count: int
    affected_tasks: list[AffectedTask]
    schedule_assessment: ScheduleAssessment
    assumptions: list[str]
