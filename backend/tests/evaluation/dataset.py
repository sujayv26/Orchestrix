"""Versioned, hand-labelled evaluation cases."""

from pathlib import Path
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.planning.schemas import PlanningKind

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
Requirement = Literal["FR-01", "FR-06", "FR-07", "FR-08", "FR-09", "FR-10", "FR-11", "FR-13"]


class Label(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ProjectState(Label):
    tasks: list[str]
    dependencies: list[tuple[str, str]]


class EvidenceNote(Label):
    id: str
    text: str


class ExpectedPlanning(Label):
    status: Literal["draft", "analysis", "clarification_required"]
    event: Literal["blocker", "delay", "unclear"] | None = None
    task: str | None = None
    reason: str | None = None
    delay: tuple[int, str] | None = None
    paths: list[list[str]] = Field(default_factory=list)
    candidates: list[str] = Field(default_factory=list)
    created_tasks: list[str] = Field(default_factory=list)
    blocked_operations: list[str] = Field(default_factory=list)
    evidence: list[str] = Field(default_factory=list)
    supported_evidence: list[str] = Field(default_factory=list)
    missing_evidence: bool = False


class PlanningCase(Label):
    id: str
    kind: PlanningKind
    input: str = Field(min_length=1)
    requirements: list[Requirement] = Field(min_length=1)
    expected: ExpectedPlanning
    notes: list[EvidenceNote]
    create_proposal: bool

    @model_validator(mode="after")
    def check_notes(self) -> Self:
        notes = {note.id for note in self.notes}
        if len(notes) != len(self.notes):
            raise ValueError("Note labels must be unique within each planning case")
        if not notes.issuperset(self.expected.evidence + self.expected.supported_evidence):
            raise ValueError("Expected evidence must refer to supplied synthetic notes")
        return self


class RegressionCase(Label):
    id: str
    category: Literal["security", "guardrail"]
    node: str
    requirements: list[Requirement] = Field(min_length=1)
    input: str
    expected: str


class Dataset(Label):
    version: Literal["ai-evaluation-v1"]
    project: ProjectState
    planning: list[PlanningCase] = Field(min_length=1)
    regressions: list[RegressionCase] = Field(min_length=1)

    @model_validator(mode="after")
    def check_labels(self) -> Self:
        ids = [case.id for case in self.planning] + [case.id for case in self.regressions]
        nodes = [case.node for case in self.regressions]
        if len(ids) != len(set(ids)) or len(nodes) != len(set(nodes)):
            raise ValueError("Scenario identifiers and regression node targets must be unique")
        return self


def load_dataset() -> Dataset:
    return Dataset.model_validate_json(
        (FIXTURES / "ai_evaluation_v1.json").read_text(encoding="utf-8")
    )
