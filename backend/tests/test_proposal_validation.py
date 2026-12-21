"""Combined task and graph simulation, independent of PostgreSQL."""

from uuid import UUID, uuid4

import pytest

from app.plans.task_schemas import TaskCreate
from app.proposals.schemas import operation_list
from app.proposals.validation import InvalidOperation, ProjectPlan, compare_operations

A, B, C = (UUID(int=value) for value in range(1, 4))
EDGE = UUID(int=10)


def _plan() -> ProjectPlan:
    return ProjectPlan(
        tasks={key: TaskCreate(title=title) for key, title in ((A, "A"), (B, "B"), (C, "C"))},
        edges={EDGE: (A, B)},
        eligible_users=set(),
    )


def add(source: UUID | str, target: UUID | str) -> dict[str, str]:
    return {
        "operation": "add_dependency",
        "prerequisite_task_id": str(source),
        "dependent_task_id": str(target),
    }


def new_task(identifier: str) -> dict[str, object]:
    return {"operation": "create_task", "temporary_id": identifier, "task": {"title": identifier}}


def test_forward_temporary_references_and_archival_diff() -> None:
    plan = _plan()
    data = operation_list.validate_python(
        [
            add(A, "temp:checkout"),
            new_task("temp:checkout"),
            {"operation": "archive_task", "task_id": C},
        ]
    )
    changes = compare_operations(data, plan)
    assert [item.operation for item in changes] == ["add_dependency", "create_task", "archive_task"]
    assert changes[0].before is None
    assert changes[0].after == {
        "prerequisite_task_id": str(A),
        "dependent_task_id": "temp:checkout",
    }
    assert changes[1].after is not None and changes[1].after["temporary_id"] == "temp:checkout"
    assert changes[2].before and changes[2].before["archived"] is False
    assert changes[2].after and changes[2].after["archived"] is True
    assert set(plan.tasks) == {A, B, C}
    assert plan.edges == {EDGE: (A, B)}


def test_removal_can_make_an_otherwise_circular_addition_valid() -> None:
    data = operation_list.validate_python(
        [
            add(B, A),
            {"operation": "remove_dependency", "dependency_id": EDGE},
        ]
    )
    changes = compare_operations(data, _plan())
    assert changes[0].operation == "add_dependency"
    assert changes[1].before == {
        "id": str(EDGE),
        "prerequisite_task_id": str(A),
        "dependent_task_id": str(B),
    }
    assert changes[1].after is None


def test_task_update_payload_round_trip_preserves_omitted_fields_and_explicit_clears() -> None:
    raw = [{"operation": "update_task", "task_id": str(A), "changes": {"description": None}}]
    changes = operation_list.validate_python(raw)
    serialized = operation_list.dump_python(changes, mode="json")
    assert serialized == raw
    assert operation_list.validate_python(serialized) == changes


@pytest.mark.parametrize(
    ("payload", "code"),
    [
        ([add(B, C), add(C, A)], "CIRCULAR_DEPENDENCY"),
        ([new_task("temp:new"), add(B, "temp:new"), add("temp:new", A)], "CIRCULAR_DEPENDENCY"),
        ([new_task("temp:new"), new_task("temp:new")], "DUPLICATE_TEMPORARY_ID"),
        ([add(A, "temp:missing")], "INVALID_TEMPORARY_REFERENCE"),
        ([add(C, C)], "SELF_DEPENDENCY"),
        ([add(A, B)], "DUPLICATE_DEPENDENCY"),
        ([add(B, uuid4())], "INVALID_TASK_REFERENCE"),
        ([{"operation": "archive_task", "task_id": B}, add(A, B)], "INVALID_TASK_REFERENCE"),
        (
            [add(A, B), {"operation": "remove_dependency", "dependency_id": EDGE}],
            "CONFLICTING_PROPOSAL_OPERATIONS",
        ),
        (
            [
                {"operation": "update_task", "task_id": A, "changes": {"title": "Updated"}},
                {"operation": "archive_task", "task_id": A},
            ],
            "CONFLICTING_PROPOSAL_OPERATIONS",
        ),
        (
            [
                {"operation": "update_task", "task_id": A, "changes": {"assigned_to": uuid4()}},
            ],
            "INELIGIBLE_ASSIGNEE",
        ),
        (
            [
                {
                    "operation": "update_task",
                    "task_id": A,
                    "changes": {
                        "start_at": "2026-12-24T00:00:00Z",
                        "due_at": "2026-12-23T00:00:00Z",
                    },
                },
            ],
            "INVALID_TASK_DATES",
        ),
    ],
)
def test_invalid_combined_operations(payload: list[dict[str, object]], code: str) -> None:
    with pytest.raises(InvalidOperation) as error:
        compare_operations(operation_list.validate_python(payload), _plan())
    assert error.value.issue.code == code
