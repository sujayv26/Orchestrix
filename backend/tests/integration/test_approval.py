"""Exercise review decisions through real PostgreSQL transactions and authenticated HTTP."""

import asyncio
from datetime import UTC, datetime
from hashlib import sha256
from typing import Any
from uuid import UUID, uuid4

import httpx
import pytest
from sqlalchemy import func, select, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models import Membership, Project, TaskDependency, Workspace
from app.proposal_models import (
    ApprovalDecision,
    Document,
    DocumentVersion,
    Proposal,
    ProposalSource,
)
from app.workspace_models import WorkspaceAuditEvent
from tests.integration.api_helpers import (
    add_member,
    browser,
    create_workspace,
    csrf_headers,
    register_and_login,
    wait_for_workspace_lock,
    write,
)
from tests.integration.test_proposals import (
    Plan,
    assert_error,
    draft_payload,
    make_plan,
    mutate,
    validate,
)

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


async def submit(
    client: httpx.AsyncClient, plan: Plan, payload: dict[str, Any] | None = None
) -> tuple[str, dict[str, Any]]:
    if payload is None:
        payload = draft_payload(plan.tasks["Authentication"], status="blocked")
    created = await mutate(client, "POST", f"{plan.path}/proposals", payload, key=uuid4().hex)
    assert created.status_code == 201, created.text
    path = f"/plans/{created.json()['data']['id']}"
    await validate(client, path)
    response = await mutate(client, "POST", f"{path}/submit", key=uuid4().hex)
    assert response.status_code == 200, response.text
    reviewed: dict[str, Any] = response.json()["data"]
    assert reviewed["state"] == "in_review", response.text
    return path, reviewed


async def official(client: httpx.AsyncClient, plan: Plan) -> tuple[int, dict[str, Any]]:
    response = await client.get(f"/api/v1{plan.path}/graph")
    assert response.status_code == 200, response.text
    return response.json()["meta"]["project_version"], response.json()["data"]


def counts(engine: Engine, plan: Plan) -> tuple[int, int]:
    with Session(engine) as db:
        decisions = db.scalar(
            select(func.count())
            .select_from(ApprovalDecision)
            .where(ApprovalDecision.project_id == UUID(plan.project))
        )
        audits = db.scalar(
            select(func.count())
            .select_from(WorkspaceAuditEvent)
            .where(
                WorkspaceAuditEvent.project_id == UUID(plan.project),
                WorkspaceAuditEvent.action == "proposal.applied",
            )
        )
        assert decisions is not None and audits is not None
        return decisions, audits


async def test_blocker_applies_and_retry_returns_original_outcome(
    plan_database: Settings, plan_engine: Engine
) -> None:
    async with browser(plan_database) as manager, browser(plan_database) as author:
        reviewer_id = (await register_and_login(manager))["id"]
        author_id = UUID((await register_and_login(author))["id"])
        plan = await make_plan(manager, demo=True)
        await add_member(manager, plan.workspace, author_id, "contributor")
        before = await official(manager, plan)
        assert before[0] == 7 and len(before[1]["edges"]) == 2
        task = plan.tasks["Authentication"]
        path, reviewed = await submit(
            author, plan, {"fixture": "authentication_blocker", "task_id": task}
        )
        assert await official(manager, plan) == before
        applied = await write(manager, "POST", f"{path}/approve", version=7)
        assert applied.status_code == 200, applied.text
        data = applied.json()["data"]
        assert (data["state"], data["previous_version"], data["project_version"]) == (
            "applied",
            7,
            8,
        )
        assert data["review_decision"]["decided_by"] == reviewer_id
        assert data["review_decision"]["decision"] == "approved"
        assert applied.headers["X-Project-Version"] == "8"
        version, graph = await official(manager, plan)
        assert version == 8 and graph["edges"] == before[1]["edges"]
        assert {node["title"]: node["status"] for node in graph["nodes"]} == {
            "Authentication": "blocked",
            "Checkout": "todo",
            "Quality Assurance": "todo",
            "Marketing": "todo",
        }
        result = await manager.get(f"/api/v1{plan.path}/tasks/{task}/impact")
        assert result.status_code == 200, result.text
        impact = result.json()["data"]
        assert [item["title"] for item in impact["affected_tasks"]] == [
            "Checkout",
            "Quality Assurance",
        ]
        assert impact["potentially_at_risk_count"] == 2
        audit = await manager.get(
            f"/api/v1{plan.path}/audit", params={"action": "proposal.applied"}
        )
        (event,) = audit.json()["data"]
        assert event["id"] == data["audit_event_id"]
        assert event["proposal_id"] == reviewed["id"]
        assert event["actor_id"] == reviewer_id and event["workspace_id"] == str(plan.workspace)
        assert event["project_id"] == plan.project
        assert event["decision_id"] == data["review_decision"]["id"]
        assert event["correlation_id"] == applied.headers["X-Correlation-ID"]
        assert (event["project_version_before"], event["project_version_after"]) == (7, 8)
        assert event["operations"][0]["entity_id"] == task
        assert event["operations"][0]["before"]["status"] == "todo"
        assert event["operations"][0]["after"]["status"] == "blocked"
        assert counts(plan_engine, plan) == (1, 1)
        replay = await write(manager, "POST", f"{path}/approve", version=7)
        assert replay.json() == applied.json()
        assert await official(manager, plan) == (version, graph)
        manual = await write(
            manager, "PATCH", f"{plan.path}/tasks/{task}", {"priority": "high"}, version=8
        )
        assert manual.status_code == 200 and manual.headers["X-Project-Version"] == "9"
        replay_later = await write(manager, "POST", f"{path}/approve", version=7)
        assert replay_later.json() == applied.json()
        assert counts(plan_engine, plan) == (1, 1)


async def combined_payload(client: httpx.AsyncClient, plan: Plan) -> dict[str, Any]:
    _, graph = await official(client, plan)
    task = plan.tasks["Authentication"]
    first_edge = next(edge for edge in graph["edges"] if edge["source"] == task)
    payload = draft_payload(task, status="completed")
    payload["operations"][:0] = [
        {
            "operation": "add_dependency",
            "prerequisite_task_id": "temp:new",
            "dependent_task_id": plan.tasks["Checkout"],
        },
        {"operation": "create_task", "temporary_id": "temp:new", "task": {"title": "New task"}},
    ]
    payload["operations"] += [
        {"operation": "archive_task", "task_id": plan.tasks["Quality Assurance"]},
        {"operation": "remove_dependency", "dependency_id": first_edge["id"]},
    ]
    return payload


async def test_all_operations_persist_resolved_ids(
    plan_database: Settings, plan_engine: Engine
) -> None:
    async with browser(plan_database) as manager:
        await register_and_login(manager)
        plan = await make_plan(manager, demo=True)
        payload = await combined_payload(manager, plan)
        path, reviewed = await submit(manager, plan, payload)
        result = await write(manager, "POST", f"{path}/approve", version=plan.version)
        assert result.status_code == 200, result.text
        new_task = result.json()["data"]["resolved_task_ids"]["temp:new"]
        redeclared = await write(manager, "POST", f"{path}/approve", version=plan.version)
        assert redeclared.json() == result.json()
        assert counts(plan_engine, plan) == (1, 1)
        version, graph = await official(manager, plan)
        assert version == plan.version + 1
        (edge,) = graph["edges"]
        assert (edge["source"], edge["target"]) == (new_task, plan.tasks["Checkout"])
        assert sum(node["title"] == "New task" for node in graph["nodes"]) == 1
        assert "Quality Assurance" not in {node["title"] for node in graph["nodes"]}
        task = await manager.get(f"/api/v1{plan.path}/tasks/{plan.tasks['Authentication']}")
        assert task.json()["data"]["completed_at"] is not None
        persisted = (await manager.get(f"/api/v1{path}")).json()["data"]
        assert persisted["operations"] == reviewed["operations"]
        assert persisted["applied_at"] and persisted["applied_version"] == version
        with Session(plan_engine) as db:
            assert db.scalar(select(func.count()).select_from(TaskDependency)) == 2


async def test_manager_decisions_revisions_and_no_op(
    plan_database: Settings, plan_engine: Engine
) -> None:
    async with browser(plan_database) as manager, browser(plan_database) as author:
        await register_and_login(manager)
        contributor = UUID((await register_and_login(author))["id"])
        plan = await make_plan(manager)
        await add_member(manager, plan.workspace, contributor, "contributor")
        before = await official(manager, plan)
        rejected_path, rejected_review = await submit(author, plan)
        for bad in ({}, {"reason": " \t "}, {"reason": "x", "project_id": plan.project}):
            assert_error(
                await mutate(manager, "POST", f"{rejected_path}/reject", bad),
                422,
                "VALIDATION_ERROR",
            )
        reason = {"reason": "Insufficient evidence"}
        rejection = await mutate(manager, "POST", f"{rejected_path}/reject", reason)
        assert rejection.status_code == 200, rejection.text
        rejected = rejection.json()["data"]
        assert (
            rejected["state"] == "rejected"
            and rejected["operations"] == rejected_review["operations"]
        )
        assert rejected["review_decision"]["reason"] == reason["reason"]
        assert rejected["review_decision"]["reviewed_project_version"] == plan.version
        retry = await mutate(
            manager, "POST", f"{rejected_path}/reject", {"reason": " Insufficient evidence "}
        )
        assert retry.json() == rejection.json()
        for route, body in (
            ("reject", {"reason": "Other reason"}),
            ("request-changes", reason),
            ("approve", None),
        ):
            response = await write(
                manager, "POST", f"{rejected_path}/{route}", body, version=plan.version
            )
            assert_error(response, 409, "PROPOSAL_ALREADY_REVIEWED")
        changes_path, original = await submit(author, plan)
        response = await mutate(manager, "POST", f"{changes_path}/request-changes", reason)
        assert response.status_code == 200, response.text
        changed = response.json()["data"]
        assert (
            changed["state"] == "changes_requested"
            and changed["operations"] == original["operations"]
        )
        assert changed["review_decision"]["reason"] == reason["reason"]
        assert_error(
            await write(manager, "POST", f"{changes_path}/approve", version=plan.version),
            409,
            "PROPOSAL_ALREADY_REVIEWED",
        )
        revision = await mutate(
            author,
            "POST",
            f"{changes_path}/revisions",
            draft_payload(plan.tasks["Authentication"], status="todo"),
            key="new-revision",
        )
        assert revision.status_code == 201, revision.text
        successor = revision.json()["data"]
        assert (
            successor["id"] != original["id"]
            and successor["predecessor_proposal_id"] == original["id"]
        )
        successor_path = f"/plans/{successor['id']}"
        assert_error(
            await write(manager, "POST", f"{successor_path}/approve", version=plan.version),
            409,
            "INVALID_PROPOSAL_STATE",
        )
        await validate(author, successor_path)
        submitted = await mutate(author, "POST", f"{successor_path}/submit", key="submit-revision")
        assert submitted.json()["data"]["state"] == "in_review"
        assert_error(
            await write(manager, "POST", f"{successor_path}/approve", version=plan.version),
            409,
            "NO_MEANINGFUL_PROPOSAL_CHANGES",
        )
        assert await official(manager, plan) == before
        assert counts(plan_engine, plan) == (2, 0)
        revised = await mutate(
            author,
            "POST",
            f"{changes_path}/revisions",
            draft_payload(plan.tasks["Authentication"], status="blocked"),
            key="corrected-revision",
        )
        assert revised.status_code == 201, revised.text
        new_path = f"/plans/{revised.json()['data']['id']}"
        await validate(author, new_path)
        result = await mutate(author, "POST", f"{new_path}/submit", key="submit-correction")
        assert result.json()["data"]["state"] == "in_review"
        applied = await write(manager, "POST", f"{new_path}/approve", version=plan.version)
        assert applied.status_code == 200 and applied.json()["data"]["state"] == "applied"
        assert counts(plan_engine, plan) == (3, 1)


async def test_security_and_review_preconditions(
    plan_database: Settings, plan_engine: Engine
) -> None:
    async with (
        browser(plan_database) as owner,
        browser(plan_database) as manager,
        browser(plan_database) as contributor,
        browser(plan_database) as viewer,
        browser(plan_database) as outsider,
        browser(plan_database) as anonymous,
    ):
        await register_and_login(owner)
        manager_id = UUID((await register_and_login(manager))["id"])
        contributor_id = UUID((await register_and_login(contributor))["id"])
        viewer_id = UUID((await register_and_login(viewer))["id"])
        await register_and_login(outsider)
        plan = await make_plan(owner)
        await create_workspace(outsider)
        for user, role in (
            (manager_id, "manager"),
            (contributor_id, "contributor"),
            (viewer_id, "viewer"),
        ):
            await add_member(owner, plan.workspace, user, role)
        path, _ = await submit(contributor, plan)
        for client, code, status in (
            (anonymous, "AUTHENTICATION_REQUIRED", 401),
            (contributor, "ACCESS_DENIED", 403),
            (viewer, "ACCESS_DENIED", 403),
            (outsider, "RESOURCE_NOT_FOUND", 404),
        ):
            for route in ("approve", "reject", "request-changes"):
                assert_error(
                    await write(
                        client,
                        "POST",
                        f"{path}/{route}",
                        {"reason": "Outside role"} if route != "approve" else None,
                        version=plan.version,
                    ),
                    status,
                    code,
                )
        assert_error(
            await manager.post(
                f"/api/v1{path}/approve", headers={"X-Expected-Project-Version": str(plan.version)}
            ),
            403,
            "CSRF_REJECTED",
        )
        for key in (
            "project_id",
            "actor_id",
            "reviewer_id",
            "base_version",
            "operations",
            "sources",
        ):
            forged = await write(
                manager, "POST", f"{path}/approve", {key: "override"}, version=plan.version
            )
            assert_error(forged, 422, "VALIDATION_ERROR")
            assert "override" not in forged.text
        for version, status, error in (
            (None, 422, "MISSING_PROJECT_VERSION"),
            ("zero", 422, "INVALID_PROJECT_VERSION"),
            (plan.version + 1, 409, "VERSION_CONFLICT"),
        ):
            assert_error(
                await write(manager, "POST", f"{path}/approve", version=version), status, error
            )
        first = await write(manager, "POST", f"{path}/approve", version=plan.version)
        assert first.status_code == 200, first.text
        assert_error(
            await write(owner, "POST", f"{path}/approve", version=plan.version),
            409,
            "PROPOSAL_ALREADY_REVIEWED",
        )
        revoked = await write(owner, "DELETE", f"/workspaces/{plan.workspace}/members/{manager_id}")
        assert revoked.status_code == 204, revoked.text
        assert_error(
            await write(manager, "POST", f"{path}/approve", version=plan.version),
            404,
            "RESOURCE_NOT_FOUND",
        )
        assert counts(plan_engine, plan) == (1, 1)


@pytest.mark.parametrize(
    "scenario", ["identical", "different", "manual", "reject", "request-changes"]
)
async def test_competing_reviews_use_one_project_boundary(
    plan_database: Settings, plan_engine: Engine, scenario: str
) -> None:
    async with browser(plan_database) as manager, browser(plan_database) as second:
        await register_and_login(manager)
        second_id = UUID((await register_and_login(second))["id"])
        plan = await make_plan(manager)
        await add_member(manager, plan.workspace, second_id, "manager")
        first_path, _ = await submit(manager, plan)
        other_path = first_path
        if scenario == "different":
            other_path, _ = await submit(
                second, plan, draft_payload(plan.tasks["Authentication"], title="Other proposal")
            )
        headers = {**await csrf_headers(manager), "X-Expected-Project-Version": str(plan.version)}
        other_headers = {
            **await csrf_headers(second),
            "X-Expected-Project-Version": str(plan.version),
        }
        with Session(plan_engine) as blocker, blocker.begin():
            blocker.execute(
                select(Workspace.id).where(Workspace.id == plan.workspace).with_for_update()
            )
            first = asyncio.create_task(
                manager.post(f"/api/v1{first_path}/approve", headers=headers)
            )
            await wait_for_workspace_lock(plan_engine, 1)
            if scenario == "identical":
                other = manager.post(f"/api/v1{first_path}/approve", headers=headers)
            elif scenario == "different":
                other = second.post(f"/api/v1{other_path}/approve", headers=other_headers)
            elif scenario == "manual":
                other = second.patch(
                    f"/api/v1{plan.path}/tasks/{plan.tasks['Authentication']}",
                    json={"title": "Competing manual edit"},
                    headers=other_headers,
                )
            else:
                other = second.post(
                    f"/api/v1{other_path}/{scenario}",
                    json={"reason": "Competing review"},
                    headers=other_headers,
                )
            queued = asyncio.create_task(other)
            await wait_for_workspace_lock(plan_engine, 2)
        left, right = await asyncio.gather(first, queued)
        version, _ = await official(manager, plan)
        if scenario == "identical":
            assert left.status_code == right.status_code == 200
            assert left.json() == right.json()
            assert counts(plan_engine, plan) == (1, 1) and version == plan.version + 1
            return
        assert sorted([left.status_code, right.status_code]) == [200, 409]
        if scenario == "different":
            loser = left if left.status_code == 409 else right
            assert_error(loser, 409, "STALE_PROPOSAL")
            assert counts(plan_engine, plan) == (1, 1) and version == plan.version + 1
        elif scenario == "manual":
            if left.status_code == 200:
                assert_error(right, 409, "VERSION_CONFLICT")
                assert counts(plan_engine, plan) == (1, 1)
            else:
                assert_error(left, 409, "STALE_PROPOSAL")
                assert counts(plan_engine, plan) == (0, 0)
            assert version == plan.version + 1
        else:
            if left.status_code == 200:
                assert_error(right, 409, "PROPOSAL_ALREADY_REVIEWED")
                assert counts(plan_engine, plan) == (1, 1) and version == plan.version + 1
            else:
                assert_error(left, 409, "PROPOSAL_ALREADY_REVIEWED")
                expected_state = "rejected" if scenario == "reject" else "changes_requested"
                assert right.json()["data"]["state"] == expected_state
                assert counts(plan_engine, plan) == (1, 0) and version == plan.version


async def test_waiting_manager_is_reauthorized_after_revocation(
    plan_database: Settings, plan_engine: Engine
) -> None:
    async with browser(plan_database) as owner, browser(plan_database) as manager:
        await register_and_login(owner)
        reviewer = UUID((await register_and_login(manager))["id"])
        plan = await make_plan(owner)
        await add_member(owner, plan.workspace, reviewer, "manager")
        path, _ = await submit(owner, plan)
        headers = {**await csrf_headers(manager), "X-Expected-Project-Version": str(plan.version)}
        assert (await manager.get(f"/api/v1{path}")).status_code == 200
        with Session(plan_engine) as blocker, blocker.begin():
            blocker.execute(
                select(Workspace.id).where(Workspace.id == plan.workspace).with_for_update()
            )
            queued = asyncio.create_task(manager.post(f"/api/v1{path}/approve", headers=headers))
            await wait_for_workspace_lock(plan_engine, 1)
            membership = blocker.get(Membership, (plan.workspace, reviewer))
            assert membership is not None
            membership.revoked_at = datetime.now(UTC)
        assert_error(await queued, 404, "RESOURCE_NOT_FOUND")
        assert counts(plan_engine, plan) == (0, 0)
        assert (await official(owner, plan))[0] == plan.version


@pytest.mark.parametrize("scenario", ["changed", "identical", "archived", "relinked", "legacy"])
async def test_evidence_revalidation_and_refresh(
    plan_database: Settings, plan_engine: Engine, scenario: str
) -> None:
    async with browser(plan_database) as manager:
        await register_and_login(manager)
        plan = await make_plan(manager)
        path, reviewed = await submit(
            manager,
            plan,
            {"fixture": "authentication_blocker", "task_id": plan.tasks["Authentication"]},
        )
        before = await official(manager, plan)
        source = reviewed["sources"][0]
        headers = {**await csrf_headers(manager), "X-Expected-Project-Version": str(plan.version)}
        new_source: UUID | None = None
        with Session(plan_engine) as writer, writer.begin():
            writer.execute(
                select(Workspace.id).where(Workspace.id == plan.workspace).with_for_update()
            )
            writer.execute(
                select(Project.id).where(Project.id == UUID(plan.project)).with_for_update()
            )
            queued = asyncio.create_task(manager.post(f"/api/v1{path}/approve", headers=headers))
            await wait_for_workspace_lock(plan_engine, 1)
            pinned = writer.get(DocumentVersion, UUID(source["document_version_id"]))
            document = writer.get(Document, UUID(source["document_id"]))
            assert pinned is not None and document is not None
            if scenario == "archived":
                document.archived_at = datetime.now(UTC)
            elif scenario == "relinked":
                link = writer.scalars(
                    select(ProposalSource).where(ProposalSource.proposal_id == UUID(reviewed["id"]))
                ).one()
                link.is_required = False
            elif scenario == "legacy":
                proposal = writer.get(Proposal, UUID(reviewed["id"]))
                assert proposal is not None
                proposal.reviewed_sources = None
            else:
                content = (
                    pinned.content
                    if scenario == "identical"
                    else "New synthetic blocker information"
                )
                version = DocumentVersion(
                    document_id=document.id,
                    project_id=document.project_id,
                    version=2,
                    content=content,
                    content_hash=sha256(content.encode()).hexdigest(),
                    created_by=document.created_by,
                )
                writer.add(version)
                writer.flush()
                new_source = version.id
        response = await queued
        if scenario == "identical":
            assert response.status_code == 200, response.text
            with Session(plan_engine) as writer, writer.begin():
                writer.execute(
                    select(Project.id).where(Project.id == UUID(plan.project)).with_for_update()
                )
                document = writer.get(Document, UUID(source["document_id"]))
                assert document is not None
                document.archived_at = datetime.now(UTC)
            replay = await write(manager, "POST", f"{path}/approve", version=plan.version)
            assert_error(replay, 409, "REQUIRED_EVIDENCE_UNAVAILABLE")
            assert source["excerpt"] not in replay.text
            assert counts(plan_engine, plan) == (1, 1)
            return
        code = (
            "REQUIRED_EVIDENCE_UNAVAILABLE"
            if scenario == "archived"
            else "PROPOSAL_EVIDENCE_CHANGED"
        )
        assert_error(response, 409, code)
        assert source["excerpt"] not in response.text
        assert counts(plan_engine, plan) == (0, 0)
        assert await official(manager, plan) == before
        original = (await manager.get(f"/api/v1{path}")).json()["data"]
        assert original["operations"] == reviewed["operations"]
        if scenario == "archived":
            assert original["state"] == "in_review"
            assert original["sources"] == [] and original["unavailable_required_sources"] == 1
        else:
            assert original["state"] == "stale"
        if scenario == "changed":
            refreshed = await mutate(manager, "POST", f"{path}/refresh", key="updated-evidence")
            assert refreshed.status_code == 201, refreshed.text
            data = refreshed.json()["data"]
            assert data["predecessor_proposal_id"] == reviewed["id"] and data["state"] == "draft"
            assert data["sources"][0]["document_version_id"] == str(new_source)
            assert data["sources"][0]["excerpt_start"] is None


async def test_final_graph_validation_detects_new_cycle(
    plan_database: Settings, plan_engine: Engine
) -> None:
    async with browser(plan_database) as manager:
        await register_and_login(manager)
        plan = await make_plan(manager, demo=True)
        payload = draft_payload(plan.tasks["Authentication"], status="blocked")
        payload["operations"].append(
            {
                "operation": "add_dependency",
                "prerequisite_task_id": plan.tasks["Quality Assurance"],
                "dependent_task_id": plan.tasks["Marketing"],
            }
        )
        path, reviewed = await submit(manager, plan, payload)
        headers = {**await csrf_headers(manager), "X-Expected-Project-Version": str(plan.version)}
        with Session(plan_engine) as writer, writer.begin():
            writer.execute(
                select(Workspace.id).where(Workspace.id == plan.workspace).with_for_update()
            )
            writer.execute(
                select(Project.id).where(Project.id == UUID(plan.project)).with_for_update()
            )
            queued = asyncio.create_task(manager.post(f"/api/v1{path}/approve", headers=headers))
            await wait_for_workspace_lock(plan_engine, 1)
            # Simulate a repair outside the versioned API to exercise the final graph check.
            writer.add(
                TaskDependency(
                    project_id=UUID(plan.project),
                    prerequisite_task_id=UUID(plan.tasks["Marketing"]),
                    dependent_task_id=UUID(plan.tasks["Authentication"]),
                )
            )
        response = await queued
        assert_error(response, 409, "INVALID_PROPOSAL_OPERATIONS")
        assert response.json()["error"]["details"] == {"issue": "CIRCULAR_DEPENDENCY"}
        invalid = (await manager.get(f"/api/v1{path}")).json()["data"]
        assert invalid["state"] == "invalid" and invalid["operations"] == reviewed["operations"]
        assert (await manager.get(f"/api/v1{path}/diff")).json()["data"]["comparison"]
        assert counts(plan_engine, plan) == (0, 0)
        version, graph = await official(manager, plan)
        assert version == plan.version and len(graph["edges"]) == 3
        assert (
            next(node for node in graph["nodes"] if node["title"] == "Authentication")["status"]
            == "todo"
        )


@pytest.mark.parametrize(
    ("table", "operation"),
    [
        ("tasks", "INSERT"),
        ("tasks", "UPDATE"),
        ("task_dependencies", "INSERT"),
        ("projects", "UPDATE"),
        ("approval_decisions", "INSERT"),
        ("proposals", "UPDATE"),
        ("workspace_audit_events", "INSERT"),
    ],
)
async def test_database_failures_roll_back_entire_application(
    plan_database: Settings, plan_engine: Engine, table: str, operation: str
) -> None:
    async with browser(plan_database) as manager:
        await register_and_login(manager)
        plan = await make_plan(manager, demo=True)
        path, reviewed = await submit(manager, plan, await combined_payload(manager, plan))
        before = await official(manager, plan)
        with plan_engine.begin() as connection:
            connection.execute(
                text("""
                CREATE FUNCTION fail_test_approval() RETURNS trigger LANGUAGE plpgsql AS $$
                BEGIN RAISE EXCEPTION 'synthetic transaction failure'; END;
                $$""")
            )
            connection.execute(
                text(
                    f"CREATE TRIGGER fail_test_approval BEFORE {operation} ON {table} "
                    "FOR EACH ROW EXECUTE FUNCTION fail_test_approval()"
                )
            )
        response = await write(manager, "POST", f"{path}/approve", version=plan.version)
        assert_error(response, 500, "INTERNAL_ERROR")
        assert "synthetic transaction failure" not in response.text
        assert await official(manager, plan) == before
        assert (await manager.get(f"/api/v1{path}")).json()["data"] == reviewed
        assert counts(plan_engine, plan) == (0, 0)
        with plan_engine.begin() as connection:
            connection.execute(text(f"DROP TRIGGER fail_test_approval ON {table}"))
        recovered = await write(manager, "POST", f"{path}/approve", version=plan.version)
        assert recovered.status_code == 200, recovered.text
        assert counts(plan_engine, plan) == (1, 1)


async def test_stale_approval_allows_linked_refresh(
    plan_database: Settings, plan_engine: Engine
) -> None:
    async with browser(plan_database) as manager:
        await register_and_login(manager)
        plan = await make_plan(manager)
        path, reviewed = await submit(manager, plan)
        edit = await write(
            manager,
            "PATCH",
            f"{plan.path}/tasks/{plan.tasks['Authentication']}",
            {"priority": "high"},
            version=plan.version,
        )
        assert edit.status_code == 200, edit.text
        assert_error(
            await mutate(manager, "POST", f"{path}/reject", {"reason": "Outdated plan"}),
            409,
            "STALE_PROPOSAL",
        )
        stale = await write(manager, "POST", f"{path}/approve", version=plan.version)
        assert_error(stale, 409, "STALE_PROPOSAL")
        assert stale.json()["error"]["details"] == {
            "proposal_base_version": plan.version,
            "current_project_version": plan.version + 1,
        }
        with Session(plan_engine) as db:
            assert (
                db.scalar(select(Proposal.state).where(Proposal.id == UUID(reviewed["id"])))
                == "stale"
            )
        fresh = await mutate(manager, "POST", f"{path}/refresh", key="refresh-stale")
        assert fresh.status_code == 201, fresh.text
        successor = fresh.json()["data"]
        assert successor["state"] == "draft" and successor["base_version"] == plan.version + 1
        assert (
            successor["predecessor_proposal_id"] == reviewed["id"]
            and successor["id"] != reviewed["id"]
        )
        assert counts(plan_engine, plan) == (0, 0)


async def test_final_assignment_validation_rechecks_live_eligibility(
    plan_database: Settings, plan_engine: Engine
) -> None:
    async with browser(plan_database) as manager, browser(plan_database) as member:
        await register_and_login(manager)
        assignee = UUID((await register_and_login(member))["id"])
        plan = await make_plan(manager)
        await add_member(manager, plan.workspace, assignee, "contributor")
        path, _ = await submit(
            manager, plan, draft_payload(plan.tasks["Authentication"], assigned_to=str(assignee))
        )
        before = await official(manager, plan)
        revocation = await write(
            manager, "DELETE", f"/workspaces/{plan.workspace}/members/{assignee}"
        )
        assert revocation.status_code == 204
        assert await official(manager, plan) == before
        response = await write(manager, "POST", f"{path}/approve", version=plan.version)
        assert_error(response, 409, "INVALID_PROPOSAL_OPERATIONS")
        assert response.json()["error"]["details"] == {
            "issue": "INELIGIBLE_ASSIGNEE",
            "operation_index": 0,
        }
        assert (await manager.get(f"/api/v1{path}")).json()["data"]["state"] == "invalid"
        assert counts(plan_engine, plan) == (0, 0)
