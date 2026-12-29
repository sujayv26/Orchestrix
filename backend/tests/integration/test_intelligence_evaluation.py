"""Independent deterministic scores for fixed project questions and citation ranges."""

import asyncio
from collections.abc import Callable
from threading import Event

import pytest
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.intelligence import service
from app.models import Project
from app.plans.dependency_schemas import ProjectGraph
from app.plans.dependency_service import read_graph
from app.plans.schemas import PlanResult
from tests.integration.api_helpers import browser, write
from tests.integration.test_approval import official, submit
from tests.integration.test_evidence_planning import note
from tests.integration.test_github import Fixture, login
from tests.integration.test_github import github as github_fixture
from tests.integration.test_intelligence import block, sync
from tests.integration.test_proposals import make_plan

github = github_fixture
pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.mark.parametrize(
    ("question", "kind", "outcome", "expected_sources"),
    [
        ("What happens if Authentication remains blocked?", "impact", "answered", 2),
        ("Which tasks are blocked?", "blocked", "answered", 2),
        ("Why is Checkout potentially affected?", "why", "answered", 2),
        ("Which GitHub issues support this assessment?", "github", "answered", 1),
        ("What evidence supports Marketing?", "evidence", "insufficient", 0),
        ("What depends on it?", "impact", "clarify", 0),
    ],
    ids=["chain", "blocked", "why", "github", "gap", "ambiguous"],
)
async def test_question_labels(
    plan_database: Settings,
    github: Fixture,
    question: str,
    kind: str,
    outcome: str,
    expected_sources: int,
    record_property: Callable[[str, object], None],
) -> None:
    async with browser(plan_database) as owner:
        actor = await login(owner)
        plan = await make_plan(owner, demo=True)
        await block(owner, plan)
        await note(owner, plan, "Authentication requires a callback.")
        github.grant(plan, actor)
        await sync(owner, plan, github)
        before = await official(owner, plan)
        response = await write(owner, "POST", plan.path + "/questions", {"question": question})
        assert response.status_code == 200
        answer = response.json()["data"]
        structured = answer["interpretation"] == "offline_mock" and answer["kind"] == kind
        correct = answer["outcome"] == outcome and answer["project_version"] == before[0]
        paths = [[node["title"] for node in row["path"]] for row in answer["impacts"]]
        chain = ["Authentication", "Checkout", "Quality Assurance"]
        if kind == "blocked":
            correct &= [t["title"] for t in answer["tasks"]] == ["Authentication"]
        elif kind == "why":
            correct &= paths == [chain[:2]]
        elif kind == "impact" and outcome == "answered":
            correct &= paths == [chain[:2], chain] and answer["downstream_count"] == 2
        else:
            correct &= not paths
        refs = answer["evidence"]
        grounded = len(refs) == expected_sources
        if expected_sources:
            expected = (
                {"github_issue", "manual_note"} if expected_sources == 2 else {"github_issue"}
            )
            grounded &= {c["source_type"] for c in refs} == expected
        for ref in refs:
            url = f"/api/v1{plan.path}/documents/{ref['document_id']}/versions/"
            original = (await owner.get(url + ref["document_version_id"])).json()["data"]
            excerpt = original["content"][ref["excerpt_start"] : ref["excerpt_end"]]
            grounded &= original["version"] == ref["version"] and excerpt == ref["excerpt"]
            grounded &= "Authentication" in excerpt
            if ref["source_type"] == "github_issue":
                grounded &= ref["github"]["number"] == "42" and "OAuth" in excerpt
        record_property(
            "question_scores", {"intent": structured, "facts": correct, "grounding": grounded}
        )
        assert structured and correct and grounded
        assert await official(owner, plan) == before


async def test_consistent_snapshot(
    plan_database: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Commit a task edit between the version and graph reads on another connection."""
    entered, proceed = Event(), Event()
    read = read_graph

    def interleave(db: Session, project: Project) -> PlanResult[ProjectGraph]:
        entered.set()
        assert proceed.wait(timeout=15)
        return read(db, project)

    async with browser(plan_database) as owner:
        await login(owner)
        plan = await make_plan(owner, demo=True)
        await submit(owner, plan)
        monkeypatch.setattr(service, "read_graph", interleave)
        url = "/api/v1" + plan.path + "/reports"
        pending = asyncio.create_task(owner.get(url))
        try:
            assert await asyncio.to_thread(entered.wait, 10)
            await block(owner, plan)
        finally:
            proceed.set()
        old = (await pending).json()["data"]
        new = (await owner.get(url)).json()["data"]
        assert old["project_version"] == plan.version and old["statuses"]["blocked"] == 0
        assert new["project_version"] == plan.version + 1 and new["statuses"]["blocked"] == 1
        assert old["in_review"] == 1 and new["in_review"] == 0


async def test_branching_impact(plan_database: Settings) -> None:
    async with browser(plan_database) as owner:
        await login(owner)
        plan = await make_plan(owner, demo=True)
        await block(owner, plan)
        for offset, (source, target) in enumerate(
            [("Authentication", "Marketing"), ("Marketing", "Quality Assurance")], 1
        ):
            response = await write(
                owner,
                "POST",
                plan.path + "/dependencies",
                {
                    "prerequisite_task_id": plan.tasks[source],
                    "dependent_task_id": plan.tasks[target],
                },
                version=plan.version + offset,
            )
            assert response.status_code == 201
        report = (await owner.get("/api/v1" + plan.path + "/reports")).json()["data"]
        assert report["downstream_count"] == 3
        assert {row["task"]["title"] for row in report["impacts"]} == {
            "Marketing",
            "Checkout",
            "Quality Assurance",
        }
        changes = await write(
            owner, "POST", plan.path + "/questions", {"question": "What changed this week?"}
        )
        assert any(
            row["action"] == "dependency.created" and row["count"] == 4
            for row in changes.json()["data"]["activity"]
        )
