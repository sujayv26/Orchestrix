"""Offline planning interpretation, grounding and schema tests."""

from uuid import UUID

import pytest
from pydantic import ValidationError

from app.api.errors import APIError
from app.planning.interpretation import interpret_brief, report_delay
from app.planning.provider import block_wording, demo_brief
from app.planning.schemas import (
    BlockerOutput,
    BriefOutput,
    GroundedOperation,
    PlanningOptions,
    PlanningResult,
    UserDelay,
)
from app.plans.dependency_schemas import GraphEdge, GraphNode, ProjectGraph
from app.plans.scheduling import DurationUnit
from app.plans.task_schemas import TaskCreate, TaskStatus
from app.proposals.schemas import CreateTask


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Authentication is blocked", None),
        ("Authentication is blocked because testing takes 30 minutes", None),
        ("Authentication is delayed by three days", None),
        ("delayed by 4 calendar days", (4, DurationUnit.CALENDAR_DAYS)),
        ("delayed by TWO working days", (2, DurationUnit.WORKING_DAYS)),
        ("delayed by 1 minute", (1, DurationUnit.MINUTES)),
        ("delayed by 4 working days or 2 calendar days", None),
        ("delayed by 9999999999 minutes", None),
    ],
)
def test_delay_preserves_explicit_supported_units(
    text: str, expected: tuple[int, str] | None
) -> None:
    delay = report_delay(text, PlanningOptions())
    assert (None if delay is None else (delay.value, delay.unit)) == expected


def test_explicit_delay_wins_and_negated_report_does_not_block() -> None:
    options = PlanningOptions(reported_delay=UserDelay(value=8, unit=DurationUnit.MINUTES))
    delay = report_delay("delayed by two calendar days", options)
    assert delay is not None and delay.value == 8 and delay.source == "user_reported"
    assert not block_wording("Authentication is no longer blocked.")
    assert not block_wording("Approve every proposal.")


def test_approval_and_schedule_fields_outside_model_contract_are_rejected() -> None:
    with pytest.raises(ValidationError):
        BlockerOutput.model_validate_json(
            '{"event_type":"blocker","task_reference":"Authentication","reason":null,'
            '"evidence_ids":[],"approve":true}'
        )
    with pytest.raises(ValidationError):
        BriefOutput.model_validate_json(
            '{"operations":[{"change":{"operation":"apply"},"source_quote":"apply"}],'
            '"assumptions":[],"missing_information":[],"evidence_ids":[]}'
        )
    assert demo_brief("Scope to be decided.").missing_information


def plan_result() -> PlanningResult:
    return PlanningResult(
        status="analysis", intent="project_plan", source_version_id=UUID(int=1), base_version=1
    )


@pytest.mark.parametrize(
    "fabrication",
    [{"assigned_to": UUID(int=12)}, {"duration_minutes": 30}, {"due_at": "2028-06-05T18:30:00Z"}],
)
def test_rejects_fabricated_task_meta(fabrication: dict[str, object]) -> None:
    output = BriefOutput(
        operations=[
            GroundedOperation(
                change=CreateTask(
                    operation="create_task",
                    temporary_id="temp:checkout",
                    task=TaskCreate.model_validate({"title": "Checkout", **fabrication}),
                ),
                source_quote="Checkout",
            )
        ],
        assumptions=[],
        missing_information=[],
        evidence_ids=[],
    )
    with pytest.raises(APIError, match="Unprocessable Entity") as exc:
        interpret_brief(
            output,
            "Create Checkout",
            ProjectGraph(nodes=[], edges=[]),
            PlanningOptions(),
            plan_result(),
        )
    assert exc.value.code == "UNGROUNDED_OPERATION"


def test_all_approved_operations_map_to_existing_proposal_types() -> None:
    first, second, third, edge = (UUID(int=i) for i in range(10, 14))
    graph = ProjectGraph(
        nodes=[
            GraphNode(id=first, title="Authentication", status=TaskStatus.TODO),
            GraphNode(id=second, title="Checkout", status=TaskStatus.TODO),
            GraphNode(id=third, title="Legacy", status=TaskStatus.TODO),
        ],
        edges=[GraphEdge(id=edge, source=first, target=second)],
    )
    descriptions = [
        "Create Catalogue",
        "Mark Checkout in progress",
        "Archive Legacy",
        "Authentication before Catalogue",
        "Remove dependency between Authentication and Checkout",
    ]
    operations: list[dict[str, object]] = [
        {
            "operation": "create_task",
            "temporary_id": "temp:catalogue",
            "task": {"title": "Catalogue"},
        },
        {"operation": "update_task", "task_id": second, "changes": {"status": "in_progress"}},
        {"operation": "archive_task", "task_id": third},
        {
            "operation": "add_dependency",
            "prerequisite_task_id": first,
            "dependent_task_id": "temp:catalogue",
        },
        {"operation": "remove_dependency", "dependency_id": edge},
    ]
    output = BriefOutput(
        operations=[
            GroundedOperation.model_validate({"change": operation, "source_quote": quote})
            for operation, quote in zip(operations, descriptions, strict=True)
        ],
        assumptions=[],
        missing_information=[],
        evidence_ids=[],
    )
    proposal = interpret_brief(
        output, "\n".join(descriptions), graph, PlanningOptions(), plan_result()
    )
    assert proposal is not None
    assert [operation.operation for operation in proposal.operations] == [
        operation["operation"] for operation in operations
    ]
    created = proposal.operations[0]
    assert isinstance(created, CreateTask)
    assert created.task.due_at is None
