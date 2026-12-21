"""Typed dependency and graph HTTP contracts."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.plans.schemas import ListQuery, PlanInput
from app.plans.task_schemas import TaskStatus


class DependencyCreate(PlanInput):
    prerequisite_task_id: UUID
    dependent_task_id: UUID


class DependencyQuery(ListQuery):
    include_archived: bool = False


class DependencyView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    prerequisite_task_id: UUID
    dependent_task_id: UUID
    created_at: datetime


class TaskLabel(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str


class GraphNode(TaskLabel):
    status: TaskStatus


class GraphEdge(BaseModel):
    id: UUID
    source: UUID
    target: UUID


class ProjectGraph(BaseModel):
    nodes: list[GraphNode]
    edges: list[GraphEdge]
