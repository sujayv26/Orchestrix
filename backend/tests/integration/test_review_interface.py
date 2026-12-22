"""Test real PostgreSQL-backed HTML views and their existing API actions."""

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


async def test_interface_access_and_workspace_revocation(plan_database: Settings) -> None:
    async with (
        browser(plan_database) as manager,
        browser(plan_database) as viewer,
        browser(plan_database) as anonymous,
    ):
        page = await anonymous.get("/app/workspaces")
        assert page.status_code == 303 and page.headers["location"] == "/app/login"
        login = await anonymous.get("/app/login")
        assert (
            'action="/api/v1/auth/login"' in login.text
            and 'autocomplete="current-password"' in login.text
        )
        assert login.headers["Cache-Control"] == "no-store"
        invalid = await write(
            anonymous, "POST", "/auth/login", {"email": "bad@example.com", "password": "wrong"}
        )
        assert_error(invalid, 401, "INVALID_CREDENTIALS")

        await register_and_login(manager)
        viewer_id = UUID((await register_and_login(viewer))["id"])
        alpha = await create_workspace(manager, "Workspace Alpha")
        beta = await create_workspace(manager, "Private Beta")
        plan = await make_plan(manager, workspace=alpha, demo=True)
        secret_plan = await make_plan(manager, workspace=beta)
        await add_member(manager, alpha, viewer_id, "viewer")
        workspaces = await viewer.get("/app/workspaces")
        assert workspaces.status_code == 200 and "Workspace Alpha" in workspaces.text
        assert "Private Beta" not in workspaces.text
        projects = await viewer.get(f"/app/workspaces/{alpha}")
        assert projects.status_code == 200 and plan.project in projects.text
        page = await viewer.get(f"/app{plan.path}")
        assert page.status_code == 200 and "Official tasks" in page.text
        for title in ("Authentication", "Checkout", "Quality Assurance", "Marketing"):
            assert title in page.text
        assert "Create demo proposal" not in page.text and "Audit history</a>" not in page.text
        assert (await viewer.get(f"/app{secret_plan.path}")).status_code == 404
        assert (await viewer.get(f"/app/workspaces/{beta}")).status_code == 404
        assert (await viewer.get(f"/app{plan.path}/proposals")).status_code == 403
        assert (await viewer.get(f"/app{plan.path}/audit")).status_code == 403
        impact = await viewer.get(
            f"/app{plan.path}/dependencies", params={"task": plan.tasks["Authentication"]}
        )
        assert impact.status_code == 200
        assert "Authentication → Checkout → Quality Assurance" in impact.text
        assert "Execution" in impact.text and "Schedule assessment" in impact.text

        removal = await write(manager, "DELETE", f"/workspaces/{alpha}/members/{viewer_id}")
        assert removal.status_code == 204
        revoked = await viewer.get(f"/app{plan.path}")
        assert revoked.status_code == 404 and "Authentication" not in revoked.text
        assert "Workspace Alpha" not in (await viewer.get("/app/workspaces")).text


async def test_evidence_pages_render_role_controls_and_escape_exact_pinned_text(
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
        overview = await viewer.get(f"/app{documents}")
        assert overview.status_code == 200 and "Integration notes" in overview.text
        assert "Search evidence" in overview.text and "Add project note" not in overview.text
        shown = await viewer.get(
            f"/app{note_path}", params={"version": version_id, "start": 2, "end": 2 + len(cited)}
        )
        assert shown.status_code == 200 and shown.headers["Cache-Control"] == "no-store"
        assert (
            '<mark id="excerpt">&lt;strong&gt;Authentication&lt;/strong&gt; needs testing.</mark>'
            in shown.text
        )
        assert "Cited characters 2–" in shown.text
        assert "Save new version" not in shown.text and "Archive note" not in shown.text
        assert (
            await viewer.get(
                f"/app{note_path}", params={"version": version_id, "start": 2, "end": 999}
            )
        ).status_code == 422
        editable = await manager.get(f"/app{note_path}")
        assert "Save new version" in editable.text and "Archive note" in editable.text
        generated = await mutate(
            manager,
            "POST",
            "/updates",
            {"project_id": plan.project, "note": "Authentication is blocked."},
            key="cited-note",
        )
        assert generated.status_code == 201
        proposal = await manager.get(f"/app/proposals/{generated.json()['data']['proposal_id']}")
        assert (
            "Open pinned version" in proposal.text
            and f"?version={version_id}&amp;start=" in proposal.text
        )
        assert (await write(manager, "DELETE", note_path)).status_code == 204
        assert (
            await viewer.get(f"/app{note_path}", params={"version": version_id})
        ).status_code == 404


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
        expired = await client.get("/app/workspaces")
        assert expired.status_code == 303 and expired.headers["location"] == "/app/login?expired=1"
        assert "Your session expired" in (await client.get(expired.headers["location"])).text
        await register_and_login(client)
        assert 'action="/api/v1/auth/logout"' in (await client.get("/app/workspaces")).text
        assert (await write(client, "POST", "/auth/logout")).status_code == 204
        assert (await client.get("/app/workspaces")).headers["location"] == "/app/login"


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
        page = await contributor.get(f"/app{plan.path}")
        assert 'data-action="fixture"' in page.text
        official_before = await official(manager, plan)
        path, proposal = await submit(contributor, plan, payload)
        assert official_before == await official(manager, plan)

        queue = await manager.get(f"/app{plan.path}/proposals", params={"state": "in_review"})
        assert queue.status_code == 200 and proposal["id"] in queue.text
        assert "Base version" in queue.text and "Synthetic" not in queue.text
        review_url = f"/app/proposals/{proposal['id']}"
        review = await manager.get(review_url)
        assert review.status_code == 200 and "Reviewed comparison" in review.text
        assert "Before review" in review.text and "Immutable operation payload" in review.text
        assert "Synthetic fixture" in review.text and "Pinned version 1" in review.text
        assert "Authentication is reported blocked" in review.text
        assert "Authentication → Checkout → Quality Assurance" in review.text
        assert 'data-action="approve" data-version="7"' in review.text
        assert 'name="confirm" required' in review.text
        for action in ("approve", "reject", "request-changes"):
            assert f'data-action="{action}"' in review.text
            assert f'data-action="{action}"' not in (await contributor.get(review_url)).text
        assert (await viewer.get(review_url)).status_code == 403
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
        current = await manager.get(f"/app{plan.path}")
        assert (
            'data-state="blocked"' in current.text
            and "<strong data-current-version>8</strong>" in current.text
        )

        audit = await manager.get(
            f"/app{plan.path}/audit",
            params={"action": "proposal.applied", "proposal_id": proposal["id"], "limit": 1},
        )
        assert audit.status_code == 200 and "7 → 8" in audit.text
        assert approved.json()["data"]["review_decision"]["id"] in audit.text
        assert approved.json()["data"]["audit_event_id"] in audit.text
        assert "Authentication is reported blocked" not in audit.text
        unfiltered = await manager.get(f"/app{plan.path}/audit", params={"limit": 1})
        assert "Next page" in unfiltered.text
        after = await manager.get(review_url)
        assert "Review decision" in after.text and 'data-action="approve"' not in after.text
        assert "View proposal history" not in (await contributor.get(review_url)).text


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
        page = await manager.get(f"/app/proposals/{rejected['id']}")
        assert 'data-state="rejected"' in page.text and "Use a supported explanation" in page.text

        changes_path, requested = await submit(contributor, plan)
        response = await write(
            manager,
            "POST",
            f"{changes_path}/request-changes",
            {"reason": "Include the corrected task status"},
        )
        assert response.status_code == 200
        page = await contributor.get(f"/app/proposals/{requested['id']}")
        assert (
            "Include the corrected task status" in page.text
            and 'data-action="revisions"' in page.text
        )
        successor = await mutate(
            contributor,
            "POST",
            f"{changes_path}/revisions",
            draft_payload(task_id, status="in_progress"),
            key="interface-revision",
        )
        assert successor.status_code == 201
        revised = successor.json()["data"]
        revision_page = await contributor.get(f"/app/proposals/{revised['id']}")
        assert revised["id"] != requested["id"] and requested["id"] in revision_page.text
        assert 'data-action="validate"' in revision_page.text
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
        stale_page = await contributor.get(f"/app/proposals/{stale['id']}")
        assert (
            "This review is stale" in stale_page.text and "Reviewed comparison" in stale_page.text
        )
        assert 'id="refresh-action" hidden' not in stale_page.text
        assert 'data-action="approve"' not in stale_page.text
        refreshed = await mutate(
            contributor, "POST", f"{stale_path}/refresh", key="interface-refresh"
        )
        assert refreshed.status_code == 201
        assert refreshed.json()["data"]["predecessor_proposal_id"] == stale["id"]
        assert counts(plan_engine, plan) == (2, 0)


async def test_template_escapes_quoted_evidence_and_hides_archived_source(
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
        assert "&lt;strong&gt;Evidence marker&lt;/strong&gt;" in page.text
        assert (
            marker not in page.text
            and "default-src 'none'" in page.headers["Content-Security-Policy"]
        )
        with Session(plan_engine) as session, session.begin():
            doc = session.get(Document, UUID(source["document_id"]))
            assert doc is not None
            doc.archived_at = datetime.now(UTC)
        page = await manager.get(f"/app/proposals/{proposal_id}")
        assert "Evidence marker" not in page.text and source["document_version_id"] not in page.text
        assert "Required evidence is unavailable" in page.text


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
            and "Workspace Alpha" in (await client.get("/app/workspaces")).text
        )
        assert "Workspace Beta" not in (await client.get("/app/workspaces")).text
