"""Tests for deterministic task title resolution before provider execution."""

from uuid import UUID

from app.planning.context import matching_tasks
from app.plans.dependency_schemas import GraphNode
from app.plans.task_schemas import TaskStatus


def test_full_task_titles_use_word_boundaries_and_prefer_longer_matches() -> None:
    short = GraphNode(id=UUID(int=1), title="Auth", status=TaskStatus.TODO)
    long = GraphNode(id=UUID(int=2), title="Auth Integration", status=TaskStatus.IN_PROGRESS)
    assert matching_tasks("  AUTH\tIntegration is blocked.", [short, long]) == [long]
    assert matching_tasks("Authentication is blocked.", [short, long]) == []
    assert matching_tasks(f"Auth Integration blocks {short.id}", [short, long]) == [short, long]


def test_duplicate_titles_remain_ambiguous_and_uuid_selects_only_one() -> None:
    first = GraphNode(id=UUID(int=1), title="Authentication", status=TaskStatus.TODO)
    second = GraphNode(id=UUID(int=2), title="Authentication", status=TaskStatus.TODO)
    assert matching_tasks("Authentication is blocked", [first, second]) == [first, second]
    assert matching_tasks(f"{second.id} is blocked", [first, second]) == [second]
