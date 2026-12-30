"""Exercise React review contracts and redirect old bookmarks without rendering data."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from sqlalchemy import select, update
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models import AuthSession
from app.proposal_models import Document, DocumentVersion
from app.seed import provision_demo_logins, seed_demo
from tests.integration.api_helpers import (
    add_member,
    browser,
    create_workspace,
    register_and_login,
    write,
)
from tests.integration.test_approval import counts, official, submit
from tests.integration.test_proposals import assert_error, draft_payload, make_plan, mutate

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


async def test_retired_entry_points_are_read_only(plan_database: Settings) -> None:
    async with browser(plan_database) as anonymous:
        for path in ("/app", "/app/", "/app/login", "/app/workspaces"):
            for method in ("GET", "HEAD"):
                response = await anonymous.request(method, path + "?next=//outside.invalid")
                assert response.status_code == 303 and response.headers["location"] == "/"
                assert response.headers["cache-control"] == "no-store"
                assert response.headers["referrer-policy"] == "no-referrer"
                assert not response.content
            assert (await anonymous.post(path)).status_code == 405
        for port in (8000, 18034):
            local = await anonymous.get(f"http://127.0.0.1:{port}/app/login?next=//outside.invalid")
            assert local.headers["location"] == "http://127.0.0.1:5173/"
        external = await anonymous.get("https://outside.invalid/app/login?redirect=/api/v1")
        assert external.headers["location"] == "/"
        for path in (
            "/app/assets/review.js",
            "/app/assets/review.css",
            "/app/unknown",
            "/app/workspaces/invalid",
            "/api/v1/app",
            "/application",
        ):
            assert (await anonymous.get(path)).status_code == 404
        assert (await anonymous.get("/api/v1/auth/me")).status_code == 401
        assert (await anonymous.get("/health")).status_code == 200
        invalid = await write(
            anonymous, "POST", "/auth/login", {"email": "bad@example.com", "password": "wrong"}
        )
        assert_error(invalid, 401, "INVALID_CREDENTIALS")


async def test_bookmarks_and_workspace_revocation(plan_database: Settings) -> None:
    async with (
        browser(plan_database) as manager,
        browser(plan_database) as viewer,
        browser(plan_database) as anonymous,
    ):
        await register_and_login(manager)
        viewer_id = UUID((await register_and_login(viewer))["id"])
        alpha = await create_workspace(manager, "Workspace Alpha")
        beta = await create_workspace(manager, "Private Beta")
        plan = await make_plan(manager, workspace=alpha, demo=True)
        secret_plan = await make_plan(manager, workspace=beta)
        await add_member(manager, alpha, viewer_id, "viewer")
        workspaces = await viewer.get("/api/v1/workspaces")
        assert "Workspace Alpha" in workspaces.text and "Private Beta" not in workspaces.text
        base = f"/workspaces/{alpha}{plan.path}"
        assert (await viewer.get(f"/app/workspaces/{alpha}")).headers[
            "location"
        ] == f"/workspaces/{alpha}"
        assert (await viewer.get(f"/app{plan.path}")).headers["location"] == base
        for client, path in ((anonymous, plan.path), (viewer, secret_plan.path)):
            denied = await client.get(f"/app{path}")
            assert denied.headers["location"] == "/" and not denied.content
        assert (await viewer.get(f"/api/v1{secret_plan.path}")).status_code == 404
        assert (await viewer.get(f"/api/v1/workspaces/{beta}")).status_code == 404
        for section in ("proposals", "audit"):
            assert (await viewer.get(f"/api/v1{plan.path}/{section}")).status_code == 403
        task = plan.tasks["Authentication"]
        link = await viewer.get(f"/app{plan.path}/dependencies?task={task}&next=//bad.invalid")
        assert link.headers["location"] == f"{base}/dependencies?task={task}"
        invalid = await viewer.get(f"/app{plan.path}/dependencies?task=//bad.invalid")
        assert invalid.headers["location"] == f"{base}/dependencies"
        impact = (await viewer.get(f"/api/v1{plan.path}/tasks/{task}/impact")).json()["data"]
        assert impact["schedule_assessment"]["status"] == "not_assessed"
        assert [item["title"] for item in impact["affected_tasks"][-1]["dependency_path"]] == [
            "Authentication",
            "Checkout",
            "Quality Assurance",
        ]
        removal = await write(manager, "DELETE", f"/workspaces/{alpha}/members/{viewer_id}")
        assert removal.status_code == 204
        revoked = await viewer.get(f"/app{plan.path}")
        assert revoked.headers["location"] == "/" and not revoked.content
        assert (await viewer.get(f"/api/v1{plan.path}")).status_code == 404
        assert "Workspace Alpha" not in (await viewer.get("/api/v1/workspaces")).text


async def test_evidence_bookmarks_pin_exact_text_without_disclosing_it(
    plan_database: Settings,
) -> None:
    async with browser(plan_database) as manager, browser(plan_database) as viewer:
        await register_and_login(manager)
        viewer_id = UUID((await register_and_login(viewer))["id"])
        plan = await make_plan(manager)
        await add_member(manager, plan.workspace, viewer_id, "viewer")
        documents = f"{plan.path}/documents"
        cited = "<strong>Authentication</strong> needs testing."
        created = await write(
            manager, "POST", documents, {"title": "Integration notes", "content": f"📝\n{cited}"}
        )
        assert created.status_code == 201
        note = created.json()["data"]
        note_path = f"{documents}/{note['id']}"
        version_id = note["current"]["id"]
        base = f"/workspaces/{plan.workspace}{plan.path}/evidence"
        overview = await viewer.get(f"/app{documents}")
        assert overview.headers["location"] == base
        link = await viewer.get(
            f"/app{note_path}", params={"version": version_id, "start": 2, "end": 2 + len(cited)}
        )
        assert link.headers["location"] == (
            f"{base}?document={note['id']}&version={version_id}&start=2&end={2 + len(cited)}"
        )
        assert link.status_code == 303 and not link.content
        malformed = await viewer.get(f"/app{note_path}?version=//host&start=2&end=10")
        assert malformed.headers["location"] == f"{base}?document={note['id']}"
        original = f"/api/v1{note_path}/versions/{version_id}"
        shown = await viewer.get(original)
        assert shown.json()["data"]["content"][2:] == cited
        assert (await write(viewer, "DELETE", note_path)).status_code == 403
        generated = await mutate(
            manager,
            "POST",
            "/updates",
            {"project_id": plan.project, "note": "Authentication is blocked."},
            key="cited-note",
        )
        assert generated.status_code == 201
        proposal_id = generated.json()["data"]["proposal_id"]
        review = await manager.get(f"/api/v1{plan.path}/proposals/{proposal_id}/review")
        assert version_id in review.text
        assert (await write(manager, "DELETE", note_path)).status_code == 204
        assert (await viewer.get(original)).status_code == 404


async def test_expired_and_logged_out_sessions_return_to_sign_in(
    plan_database: Settings, plan_engine: Engine
) -> None:
    async with browser(plan_database) as client:
        actor = await register_and_login(client)
        now = datetime.now(UTC)
        with plan_engine.begin() as connection:
            connection.execute(
                update(AuthSession)
                .where(AuthSession.user_id == UUID(actor["id"]))
                .values(
                    created_at=now - timedelta(days=2),
                    last_seen_at=now - timedelta(days=2),
                    expires_at=now - timedelta(days=1),
                )
            )
        assert (await client.get("/api/v1/auth/me")).status_code == 401
        assert (await client.get("/app/workspaces")).headers["location"] == "/"
        await register_and_login(client)
        plan = await make_plan(client)
        assert (await client.get("/api/v1/auth/me")).status_code == 200
        assert (await write(client, "POST", "/auth/logout")).status_code == 204
        assert (await client.get(f"/app{plan.path}")).headers["location"] == "/"
        assert (await client.get("/api/v1/auth/me")).status_code == 401


async def test_approval_review_and_manager_audit(
    plan_database: Settings, plan_engine: Engine
) -> None:
    async with (
        browser(plan_database) as manager,
        browser(plan_database) as contributor,
        browser(plan_database) as viewer,
    ):
        await register_and_login(manager)
        author = UUID((await register_and_login(contributor))["id"])
        viewer_id = UUID((await register_and_login(viewer))["id"])
        plan = await make_plan(manager, demo=True)
        await add_member(manager, plan.workspace, author, "contributor")
        await add_member(manager, plan.workspace, viewer_id, "viewer")
        task = plan.tasks["Authentication"]
        payload = {"fixture": "authentication_blocker", "task_id": task}
        official_before = await official(manager, plan)
        path, proposal = await submit(contributor, plan, payload)
        assert official_before == await official(manager, plan)

        base = f"/workspaces/{plan.workspace}{plan.path}"
        queue = await manager.get(f"/app{plan.path}/proposals?state=in_review")
        assert queue.headers["location"] == f"{base}/proposals?state=in_review"
        review_url = f"/app/proposals/{proposal['id']}"
        snapshot = f"/api/v1{plan.path}/proposals/{proposal['id']}/review"
        for user in (manager, contributor):
            link = await user.get(review_url)
            assert link.headers["location"] == f"{base}/proposals?proposal={proposal['id']}"
            assert not link.content
        assert (await viewer.get(review_url)).headers["location"] == "/"
        assert (await viewer.get(snapshot)).status_code == 403
        comparison = (await manager.get(snapshot)).json()["data"]
        assert comparison["review_decision"] is None
        assert comparison["proposal"]["base_version"] == 7
        assert comparison["diff"]["comparison"]["impact"]["downstream_count"] == 2
        assert comparison["proposal"]["sources"][0]["is_synthetic"]
        denied = await write(contributor, "POST", f"{path}/approve", version=7)
        assert_error(denied, 403, "ACCESS_DENIED")
        csrf = await manager.post(
            f"/api/v1{path}/approve", headers={"X-Expected-Project-Version": "7"}
        )
        assert_error(csrf, 403, "CSRF_REJECTED")
        approved = await write(manager, "POST", f"{path}/approve", version=7)
        assert approved.status_code == 200, approved.text
        assert (
            await write(manager, "POST", f"{path}/approve", version=7)
        ).json() == approved.json()
        assert counts(plan_engine, plan) == (1, 1)
        current = await manager.get(f"/api/v1{plan.path}/tasks/{task}")
        assert current.json()["data"]["status"] == "blocked"
        assert current.json()["meta"]["project_version"] == 8
        filters = {"action": "proposal.applied", "proposal_id": proposal["id"], "limit": 1}
        audit_link = await manager.get(f"/app{plan.path}/audit", params=filters)
        assert (
            audit_link.headers["location"]
            == f"{base}/audit?action=proposal.applied&proposal={proposal['id']}"
        )
        audit = await manager.get(f"/api/v1{plan.path}/audit", params=filters)
        event = audit.json()["data"][0]
        assert (event["project_version_before"], event["project_version_after"]) == (7, 8)
        assert event["decision_id"] == approved.json()["data"]["review_decision"]["id"]
        assert event["id"] == approved.json()["data"]["audit_event_id"]
        assert "Authentication is reported blocked" not in audit.text
        history = await manager.get(f"/api/v1{plan.path}/audit", params={"limit": 1})
        assert history.json()["meta"]["next_cursor"]
        assert (await manager.get(snapshot)).json()["data"]["review_decision"][
            "decision"
        ] == "approved"
        assert (await contributor.get(f"/api/v1{plan.path}/audit")).status_code == 403


async def test_rejection_revision_and_stale_review(
    plan_database: Settings, plan_engine: Engine
) -> None:
    async with browser(plan_database) as manager, browser(plan_database) as contributor:
        await register_and_login(manager)
        author = UUID((await register_and_login(contributor))["id"])
        plan = await make_plan(manager)
        await add_member(manager, plan.workspace, author, "contributor")
        task_id = plan.tasks["Authentication"]
        before = await official(manager, plan)

        rejected_path, rejected = await submit(contributor, plan)
        response = await write(
            manager, "POST", f"{rejected_path}/reject", {"reason": "Use a supported explanation"}
        )
        assert response.status_code == 200
        review = f"/api/v1{plan.path}/proposals"
        page = await manager.get(f"{review}/{rejected['id']}/review")
        assert page.json()["data"]["proposal"]["state"] == "rejected"
        assert page.json()["data"]["review_decision"]["reason"] == "Use a supported explanation"

        changes_path, requested = await submit(contributor, plan)
        response = await write(
            manager,
            "POST",
            f"{changes_path}/request-changes",
            {"reason": "Include the corrected task status"},
        )
        assert response.status_code == 200
        page = await contributor.get(f"{review}/{requested['id']}/review")
        assert (
            page.json()["data"]["review_decision"]["reason"] == "Include the corrected task status"
        )
        assert page.json()["data"]["proposal"]["state"] == "changes_requested"
        successor = await mutate(
            contributor,
            "POST",
            f"{changes_path}/revisions",
            draft_payload(task_id, status="in_progress"),
            key="interface-revision",
        )
        assert successor.status_code == 201
        revised = successor.json()["data"]
        revision_page = await contributor.get(f"{review}/{revised['id']}/review")
        revision = revision_page.json()["data"]["proposal"]
        assert (
            revised["id"] != requested["id"]
            and revision["predecessor_proposal_id"] == requested["id"]
        )
        assert revision["state"] == "draft"
        assert before == await official(manager, plan)

        stale_path, stale = await submit(contributor, plan)
        edit = await write(
            manager,
            "PATCH",
            f"{plan.path}/tasks/{task_id}",
            {"priority": "high"},
            version=plan.version,
        )
        assert edit.status_code == 200
        conflict = await write(manager, "POST", f"{stale_path}/approve", version=plan.version)
        assert_error(conflict, 409, "STALE_PROPOSAL")
        stale_page = await contributor.get(f"{review}/{stale['id']}/review")
        assert stale_page.json()["data"]["proposal"]["state"] == "stale"
        assert stale_page.json()["data"]["diff"]["historical"]
        refreshed = await mutate(
            contributor, "POST", f"{stale_path}/refresh", key="interface-refresh"
        )
        assert refreshed.status_code == 201
        assert refreshed.json()["data"]["predecessor_proposal_id"] == stale["id"]
        assert counts(plan_engine, plan) == (2, 0)


async def test_bookmark_never_renders_evidence_and_review_hides_archived_source(
    plan_database: Settings, plan_engine: Engine
) -> None:
    async with browser(plan_database) as manager:
        await register_and_login(manager)
        plan = await make_plan(manager)
        created = await mutate(
            manager,
            "POST",
            f"{plan.path}/proposals",
            {"fixture": "authentication_blocker", "task_id": plan.tasks["Authentication"]},
            key="escaped-fixture",
        )
        source = created.json()["data"]["sources"][0]
        marker = "<strong>Evidence marker</strong>"
        with Session(plan_engine) as session, session.begin():
            version = session.get(DocumentVersion, UUID(source["document_version_id"]))
            assert version is not None
            version.content = version.content.replace("Authentication", marker)
        proposal_id = created.json()["data"]["id"]
        page = await manager.get(f"/app/proposals/{proposal_id}")
        assert page.status_code == 303 and not page.content
        assert marker not in page.headers["location"]
        snapshot = f"/api/v1{plan.path}/proposals/{proposal_id}/review"
        assert marker in (await manager.get(snapshot)).text
        with Session(plan_engine) as session, session.begin():
            doc = session.get(Document, UUID(source["document_id"]))
            assert doc is not None
            doc.archived_at = datetime.now(UTC)
        page = await manager.get(snapshot)
        assert "Evidence marker" not in page.text and source["document_version_id"] not in page.text
        assert page.json()["data"]["proposal"]["unavailable_required_sources"] == 1


async def test_demo_logins_are_opt_in_and_reusable(
    plan_database: Settings, plan_engine: Engine
) -> None:
    with Session(plan_engine) as session, session.begin():
        seed_demo(session)
        manager = session.scalar(select(AuthSession).limit(1))
        assert manager is None
        passwords = provision_demo_logins(session)
        assert set(passwords) == {
            f"{role}@orchestrix.invalid" for role in ("manager", "contributor", "viewer")
        }
    with Session(plan_engine) as session, session.begin():
        assert provision_demo_logins(session) == {}
    async with browser(plan_database, register=False) as client:
        email = "viewer@orchestrix.invalid"
        result = await write(
            client, "POST", "/auth/login", {"email": email, "password": passwords[email]}
        )
        assert (
            result.status_code == 200
            and "Workspace Alpha" in (await client.get("/api/v1/workspaces")).text
        )
        assert "Workspace Beta" not in (await client.get("/api/v1/workspaces")).text
