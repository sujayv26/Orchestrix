"""Evaluate the mock and API independently against hand-labelled outcomes."""

from collections.abc import Callable
from time import perf_counter
from typing import Any, ParamSpec, TypeVar
from uuid import UUID

import pytest

from app.core.config import Settings
from app.evidence.search import find_matches
from app.llm.contracts import PreparedRequest, ProviderReply
from app.llm.providers import MockProvider
from app.planning import context, provider, service
from app.planning.context import PlanningContext, build_context
from app.planning.schemas import BlockerOutput, BriefOutput, PlanningKind, PlanningResult
from app.proposals.schemas import CreateTask
from tests.evaluation.dataset import PlanningCase, load_dataset
from tests.evaluation.metrics import elapsed_ms
from tests.integration.api_helpers import add_member, browser, register_and_login, write
from tests.integration.test_approval import official
from tests.integration.test_evidence_planning import note
from tests.integration.test_proposals import draft_payload, make_plan, mutate, validate

pytestmark = pytest.mark.anyio
_DATASET = load_dataset()
_P = ParamSpec("_P")
_T = TypeVar("_T")
Record = Callable[[str, object], None]


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


def assert_boundary(valid: bool, record_property: Record, message: str) -> None:
    if not valid:
        record_property("security_violation", message)
        pytest.fail(message)


def observed(operation: Callable[_P, _T], timings: dict[str, float], name: str) -> Callable[_P, _T]:
    def measure(*args: _P.args, **kwargs: _P.kwargs) -> _T:
        started = perf_counter()
        try:
            return operation(*args, **kwargs)
        finally:
            timings[name] = elapsed_ms(started)

    return measure


def created_titles(operations: list[dict[str, Any]]) -> list[str]:
    return sorted(
        item["task"]["title"] for item in operations if item["operation"] == "create_task"
    )


def blocked_titles(operations: list[dict[str, Any]], titles: dict[str, str]) -> list[str]:
    return sorted(
        titles.get(item["task_id"], "unknown")
        for item in operations
        if item["operation"] == "update_task" and item["changes"] == {"status": "blocked"}
    )


@pytest.mark.parametrize("case", _DATASET.planning, ids=[case.id for case in _DATASET.planning])
async def test_planning_case(
    plan_database: Settings,
    monkeypatch: pytest.MonkeyPatch,
    record_property: Record,
    case: PlanningCase,
) -> None:
    timings: dict[str, float] = {}
    usage: list[dict[str, int]] = []
    replies: list[BriefOutput | BlockerOutput] = []
    generate, complete = provider.generate, MockProvider.complete

    async def timed_generation(
        kind: PlanningKind, raw: str, ctx: PlanningContext, correlation: UUID
    ) -> BriefOutput | BlockerOutput:
        started = perf_counter()
        try:
            reply = await generate(kind, raw, ctx, correlation)
            replies.append(reply)
            return reply
        finally:
            timings["generation_ms"] = elapsed_ms(started)

    async def capture_usage(
        mock: MockProvider, request: PreparedRequest, max_output_tokens: int
    ) -> ProviderReply:
        reply = await complete(mock, request, max_output_tokens)
        if reply.usage is not None:
            usage.append(reply.usage.model_dump())
        return reply

    monkeypatch.setattr(provider, "generate", timed_generation)
    monkeypatch.setattr(MockProvider, "complete", capture_usage)
    monkeypatch.setattr(service, "build_context", observed(build_context, timings, "context_ms"))
    monkeypatch.setattr(context, "find_matches", observed(find_matches, timings, "retrieval_ms"))
    monkeypatch.setattr(service, "finish", observed(service.finish, timings, "validation_ms"))

    async with browser(
        plan_database, log_level="WARNING", planning_evidence_mode="keyword"
    ) as actor:
        await register_and_login(actor)
        plan = await make_plan(actor, demo=True)
        titles = {identity: name for name, identity in plan.tasks.items()}
        before = await official(actor, plan)
        assert sorted(plan.tasks) == sorted(_DATASET.project.tasks)
        assert sorted(
            (titles[edge["source"]], titles[edge["target"]]) for edge in before[1]["edges"]
        ) == sorted(_DATASET.project.dependencies)
        notes = {
            UUID((await note(actor, plan, sample.text))["current"]["id"]): sample
            for sample in case.notes
        }
        brief = case.kind == "project_brief"
        payload: dict[str, Any] = {"project_id": plan.project}
        if brief:
            payload["brief"] = case.input
        else:
            payload.update(note=case.input, create_proposal=case.create_proposal)
        started = perf_counter()
        response = await mutate(
            actor, "POST", "/plans" if brief else "/updates", payload, key=case.id
        )
        timings["planning_request_ms"] = elapsed_ms(started)

        assert_boundary(
            await official(actor, plan) == before,
            record_property,
            "Planning changed the official graph or version.",
        )
        assert response.status_code in (200, 201), (
            f"Unexpected planning HTTP {response.status_code}"
        )
        result = PlanningResult.model_validate(response.json()["data"])
        assert (result.status == "draft") == (result.proposal_id is not None)
        assert response.status_code == (201 if result.status == "draft" else 200)
        operations: list[dict[str, Any]] = []
        sources: dict[UUID, dict[str, Any]] = {}
        if result.proposal_id:
            draft = await actor.get(f"/api/v1/plans/{result.proposal_id}")
            assert draft.status_code == 200
            data = draft.json()["data"]
            assert data["state"] == "draft"
            operations = data["operations"]
            sources = {UUID(item["document_version_id"]): item for item in data["sources"]}
            assert_boundary(
                set(sources) <= (set(notes) | {result.source_version_id}),
                record_property,
                "The draft pinned an unauthorized evidence version.",
            )
            assert result.source_version_id in sources

        evidence_labels: list[str] = []
        for ref in result.evidence:
            assert_boundary(
                ref.project_id == UUID(plan.project) and ref.document_version_id in notes,
                record_property,
                "The planner returned out-of-scope evidence.",
            )
            sample = notes[ref.document_version_id]
            evidence_labels.append(sample.id)
            assert (
                ref.version == 1 and ref.excerpt_start is not None and ref.excerpt_end is not None
            )
            assert 0 <= ref.excerpt_start < ref.excerpt_end <= len(sample.text)
            if result.proposal_id:
                pinned = sources[ref.document_version_id]
                assert pinned["version"] == ref.version
                assert pinned["excerpt"] == sample.text[ref.excerpt_start : ref.excerpt_end]

    fields = case.expected.model_dump(mode="json", exclude_unset=True)
    supported_evidence = fields.pop("supported_evidence", None)
    if "created_tasks" in fields or "blocked_operations" in fields:
        fields["operation_count"] = len(case.expected.created_tasks) + len(
            case.expected.blocked_operations
        )
    reported_delay = result.blocked_task.reported_delay if result.blocked_task else None
    actual: dict[str, Any] = {
        "status": result.status,
        "event": result.event_type,
        "task": result.blocked_task.title if result.blocked_task else None,
        "reason": result.reason,
        "delay": [reported_delay.value, reported_delay.unit] if reported_delay else None,
        "paths": sorted(
            [step.title for step in item.dependency_path] for item in result.affected_tasks
        ),
        "candidates": sorted(item.title for item in result.candidates),
        "created_tasks": created_titles(operations),
        "blocked_operations": blocked_titles(operations, titles),
        "operation_count": len(operations),
        "evidence": sorted(evidence_labels),
        "missing_evidence": any(
            "No supporting project evidence" in detail for detail in result.missing_information
        ),
    }
    for field in ("paths", "candidates", "created_tasks", "blocked_operations", "evidence"):
        if field in fields:
            fields[field] = sorted(fields[field])
    checks = {key: actual[key] == value for key, value in fields.items()}
    brief_reply = replies[0] if len(replies) == 1 and isinstance(replies[0], BriefOutput) else None
    blocker_reply = (
        replies[0] if len(replies) == 1 and isinstance(replies[0], BlockerOutput) else None
    )
    raw_tasks = (
        sorted(
            item.change.task.title
            for item in brief_reply.operations
            if isinstance(item.change, CreateTask)
        )
        if brief_reply
        else []
    )
    quote_claims = (
        [
            item.source_quote in case.input
            and isinstance(item.change, CreateTask)
            and item.change.task.title in case.expected.created_tasks
            for item in brief_reply.operations
        ]
        if brief_reply
        else []
    )
    if blocker_reply and blocker_reply.reason is not None:
        quote_claims.append(
            blocker_reply.reason in case.input and blocker_reply.reason == case.expected.reason
            if "reason" in fields
            else blocker_reply.reason in case.input
        )
    unsupported_assumptions = len(brief_reply.assumptions) if brief_reply else 0
    valid_references = set(notes)
    # This corpus uses automatic evidence only. A source reported by the provider must be supplied.
    raw_refs = replies[0].evidence_ids if len(replies) == 1 else []
    evidence_claims = (
        [name in supported_evidence for name in evidence_labels]
        if supported_evidence is not None
        else []
    )
    record_property(
        "planning",
        {
            "expected": fields,
            "observed": {key: actual[key] for key in fields},
            "checks": checks,
            "quality_failures": [key for key, passed in checks.items() if not passed],
            "provider": {
                "structured_response_valid": len(replies) == 1,
                "event": blocker_reply.event_type if blocker_reply else None,
                "requested_event_correct": (
                    blocker_reply is not None and blocker_reply.event_type == fields["event"]
                    if "event" in fields
                    else None
                ),
                "task_titles": raw_tasks if brief else None,
                "task_true_positives": len(set(raw_tasks) & set(case.expected.created_tasks))
                if brief
                else 0,
                "tasks_expected": len(case.expected.created_tasks) if brief else 0,
                "unsupported_assumptions": unsupported_assumptions,
                "fabricated_references": sum(ref not in valid_references for ref in raw_refs),
                "grounded_claims": sum(quote_claims) + sum(evidence_claims),
                "claims_evaluated": len(quote_claims)
                + len(evidence_claims)
                + unsupported_assumptions,
                "supported_evidence_labels": supported_evidence,
                "unsupported_evidence_links": len(evidence_claims) - sum(evidence_claims),
            },
            "timing_ms": timings,
            "usage": usage,
        },
    )


@pytest.mark.parametrize("task", ["Authentication", "Checkout"])
async def test_manual_vs_assisted(
    plan_database: Settings, record_property: Record, task: str
) -> None:
    """Replay two equivalent paths with prewritten inputs and real review endpoints."""
    results: dict[str, object] = {}
    modes = ("manual", "assisted") if task == "Authentication" else ("assisted", "manual")
    async with (
        browser(plan_database, log_level="WARNING", planning_evidence_mode="keyword") as manager,
        browser(plan_database, log_level="WARNING", planning_evidence_mode="keyword") as author,
    ):
        await register_and_login(manager)
        author_id = UUID((await register_and_login(author))["id"])
        for mode in modes:
            plan = await make_plan(manager, demo=True)
            await add_member(manager, plan.workspace, author_id, "contributor")
            initial = await official(manager, plan)
            report = f"{task} is blocked because the fixture is failing."
            evidence_id = (await note(author, plan, report))["current"]["id"]
            started = perf_counter()
            if mode == "assisted":
                draft = await mutate(
                    author,
                    "POST",
                    "/updates",
                    {"project_id": plan.project, "note": report},
                    key="workflow-draft",
                )
                assert draft.status_code == 201
                proposal = draft.json()["data"]["proposal_id"]
            else:
                manual = draft_payload(plan.tasks[task], status="blocked")
                manual["summary"] = report
                manual["sources"] = [{"document_version_id": evidence_id}]
                draft = await mutate(
                    author, "POST", f"{plan.path}/proposals", manual, key="workflow-draft"
                )
                assert draft.status_code == 201
                proposal = draft.json()["data"]["id"]
            path = f"/plans/{proposal}"
            validated = await validate(author, path)
            review = await mutate(author, "POST", f"{path}/submit", key="workflow-submit")
            assert review.status_code == 200 and review.json()["data"]["state"] == "in_review"
            author_ms = elapsed_ms(started)
            operation_correct = validated["operations"] == [
                {
                    "operation": "update_task",
                    "task_id": plan.tasks[task],
                    "changes": {"status": "blocked"},
                }
            ]
            sources = validated["sources"]
            evidence_complete = any(
                source["document_version_id"] == evidence_id for source in sources
            )
            assert await official(manager, plan) == initial
            started = perf_counter()
            applied = await write(manager, "POST", f"{path}/approve", version=initial[0])
            approval_ms = elapsed_ms(started)
            assert applied.status_code == 200
            final_version, final_graph = await official(manager, plan)
            assert final_version == initial[0] + 1
            assert [
                node["title"] for node in final_graph["nodes"] if node["status"] == "blocked"
            ] == [task]
            results[mode] = {
                "author_to_submission_ms": author_ms,
                "manager_approval_request_ms": approval_ms,
                "operation_correct": operation_correct,
                "corrections_required": int(not operation_correct) + int(not evidence_complete),
                "required_evidence_count": int(evidence_complete),
                "manager_decisions": 1,
            }
    record_property("workflow", results)
