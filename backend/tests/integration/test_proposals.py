"""Proposal lifecycle, authorization, evidence and concurrency on PostgreSQL."""

import asyncio
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

import httpx
import pytest
from sqlalchemy import func, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models import TaskDependency, Workspace
from app.proposal_models import Document, DocumentVersion, Proposal, ProposalSource
from tests.integration.api_helpers import (
    add_member,
    browser,
    create_project,
    create_workspace,
    csrf_headers,
    register_and_login,
    wait_for_workspace_lock,
    write,
)

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@dataclass(frozen=True)
class Plan:
    workspace: UUID
    project: str
    tasks: dict[str, str]
    version: int

    @property
    def path(self) -> str:
        return f"/projects/{self.project}"


async def make_plan(
    client: httpx.AsyncClient, *, workspace: UUID | None = None, demo: bool = False
) -> Plan:
    if workspace is None:
        workspace = await create_workspace(client)
    project = (await create_project(client, workspace)).json()["data"]["id"]
    path = f"/projects/{project}"
    titles = (
        ("Authentication", "Checkout", "Quality Assurance", "Marketing")
        if demo
        else ("Authentication",)
    )
    version = 1
    tasks: dict[str, str] = {}
    for title in titles:
        response = await write(client, "POST", path + "/tasks", {"title": title}, version=version)
        assert response.status_code == 201, response.text
        tasks[title] = response.json()["data"]["id"]
        version += 1
    if demo:
        for prerequisite, dependent in (
            ("Authentication", "Checkout"),
            ("Checkout", "Quality Assurance"),
        ):
            response = await write(
                client,
                "POST",
                path + "/dependencies",
                {
                    "prerequisite_task_id": tasks[prerequisite],
                    "dependent_task_id": tasks[dependent],
                },
                version=version,
            )
            assert response.status_code == 201, response.text
            version += 1
    return Plan(workspace, project, tasks, version)


def draft_payload(task_id: str, **changes: object) -> dict[str, Any]:
    return {
        "proposal_type": "task_update",
        "title": "Review task update",
        "summary": "A proposed task change",
        "schema_version": 1,
        "operations": [{"operation": "update_task", "task_id": task_id, "changes": changes}],
    }


async def mutate(
    client: httpx.AsyncClient,
    method: str,
    path: str,
    payload: dict[str, Any] | None = None,
    *,
    key: str | None = None,
) -> httpx.Response:
    headers = await csrf_headers(client)
    if key is not None:
        headers["Idempotency-Key"] = key
    return await client.request(method, f"/api/v1{path}", json=payload, headers=headers)


def assert_error(response: httpx.Response, status: int, code: str) -> None:
    assert response.status_code == status, response.text
    assert response.json()["error"]["code"] == code, response.text


async def manual(client: httpx.AsyncClient, plan: Plan, *, title: str = "Hypothetical") -> str:
    response = await mutate(
        client,
        "POST",
        plan.path + "/proposals",
        draft_payload(plan.tasks["Authentication"], title=title),
        key=uuid4().hex,
    )
    assert response.status_code == 201, response.text
    return f"/plans/{response.json()['data']['id']}"


async def validate(
    client: httpx.AsyncClient, path: str, state: str = "validated"
) -> dict[str, Any]:
    response = await mutate(client, "POST", path + "/validate")
    assert response.status_code == 200, response.text
    data: dict[str, Any] = response.json()["data"]
    assert data["state"] == state, response.text
    return data


async def test_synthetic_blocker_is_reviewed_with_pinned_evidence_without_plan_writes(
    plan_database: Settings, plan_engine: Engine
) -> None:
    async with browser(plan_database) as owner:
        await register_and_login(owner)
        plan = await make_plan(owner, demo=True)
        task = plan.tasks["Authentication"]
        project_path = plan.path
        task_path = f"/api/v1{project_path}/tasks/{task}"
        before = (await owner.get(task_path)).json()
        payload = {"fixture": "authentication_blocker", "task_id": task}
        created = await mutate(owner, "POST", project_path + "/proposals", payload, key="fixture")
        assert created.status_code == 201, created.text
        draft = created.json()["data"]
        assert draft["base_version"] == plan.version and draft["state"] == "draft"
        source = draft["sources"][0]
        assert source["excerpt"].startswith("[Synthetic demo fixture]")
        assert source["version"] == 1
        duplicate = await mutate(owner, "POST", project_path + "/proposals", payload, key="fixture")
        assert duplicate.json()["data"]["id"] == draft["id"]
        after_key_reuse = await mutate(
            owner,
            "POST",
            project_path + "/proposals",
            draft_payload(task, status="blocked"),
            key="fixture",
        )
        assert_error(after_key_reuse, 409, "IDEMPOTENCY_KEY_CONFLICT")
        path = f"/plans/{draft['id']}"
        await validate(owner, path)
        result = await owner.get(f"/api/v1{path}/diff")
        comparison = result.json()["data"]["comparison"]
        assert comparison["differences"][0]["before"]["status"] == "todo"
        assert comparison["differences"][0]["after"]["status"] == "blocked"
        impact = comparison["impact"]
        assert impact["downstream_count"] == impact["potentially_at_risk_count"] == 2
        assert [item["title"] for item in impact["affected_tasks"]] == [
            "Checkout",
            "Quality Assurance",
        ]
        assert [item["status"] for item in impact["affected_tasks"]] == ["todo", "todo"]
        assert [step["title"] for step in impact["affected_tasks"][1]["dependency_path"]] == [
            "Authentication",
            "Checkout",
            "Quality Assurance",
        ]
        assert impact["schedule_assessment"] == {"status": "not_assessed"}
        submitted = await mutate(owner, "POST", path + "/submit", key="review")
        assert submitted.status_code == 200, submitted.text
        assert submitted.json()["data"]["state"] == "in_review"
        assert submitted.json()["data"]["entered_review_at"]
        replay = await mutate(owner, "POST", path + "/submit", key="review")
        assert replay.json() == submitted.json()
        assert_error(
            await mutate(owner, "POST", path + "/submit", key="another"),
            409,
            "INVALID_PROPOSAL_STATE",
        )
        assert_error(
            await mutate(owner, "PATCH", path, {"sources": []}), 409, "INVALID_PROPOSAL_STATE"
        )
        assert (await owner.get(task_path)).json() == before
        assert (await owner.get(f"/api/v1{project_path}")).json()["data"]["version"] == plan.version
        audit = await owner.get(
            f"/api/v1{project_path}/audit", params={"action": "proposal.submitted"}
        )
        entries = audit.json()["data"]
        assert len(entries) == 1
        assert (
            entries[0]["project_version_before"]
            == entries[0]["project_version_after"]
            == plan.version
        )

        with Session(plan_engine) as db, db.begin():
            document = db.get(Document, UUID(source["document_id"]))
            assert document is not None
            db.add(
                DocumentVersion(
                    project_id=document.project_id,
                    document_id=document.id,
                    version=2,
                    content="Different synthetic revision",
                    content_hash="different",
                    created_by=document.created_by,
                )
            )
            assert db.scalar(select(func.count()).select_from(TaskDependency)) == 2
        retained = (await owner.get(f"/api/v1{path}/diff")).json()["data"]
        assert retained["comparison"] == comparison and retained["sources"] == [source]
        with Session(plan_engine) as db, db.begin():
            document = db.get(Document, UUID(source["document_id"]))
            assert document is not None
            document.archived_at = datetime.now(UTC)
        replay_data = (await mutate(owner, "POST", path + "/submit", key="review")).json()["data"]
        assert replay_data["sources"] == [] and replay_data["unavailable_required_sources"] == 1
        assert source["excerpt"] not in (await owner.get(f"/api/v1{path}/diff")).text


async def test_invalid_draft_can_be_corrected_and_refresh_preserves_reviewed_diff(
    plan_database: Settings,
) -> None:
    async with browser(plan_database) as owner:
        await register_and_login(owner)
        plan = await make_plan(owner)
        task = plan.tasks["Authentication"]
        payload = draft_payload(str(uuid4()), status="blocked")
        expired = await mutate(owner, "POST", plan.path + "/proposals", payload)
        assert_error(expired, 422, "MISSING_IDEMPOTENCY_KEY")
        malformed = await mutate(
            owner,
            "POST",
            plan.path + "/proposals",
            {
                **payload,
                "operations": [{"operation": "arbitrary", "sql": "invalid test payload"}],
            },
            key="invalid-schema",
        )
        assert_error(malformed, 422, "VALIDATION_ERROR")
        result = await mutate(owner, "POST", plan.path + "/proposals", payload, key="correctable")
        assert result.status_code == 201, result.text
        path = f"/plans/{result.json()['data']['id']}"
        invalid = await validate(owner, path, "invalid")
        assert invalid["validation_issues"][0]["code"] == "INVALID_TASK_REFERENCE"
        replacement = draft_payload(task, status="in_progress")["operations"]
        corrected = await mutate(owner, "PATCH", path, {"operations": replacement})
        assert corrected.json()["data"]["state"] == "draft"
        await validate(owner, path)
        assert (await mutate(owner, "PATCH", path, {"title": "Revised title"})).json()["data"][
            "state"
        ] == "draft"
        await validate(owner, path)
        decision = await mutate(owner, "POST", path + "/submit", key="review")
        assert decision.json()["data"]["state"] == "in_review"
        original = (await owner.get(f"/api/v1{path}/diff")).json()["data"]
        edited = await write(
            owner, "PATCH", f"{plan.path}/tasks/{task}", {"status": "blocked"}, version=plan.version
        )
        assert edited.status_code == 200
        assert_error(
            await mutate(owner, "PATCH", path, {"title": "Forbidden correction"}),
            409,
            "STALE_PROPOSAL",
        )
        old = (await owner.get(f"/api/v1{path}/diff")).json()["data"]
        assert old["state"] == "stale" and old["historical"]
        assert old["comparison"] == original["comparison"]
        candidate = await mutate(owner, "POST", path + "/refresh", key="fresh")
        assert candidate.status_code == 201, candidate.text
        successor = candidate.json()["data"]
        assert successor["predecessor_proposal_id"] == decision.json()["data"]["id"]
        assert successor["id"] != successor["predecessor_proposal_id"]
        assert successor["state"] == "draft" and successor["base_version"] == plan.version + 1
        successor_path = f"/plans/{successor['id']}"
        assert_error(
            await mutate(owner, "POST", successor_path + "/submit", key="too-early"),
            409,
            "INVALID_PROPOSAL_STATE",
        )
        refreshed = (await owner.get(f"/api/v1{successor_path}/diff")).json()["data"]["comparison"]
        assert refreshed["differences"][0]["before"]["status"] == "blocked"
        replay = await mutate(owner, "POST", path + "/refresh", key="fresh")
        assert replay.json()["data"]["id"] == successor["id"]
        filtered = await owner.get(f"/api/v1{plan.path}/proposals", params={"state": "stale"})
        assert [item["id"] for item in filtered.json()["data"]] == [
            successor["predecessor_proposal_id"]
        ]


async def test_permissions_scoped_references_and_revocation(plan_database: Settings) -> None:
    async with (
        browser(plan_database) as owner,
        browser(plan_database) as contributor,
        browser(plan_database) as viewer,
        browser(plan_database) as outsider,
    ):
        await register_and_login(owner)
        member_id = UUID((await register_and_login(contributor))["id"])
        viewer_id = UUID((await register_and_login(viewer))["id"])
        await register_and_login(outsider)
        plan = await make_plan(owner)
        different = await make_plan(outsider)
        task = plan.tasks["Authentication"]
        await add_member(owner, plan.workspace, member_id, "contributor")
        await add_member(owner, plan.workspace, viewer_id, "viewer")
        path = await manual(owner, plan)
        assert_error(await outsider.get(f"/api/v1{path}"), 404, "RESOURCE_NOT_FOUND")
        assert_error(await viewer.get(f"/api/v1{path}"), 403, "ACCESS_DENIED")
        assert_error(await contributor.get(f"/api/v1{path}"), 404, "RESOURCE_NOT_FOUND")
        assert_error(
            await mutate(
                viewer,
                "POST",
                plan.path + "/proposals",
                draft_payload(task, title="Viewer"),
                key="viewer",
            ),
            403,
            "ACCESS_DENIED",
        )
        assert_error(await owner.post(f"/api/v1{path}/validate"), 403, "CSRF_REJECTED")
        other = await mutate(
            outsider,
            "POST",
            different.path + "/proposals",
            {
                "fixture": "authentication_blocker",
                "task_id": different.tasks["Authentication"],
            },
            key="other",
        )
        foreign_source = other.json()["data"]["sources"][0]["document_version_id"]
        bad_evidence = draft_payload(task, status="blocked")
        bad_evidence["sources"] = [{"document_version_id": foreign_source}]
        denied = await mutate(
            contributor, "POST", plan.path + "/proposals", bad_evidence, key="cross-source"
        )
        assert_error(denied, 422, "INVALID_SOURCE_REFERENCE")
        cross_task = await mutate(
            contributor,
            "POST",
            plan.path + "/proposals",
            draft_payload(
                different.tasks["Authentication"],
                status="blocked",
            ),
            key="cross-task",
        )
        assert cross_task.status_code == 201, cross_task.text
        invalid = await validate(
            contributor, f"/plans/{cross_task.json()['data']['id']}", "invalid"
        )
        assert invalid["validation_issues"][0]["code"] == "INVALID_TASK_REFERENCE"

        await validate(owner, path)
        assert (
            await mutate(owner, "POST", path + "/submit", key="owner-submit")
        ).status_code == 200
        assert (await contributor.get(f"/api/v1{path}")).status_code == 200
        assert_error(
            await mutate(contributor, "PATCH", path, {"title": "Wrong owner"}), 403, "ACCESS_DENIED"
        )
        owned = await manual(contributor, plan)
        assert (await validate(contributor, owned))["state"] == "validated"
        assert (await mutate(contributor, "POST", owned + "/submit", key="member-submit")).json()[
            "data"
        ]["state"] == "in_review"
        assert (
            await write(owner, "DELETE", f"/workspaces/{plan.workspace}/members/{member_id}")
        ).status_code == 204
        assert_error(
            await mutate(contributor, "POST", owned + "/submit", key="member-submit"),
            404,
            "RESOURCE_NOT_FOUND",
        )


async def test_archived_resources_and_scheduling_outcomes(plan_database: Settings) -> None:
    async with browser(plan_database) as owner:
        await register_and_login(owner)
        plan = await make_plan(owner)
        task = plan.tasks["Authentication"]
        payload = draft_payload(task, duration_minutes=30)
        payload["proposal_type"] = "schedule_adjustment"
        created = await mutate(owner, "POST", plan.path + "/proposals", payload, key="schedule")
        invalid = await validate(owner, f"/plans/{created.json()['data']['id']}", "invalid")
        assert invalid["validation_issues"][0]["code"] == "UNSUPPORTED_SCHEDULE_ADJUSTMENT"
        assert (
            await write(owner, "DELETE", f"{plan.path}/tasks/{task}", version=plan.version)
        ).status_code == 204
        path = await manual(owner, plan)
        invalid = await validate(owner, path, "invalid")
        assert invalid["validation_issues"][0]["code"] == "INVALID_TASK_REFERENCE"
        assert (
            await write(owner, "DELETE", plan.path, version=plan.version + 1)
        ).status_code == 204
        assert_error(await mutate(owner, "PATCH", path, {"title": "No"}), 409, "PROJECT_ARCHIVED")
        assert_error(
            await mutate(owner, "POST", plan.path + "/proposals", payload, key="archived"),
            409,
            "PROJECT_ARCHIVED",
        )


async def test_linked_revisions_preserve_legacy_reviewed_payloads(
    plan_database: Settings, plan_engine: Engine
) -> None:
    async with browser(plan_database) as owner:
        await register_and_login(owner)
        plan = await make_plan(owner)
        task = plan.tasks["Authentication"]
        path = await manual(owner, plan)
        await validate(owner, path)
        await mutate(owner, "POST", path + "/submit", key="review")
        reviewed = (await owner.get(f"/api/v1{path}/diff")).json()["data"]["comparison"]
        predecessor = path.removeprefix("/plans/")
        with Session(plan_engine) as db, db.begin():
            original = db.get(Proposal, UUID(predecessor))
            assert original is not None and original.entered_review_at is not None
            original.state = "changes_requested"
        correction = draft_payload(task, status="blocked")
        revised = await mutate(owner, "POST", path + "/revisions", correction, key="corrected")
        assert revised.status_code == 201, revised.text
        successor = revised.json()["data"]
        assert successor["state"] == "draft" and successor["predecessor_proposal_id"] == predecessor
        assert successor["base_version"] == plan.version
        assert (await owner.get(f"/api/v1{path}/diff")).json()["data"]["comparison"] == reviewed
        with Session(plan_engine) as db, db.begin():
            original = db.get(Proposal, UUID(predecessor))
            assert original is not None
            original.state = "invalid"
        assert_error(
            await mutate(owner, "PATCH", path, {"title": "Forbidden"}),
            409,
            "INVALID_PROPOSAL_STATE",
        )
        linked = await mutate(
            owner,
            "POST",
            plan.path + "/proposals",
            {
                **correction,
                "predecessor_proposal_id": predecessor,
            },
            key="manual-correction",
        )
        assert linked.status_code == 201, linked.text
        assert linked.json()["data"]["predecessor_proposal_id"] == predecessor
        assert linked.json()["data"]["state"] == "draft"


async def test_combined_temporary_edges_validate_without_changing_official_graph(
    plan_database: Settings,
) -> None:
    async with browser(plan_database) as owner:
        await register_and_login(owner)
        plan = await make_plan(owner, demo=True)
        auth, checkout, qa, _ = plan.tasks.values()
        graph_path = f"/api/v1{plan.path}/graph"
        before = (await owner.get(graph_path)).json()
        payload = {
            "proposal_type": "initial_project_plan",
            "title": "Extend the checkout plan",
            "summary": "Hypothetical next task and dependencies",
            "operations": [
                {
                    "operation": "create_task",
                    "temporary_id": "temp:release",
                    "task": {"title": "Release"},
                },
                {
                    "operation": "add_dependency",
                    "prerequisite_task_id": qa,
                    "dependent_task_id": "temp:release",
                },
                {
                    "operation": "add_dependency",
                    "prerequisite_task_id": "temp:release",
                    "dependent_task_id": auth,
                },
            ],
        }
        created = await mutate(owner, "POST", plan.path + "/proposals", payload, key="add-release")
        assert created.status_code == 201, created.text
        path = f"/plans/{created.json()['data']['id']}"
        invalid = await validate(owner, path, "invalid")
        assert invalid["validation_issues"][0]["code"] == "CIRCULAR_DEPENDENCY"
        fixed = [
            payload["operations"][0],
            {
                "operation": "add_dependency",
                "prerequisite_task_id": checkout,
                "dependent_task_id": "temp:release",
            },
        ]
        assert (await mutate(owner, "PATCH", path, {"operations": fixed})).status_code == 200
        await validate(owner, path)
        diff = (await owner.get(f"/api/v1{path}/diff")).json()["data"]["comparison"]["differences"]
        assert diff[0]["before"] is None and diff[0]["after"]["temporary_id"] == "temp:release"
        assert diff[1]["after"]["dependent_task_id"] == "temp:release"
        submitted = await mutate(owner, "POST", path + "/submit", key="submit-multi")
        assert submitted.json()["data"]["state"] == "in_review"
        assert (await owner.get(graph_path)).json() == before


async def test_submit_revalidates_assignee_when_membership_changes_without_plan_write(
    plan_database: Settings,
) -> None:
    async with browser(plan_database) as owner, browser(plan_database) as member:
        await register_and_login(owner)
        assignee = UUID((await register_and_login(member))["id"])
        plan = await make_plan(owner)
        await add_member(owner, plan.workspace, assignee, "contributor")
        task = plan.tasks["Authentication"]
        created = await mutate(
            owner,
            "POST",
            plan.path + "/proposals",
            draft_payload(task, assigned_to=str(assignee)),
            key="assign",
        )
        assert created.status_code == 201, created.text
        path = f"/plans/{created.json()['data']['id']}"
        await validate(owner, path)
        revoked = await write(owner, "DELETE", f"/workspaces/{plan.workspace}/members/{assignee}")
        assert revoked.status_code == 204
        result = await mutate(owner, "POST", path + "/submit", key="revalidate-assignee")
        assert result.status_code == 200, result.text
        data = result.json()["data"]
        assert data["state"] == "invalid" and data["entered_review_at"] is None
        assert data["validation_issues"][0]["code"] == "INELIGIBLE_ASSIGNEE"
        assert result.json()["meta"]["project_version"] == plan.version
        official = await owner.get(f"/api/v1{plan.path}/tasks/{task}")
        assert official.json()["data"]["assigned_to"] is None


@pytest.mark.parametrize("scenario", ["edit_submit", "project_validate", "duplicate_request"])
async def test_proposal_concurrency_uses_project_boundary(
    plan_database: Settings,
    plan_engine: Engine,
    scenario: str,
) -> None:
    async with browser(plan_database) as owner:
        await register_and_login(owner)
        plan = await make_plan(owner)
        path = await manual(owner, plan, title="Original proposed title")
        if scenario == "edit_submit":
            await validate(owner, path)
        headers = await csrf_headers(owner)
        task = plan.tasks["Authentication"]
        with Session(plan_engine) as blocker, blocker.begin():
            blocker.execute(
                select(Workspace.id).where(Workspace.id == plan.workspace).with_for_update()
            )
            if scenario == "edit_submit":
                first = asyncio.create_task(
                    owner.patch(
                        f"/api/v1{path}",
                        json={"title": "Changed draft"},
                        headers=headers,
                    )
                )
                second = asyncio.create_task(
                    owner.post(
                        f"/api/v1{path}/submit",
                        headers={**headers, "Idempotency-Key": "queued-submit"},
                    )
                )
            elif scenario == "project_validate":
                first = asyncio.create_task(
                    owner.patch(
                        f"/api/v1{plan.path}/tasks/{task}",
                        json={"title": "Committed edit"},
                        headers={**headers, "X-Expected-Project-Version": str(plan.version)},
                    )
                )
                second = asyncio.create_task(owner.post(f"/api/v1{path}/validate", headers=headers))
            else:
                payload = {
                    "fixture": "authentication_blocker",
                    "task_id": task,
                }
                idempotent_headers = {**headers, "Idempotency-Key": "same-key"}
                first = asyncio.create_task(
                    owner.post(
                        f"/api/v1{plan.path}/proposals",
                        headers=idempotent_headers,
                        json=payload,
                    )
                )
                await wait_for_workspace_lock(plan_engine, 1)
                replay = await owner.post(
                    f"/api/v1{plan.path}/proposals",
                    headers=idempotent_headers,
                    json=payload,
                )
                assert_error(replay, 409, "REQUEST_IN_PROGRESS")
                second = first
            await wait_for_workspace_lock(plan_engine, 1 if scenario == "duplicate_request" else 2)
        left, right = await asyncio.gather(first, second)
        status = (await owner.get(f"/api/v1{path}")).json()["data"]
        if scenario == "edit_submit":
            assert sorted([left.status_code, right.status_code]) == [200, 409]
            if right.status_code == 200:
                assert status["state"] == "in_review" and status["title"] == "Review task update"
            else:
                assert status["state"] == "draft" and status["title"] == "Changed draft"
        elif scenario == "project_validate":
            assert left.status_code == 200 and right.status_code in (200, 409)
            assert status["state"] == "stale" and status["base_version"] == plan.version
            current = (await owner.get(f"/api/v1{path}/diff")).json()["data"]
            assert current["historical"] and current["project_version"] == plan.version + 1
        else:
            assert left.status_code == 201, left.text
            with Session(plan_engine) as db:
                assert db.scalar(select(func.count()).select_from(Document)) == 1
                assert db.scalar(select(func.count()).select_from(ProposalSource)) == 1


async def test_native_review_snapshot_preserves_proposal_and_decision_visibility(
    plan_database: Settings,
) -> None:
    async with (
        browser(plan_database) as manager,
        browser(plan_database) as author,
        browser(plan_database) as peer,
        browser(plan_database) as viewer,
        browser(plan_database) as outsider,
    ):
        await register_and_login(manager)
        author_id = UUID((await register_and_login(author))["id"])
        peer_id = UUID((await register_and_login(peer))["id"])
        viewer_id = UUID((await register_and_login(viewer))["id"])
        await register_and_login(outsider)
        plan = await make_plan(manager)
        other = await make_plan(manager, workspace=plan.workspace)
        await add_member(manager, plan.workspace, author_id, "contributor")
        await add_member(manager, plan.workspace, peer_id, "contributor")
        await add_member(manager, plan.workspace, viewer_id, "viewer")

        path = await manual(author, plan)
        proposal_id = path.split("/")[-1]
        snapshot = f"/api/v1{plan.path}/proposals/{proposal_id}/review"
        queued = await manager.get(f"/api/v1{plan.path}/proposals")
        assert queued.json()["data"][0]["author_name"] == "Test User"
        assert_error(await peer.get(snapshot), 404, "RESOURCE_NOT_FOUND")
        assert_error(await viewer.get(snapshot), 403, "ACCESS_DENIED")
        assert_error(await outsider.get(snapshot), 404, "RESOURCE_NOT_FOUND")
        assert_error(
            await manager.get(f"/api/v1{other.path}/proposals/{proposal_id}/review"),
            404,
            "RESOURCE_NOT_FOUND",
        )

        await validate(author, path)
        submitted = await mutate(author, "POST", path + "/submit", key="native-snapshot-submit")
        assert submitted.json()["data"]["state"] == "in_review"
        rejected = await mutate(manager, "POST", path + "/reject", {"reason": "Needs a test."})
        assert rejected.status_code == 200
        native = (await author.get(snapshot)).json()["data"]
        assert native["proposal"]["state"] == native["diff"]["state"] == "rejected"
        assert native["diff"]["historical"] is True
        assert native["diff"]["comparison"]["differences"][0]["before"]["title"] == "Authentication"
        assert native["review_decision"]["reason"] == "Needs a test."
        assert (await peer.get(snapshot)).json()["data"]["review_decision"] is None
