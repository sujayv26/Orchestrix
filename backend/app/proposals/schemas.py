"""Allowlisted proposal operations and public lifecycle contracts."""

from datetime import datetime
from enum import StrEnum
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    JsonValue,
    StringConstraints,
    TypeAdapter,
    field_serializer,
    model_validator,
)

from app.evidence.schemas import GitHubSource
from app.plans.impact_schemas import TaskImpact
from app.plans.schemas import ListQuery, PlanInput
from app.plans.task_schemas import TaskCreate, TaskPatch


class ProposalType(StrEnum):
    INITIAL_PROJECT_PLAN = "initial_project_plan"
    TASK_UPDATE = "task_update"
    BLOCKER_IMPACT = "blocker_impact"
    DEPENDENCY_CHANGE = "dependency_change"
    SCHEDULE_ADJUSTMENT = "schedule_adjustment"


class ProposalState(StrEnum):
    DRAFT = "draft"
    VALIDATED = "validated"
    IN_REVIEW = "in_review"
    APPLIED = "applied"
    INVALID = "invalid"
    REJECTED = "rejected"
    STALE = "stale"
    CHANGES_REQUESTED = "changes_requested"


TemporaryID = Annotated[str, StringConstraints(pattern=r"^temp:[a-z][a-z0-9_-]{0,31}$")]
TaskReference = UUID | TemporaryID
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=250)]
Summary = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000)]
SchemaVersion = Annotated[int, Field(strict=True, ge=1, le=1)]
ExcerptOffset = Annotated[int, Field(strict=True, ge=0, le=2_147_483_647)]
OperationKind = Literal[
    "create_task", "update_task", "archive_task", "add_dependency", "remove_dependency"
]


class CreateTask(PlanInput):
    operation: Literal["create_task"]
    temporary_id: TemporaryID
    task: TaskCreate


class UpdateTask(PlanInput):
    operation: Literal["update_task"]
    task_id: UUID
    changes: TaskPatch

    @field_serializer("changes")
    def serialize_changes(self, changes: TaskPatch) -> dict[str, object]:
        """Preserve the distinction between omitted fields and explicit clears."""
        return changes.model_dump(mode="json", exclude_unset=True)


class ArchiveTask(PlanInput):
    operation: Literal["archive_task"]
    task_id: UUID


class AddDependency(PlanInput):
    operation: Literal["add_dependency"]
    prerequisite_task_id: TaskReference
    dependent_task_id: TaskReference


class RemoveDependency(PlanInput):
    operation: Literal["remove_dependency"]
    dependency_id: UUID


Operation = Annotated[
    CreateTask | UpdateTask | ArchiveTask | AddDependency | RemoveDependency,
    Field(discriminator="operation"),
]
Operations = Annotated[list[Operation], Field(min_length=1, max_length=100)]
operation_list: TypeAdapter[Operations] = TypeAdapter(Operations)


class SourceInput(PlanInput):
    document_version_id: UUID
    is_required: Annotated[bool, Field(strict=True)] = True
    excerpt_start: ExcerptOffset | None = None
    excerpt_end: ExcerptOffset | None = None

    @model_validator(mode="after")
    def require_range(self) -> Self:
        if self.excerpt_start is None and self.excerpt_end is None:
            return self
        if (
            self.excerpt_start is None
            or self.excerpt_end is None
            or self.excerpt_start >= self.excerpt_end
        ):
            raise ValueError("Use both offsets and a nonempty excerpt")
        return self


Sources = Annotated[list[SourceInput], Field(max_length=20)]


class ProposalContent(PlanInput):
    proposal_type: ProposalType
    title: Title
    summary: Summary
    schema_version: SchemaVersion = 1
    operations: Operations
    sources: Sources = Field(default_factory=list)


class ManualDraft(ProposalContent):
    predecessor_proposal_id: UUID | None = None


class BlockerFixture(PlanInput):
    fixture: Literal["authentication_blocker"]
    task_id: UUID


class DraftPatch(PlanInput):
    title: Title | None = None
    summary: Summary | None = None
    operations: Operations | None = None
    sources: Sources | None = None

    @model_validator(mode="after")
    def require_changes(self) -> Self:
        if not self.model_fields_set or any(
            getattr(self, field) is None for field in self.model_fields_set
        ):
            raise ValueError("Supply at least one non-null draft field")
        return self


class ProposalQuery(ListQuery):
    state: ProposalState | None = None


class ProposalSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    proposal_type: ProposalType
    title: str
    summary: str
    schema_version: int
    base_version: int
    state: ProposalState
    created_by: UUID
    author_name: str | None = None
    created_at: datetime
    updated_at: datetime
    predecessor_proposal_id: UUID | None
    entered_review_at: datetime | None
    applied_at: datetime | None
    applied_version: int | None


class SourceView(SourceInput):
    github: GitHubSource | None = None
    document_id: UUID
    document_title: str
    version: int
    excerpt: str | None
    source_type: str
    is_synthetic: bool


class ValidationIssue(BaseModel):
    code: str
    operation_index: int | None = None


class ProposalView(ProposalSummary):
    operations: list[Operation]
    sources: list[SourceView]
    unavailable_required_sources: int
    validation_issues: list[ValidationIssue]


class OperationDifference(BaseModel):
    operation: OperationKind
    before: dict[str, JsonValue] | None
    after: dict[str, JsonValue] | None


class Comparison(BaseModel):
    differences: list[OperationDifference]
    impact: TaskImpact | None = None
    assumptions: list[str]


class ProposalDiff(BaseModel):
    proposal_id: UUID
    state: ProposalState
    base_version: int
    project_version: int
    historical: bool
    comparison: Comparison | None
    sources: list[SourceView]
    unavailable_required_sources: int
    validation_issues: list[ValidationIssue]


class DecisionType(StrEnum):
    APPROVED = "approved"
    REJECTED = "rejected"
    CHANGES_REQUESTED = "changes_requested"


class ApprovalRequest(PlanInput):
    """Approval may carry an empty object. Operations come from the reviewed proposal."""


class ReviewReason(PlanInput):
    reason: Summary


class DecisionView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    proposal_id: UUID
    decided_by: UUID
    decision: DecisionType
    reason: str | None
    reviewed_project_version: int
    created_at: datetime


class ApprovalOutcome(BaseModel):
    proposal_id: UUID
    state: Literal[ProposalState.APPLIED] = ProposalState.APPLIED
    previous_version: int
    project_version: int
    audit_event_id: UUID
    review_decision: DecisionView
    resolved_task_ids: dict[TemporaryID, UUID]


class ReviewedProposalView(ProposalView):
    review_decision: DecisionView
    audit_event_id: UUID


class ProposalReviewSnapshot(BaseModel):
    proposal: ProposalView
    diff: ProposalDiff
    review_decision: DecisionView | None
