"""Verify versioned notes and evidence against PostgreSQL and authenticated sessions."""

import asyncio
import json
from uuid import UUID, uuid4

import pytest

from app.core.config import Settings
from tests.integration.api_helpers import (
    add_member,
    browser,
    csrf_headers,
    register_and_login,
    write,
)
from tests.integration.test_approval import official
from tests.integration.test_proposals import assert_error, make_plan

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


async def test_note_versions_duplicate_requests_and_archival(plan_database: Settings) -> None:
    async with browser(plan_database) as manager, browser(plan_database) as author:
        await register_and_login(manager)
        author_id = UUID((await register_and_login(author))["id"])
        plan = await make_plan(manager)
        await add_member(manager, plan.workspace, author_id, "contributor")
        before = await official(manager, plan)
        path = f"{plan.path}/documents"
        original = "  👋 Meeting notes\r\nAuthentication is blocked.\n"
        payload = {"title": "Integration meeting", "content": original}
        create = await write(author, "POST", path, payload)
        assert create.status_code == 201, create.text
        note = create.json()["data"]
        assert note["project_id"] == plan.project and note["created_by"] == str(author_id)
        assert note["source_type"] == "manual_note" and note["current"]["version"] == 1
        assert note["current"]["created_by"] == str(author_id) and "content" not in create.text
        duplicate = await write(author, "POST", path, payload)
        assert duplicate.status_code == 200 and duplicate.json() == create.json()
        note_path = f"{path}/{note['id']}"
        versions = f"{note_path}/versions"
        previous = f"/api/v1{versions}/{note['current']['id']}"
        assert (await author.get(previous)).json()["data"]["content"] == original
        updated = {"expected_version": 1, "content": "Authentication is ready to test."}
        update = await write(author, "POST", versions, updated)
        assert update.status_code == 201 and update.json()["data"]["version"] == 2
        same = await write(author, "POST", versions, updated)
        assert same.status_code == 200 and same.json() == update.json()
        stale = await write(author, "POST", versions, {**updated, "content": "Different text"})
        assert_error(stale, 409, "DOCUMENT_VERSION_CONFLICT")
        history = await manager.get(f"/api/v1{versions}", params={"limit": 1})
        assert [row["version"] for row in history.json()["data"]] == [2]
        earlier = await manager.get(
            f"/api/v1{versions}", params={"cursor": history.json()["meta"]["next_cursor"]}
        )
        assert [row["version"] for row in earlier.json()["data"]] == [1]
        assert (await manager.get(previous)).json()["data"]["content"] == original
        denied = await write(author, "DELETE", note_path)
        assert_error(denied, 403, "ACCESS_DENIED")
        assert (await write(manager, "DELETE", note_path)).status_code == 204
        assert (await write(manager, "DELETE", note_path)).status_code == 204
        assert (await manager.get(previous)).status_code == 404
        assert (await manager.get(f"/api/v1{path}")).json()["data"] == []
        assert await official(manager, plan) == before
        audit = await manager.get(
            f"/api/v1{plan.path}/audit", params={"action": "document.archived"}
        )
        events = audit.json()["data"]
        assert len(events) == 1 and events[0]["entity_id"] == note["id"]
        assert (
            events[0]["project_version_before"] == events[0]["project_version_after"] == before[0]
        )
        assert original not in audit.text


async def test_note_access_and_request_bounds(plan_database: Settings) -> None:
    async with browser(plan_database) as manager, browser(plan_database) as viewer:
        await register_and_login(manager)
        viewer_id = UUID((await register_and_login(viewer))["id"])
        plan = await make_plan(manager)
        other = await make_plan(manager)
        await add_member(manager, plan.workspace, viewer_id, "viewer")
        path = f"{plan.path}/documents"
        payload = {"title": "Confidential note", "content": "Synthetic QA findings"}
        assert_error(await manager.post(f"/api/v1{path}", json=payload), 403, "CSRF_REJECTED")
        assert_error(await write(viewer, "POST", path, payload), 403, "ACCESS_DENIED")
        for changes in (
            {"content": " \t\n"},
            {"content": "bad\x00"},
            {"content": "bad\ud800"},
            {"content": "x" * 16_001},
            {"source_type": "uploaded_document"},
            {"file": "unexpected"},
        ):
            # Explicit JSON encoding allows the API to exercise malformed Unicode escapes.
            headers = {**await csrf_headers(manager), "Content-Type": "application/json"}
            response = await manager.post(
                f"/api/v1{path}", content=json.dumps(payload | changes), headers=headers
            )
            assert_error(response, 422, "VALIDATION_ERROR")
        too_large = await write(manager, "POST", path, payload | {"content": "x" * 200_001})
        assert_error(too_large, 413, "DOCUMENT_PAYLOAD_TOO_LARGE")
        create = await write(manager, "POST", path, payload)
        assert create.status_code == 201, create.text
        note = create.json()["data"]
        assert (await viewer.get(f"/api/v1{path}")).json()["data"] == [note]
        foreign = await viewer.get(f"/api/v1{other.path}/documents/{note['id']}")
        assert_error(foreign, 404, "RESOURCE_NOT_FOUND")
        wrong_note = await manager.get(f"/api/v1{path}/{uuid4()}/versions/{note['current']['id']}")
        assert_error(wrong_note, 404, "RESOURCE_NOT_FOUND")


async def test_concurrent_note_edits_share_a_version_boundary(plan_database: Settings) -> None:
    async with browser(plan_database) as manager, browser(plan_database) as author:
        await register_and_login(manager)
        author_id = UUID((await register_and_login(author))["id"])
        plan = await make_plan(manager)
        await add_member(manager, plan.workspace, author_id, "contributor")
        path = f"{plan.path}/documents"
        payload = {"title": "Concurrent edits", "content": "Starting point"}
        first, second = await asyncio.gather(
            write(manager, "POST", path, payload), write(author, "POST", path, payload)
        )
        assert sorted([first.status_code, second.status_code]) == [200, 201]
        assert first.json() == second.json()
        versions = f"{path}/{first.json()['data']['id']}/versions"
        results = await asyncio.gather(
            write(manager, "POST", versions, {"expected_version": 1, "content": "Edit A"}),
            write(author, "POST", versions, {"expected_version": 1, "content": "Edit B"}),
        )
        assert sorted(result.status_code for result in results) == [201, 409]
        rows = (await manager.get(f"/api/v1{versions}")).json()["data"]
        assert [row["version"] for row in rows] == [2, 1]


async def test_keyword_search_is_ranked_scoped_and_uses_current_original_text(
    plan_database: Settings,
) -> None:
    async with browser(plan_database) as manager, browser(plan_database) as outsider:
        await register_and_login(manager)
        await register_and_login(outsider)
        plan = await make_plan(manager)
        sibling = (
            await write(
                manager, "POST", f"/workspaces/{plan.workspace}/projects", {"name": "Sibling"}
            )
        ).json()["data"]["id"]
        other = await make_plan(outsider)
        original = "  📝 Notes\r\nAuthentication is blocked while OAuth testing is incomplete.\n"
        note_path = f"{plan.path}/documents"
        note = (
            await write(
                manager, "POST", note_path, {"title": "Authentication meeting", "content": original}
            )
        ).json()["data"]
        await write(manager, "POST", note_path, {"title": "Test agenda", "content": "OAuth"})
        await write(
            manager,
            "POST",
            f"/projects/{sibling}/documents",
            {"title": "Sibling secret", "content": original},
        )
        await write(
            outsider,
            "POST",
            f"{other.path}/documents",
            {"title": "Foreign secret", "content": original},
        )
        search = f"{plan.path}/evidence/search"
        query = {"q": "AUTHENTICATION, OAuth", "limit": 2}
        response = await write(manager, "POST", search, query)
        assert response.status_code == 200, response.text
        payload = response.json()["data"]
        assert [hit["document_title"] for hit in payload] == [
            "Authentication meeting",
            "Test agenda",
        ]
        assert (await write(manager, "POST", search, query)).json() == response.json()
        hit = payload[0]
        assert (
            hit["document_id"] == note["id"] and hit["document_version_id"] == note["current"]["id"]
        )
        assert (
            hit["version"] == 1
            and hit["excerpt"] == original[hit["excerpt_start"] : hit["excerpt_end"]]
        )
        assert_error(await write(outsider, "POST", search, query), 404, "RESOURCE_NOT_FOUND")
        assert (await write(manager, "POST", search, {"q": "marketing"})).json()["data"] == []
        assert (await write(manager, "POST", search, {"q": "+ | !"})).json()["data"] == []
        assert_error(await write(manager, "POST", search, {"q": " "}), 422, "VALIDATION_ERROR")
        assert_error(
            await write(manager, "POST", search, {"q": "OAuth", "limit": 21}),
            422,
            "VALIDATION_ERROR",
        )
        exact = (await write(manager, "POST", search, {"q": note["id"]})).json()["data"]
        assert (
            exact[0]["document_version_id"] == hit["document_version_id"]
            and exact[0]["excerpt"] is None
        )
        await write(
            manager,
            "POST",
            f"{note_path}/{note['id']}/versions",
            {"expected_version": 1, "content": "Agenda finalized"},
        )
        assert (await write(manager, "POST", search, {"q": "authentication"})).json()["data"] == []
        assert (await write(manager, "DELETE", f"{note_path}/{note['id']}")).status_code == 204
        assert (await write(manager, "POST", search, {"q": "agenda"})).json()["data"] == []
