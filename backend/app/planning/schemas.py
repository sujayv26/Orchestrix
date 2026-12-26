"""Requests, model interpretation and recorded planning outcomes."""

from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator

from app.evidence.schemas import EvidenceMode, EvidenceReference
from app.llm.contracts import StructuredOutput
from app.planning.context import OriginalText
from app.plans.dependency_schemas import TaskLabel
from app.plans.impact_schemas import AffectedTask
from app.plans.scheduling import DurationUnit
from app.plans.schemas import PlanInput
from app.plans.task_schemas import Duration
from app.proposals.schemas import Operation

PlanningKind = Literal["project_brief", "blocker_report"]
SelectedSources = Annotated[list[UUID], Field(max_length=19)]
Note = Annotated[str, Field(min_length=1, max_length=500)]


class UserDelay(PlanInput):
    value: Duration
    unit: DurationUnit
    source: Literal["user_reported"] = "user_reported"


class ReportedDelay(BaseModel):
    value: Duration
    unit: DurationUnit
    source: Literal["user_reported", "extracted_from_report"]


class PlanningOptions(PlanInput):
    source_version_ids: SelectedSources = Field(default_factory=list)
    task_id: UUID | None = None
    reported_delay: UserDelay | None = None
    create_proposal: bool = True
    evidence_mode: EvidenceMode | None = None

    @field_validator("source_version_ids")
    @classmethod
    def unique_sources(cls, ids: list[UUID]) -> list[UUID]:
        if len(ids) != len(set(ids)):
            raise ValueError("Select each source once")
        return ids


class PlanningRequest(PlanInput):
    project_id: UUID
    source_version_ids: SelectedSources = Field(default_factory=list)
    evidence_mode: EvidenceMode | None = None

    @field_validator("source_version_ids")
    @classmethod
    def unique_sources(cls, ids: list[UUID]) -> list[UUID]:
        return PlanningOptions.unique_sources(ids)

    @field_validator("*")
    @classmethod
    def preserve_text(cls, value: object) -> object:
        if isinstance(value, str):
            if not value.strip():
                raise ValueError("Supply nonblank text")
            value.encode("utf-8")
        return value


class BriefRequest(PlanningRequest):
    brief: OriginalText


class BlockerRequest(PlanningRequest):
    note: OriginalText
    task_id: UUID | None = None
    reported_delay: UserDelay | None = None
    create_proposal: bool = True


class BriefRetry(PlanInput):
    source_version_id: UUID
    source_version_ids: SelectedSources | None = None
    evidence_mode: EvidenceMode | None = None

    @field_validator("source_version_ids")
    @classmethod
    def unique_sources(cls, ids: list[UUID] | None) -> list[UUID] | None:
        return PlanningOptions.unique_sources(ids) if ids is not None else None


class BlockerRetry(BriefRetry):
    task_id: UUID | None = None
    reported_delay: UserDelay | None = None
    create_proposal: bool | None = None


class GroundedOperation(StructuredOutput):
    change: Operation
    source_quote: Annotated[str, Field(min_length=1, max_length=1000)]


class BriefOutput(StructuredOutput):
    operations: Annotated[list[GroundedOperation], Field(max_length=100)]
    assumptions: Annotated[list[Note], Field(max_length=10)]
    missing_information: Annotated[list[Note], Field(max_length=10)]
    evidence_ids: SelectedSources

    @model_validator(mode="after")
    def require_outcome(self) -> "BriefOutput":
        if not self.operations and not self.missing_information:
            raise ValueError("Supply operations or a clarification")
        return self


class BlockerOutput(StructuredOutput):
    event_type: Literal["blocker", "delay", "unclear"]
    task_reference: Note | None
    reason: Note | None
    evidence_ids: SelectedSources


class BlockedTask(TaskLabel):
    reported_delay: ReportedDelay | None


class PlanningResult(BaseModel):
    status: Literal["draft", "analysis", "clarification_required"]
    intent: Literal["project_plan", "blocker_report"]
    source_version_id: UUID
    base_version: int
    proposal_id: UUID | None = None
    state: Literal["draft"] | None = None
    message: str | None = None
    candidates: list[TaskLabel] = Field(default_factory=list)
    blocked_task: BlockedTask | None = None
    affected_tasks: list[AffectedTask] = Field(default_factory=list)
    event_type: Literal["blocker", "delay", "unclear"] | None = None
    reason: str | None = None
    assumptions: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    evidence: list[EvidenceReference] = Field(default_factory=list)
    evidence_mode: EvidenceMode = "keyword"
    schedule_assessment: Literal["not_assessed"] = "not_assessed"


class PlanningResponse(BaseModel):
    data: PlanningResult


class OriginalSource(BaseModel):
    source_version_id: UUID
    project_id: UUID
    kind: PlanningKind
    content: str


class SourceResponse(BaseModel):
    data: OriginalSource
