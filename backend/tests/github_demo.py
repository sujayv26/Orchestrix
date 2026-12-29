"""Optional local test server. Use only with a seeded disposable PostgreSQL instance."""

from uuid import uuid4

import httpx
from fastapi import FastAPI
from pydantic import SecretStr

from app.core.config import RepositoryGrant, Settings
from app.github.provider import GitHub
from app.github.service import Integration
from app.main import create_app
from app.seed import _fixture_id

REPOSITORY = "example/orbit"


def respond(request: httpx.Request) -> httpx.Response:
    if request.method != "GET":
        raise AssertionError("Expected a read-only GitHub request")
    if request.url.path == "/repos/" + REPOSITORY:
        return httpx.Response(200, json={"id": 77, "full_name": REPOSITORY, "has_issues": True})
    if request.url.path != "/repos/" + REPOSITORY + "/issues":
        raise AssertionError("Unexpected fixture path")
    rows = [
        {
            "id": 10000 + number,
            "number": number,
            "title": title,
            "state": state,
            "body": body,
            "html_url": f"https://github.com/{REPOSITORY}/issues/{number}",
            "labels": [{"name": label}],
            "assignees": [{"login": "demo-maintainer"}],
            "created_at": "2026-12-04T09:00:00Z",
            "updated_at": "2026-12-17T11:00:00Z",
        }
        for number, title, state, label, body in (
            (
                42,
                "Restore the checkout test fixture",
                "open",
                "testing",
                "Checkout fails when the signing fixture expires. Renew the test certificate "
                "and rerun the sandbox checks.\n\nSynthetic test issue. No live repository data.",
            ),
            (
                38,
                "Document the release checklist",
                "closed",
                "documentation",
                "Add the smoke test steps.",
            ),
            (
                33,
                "Review session expiry on mobile",
                "open",
                "accessibility",
                "Verify the keyboard focus after signing in again.",
            ),
            (
                24,
                "Check migration rollback",
                "closed",
                "database",
                "Run the round trip on an empty database.",
            ),
        )
    ]
    if request.url.params.get("sort") == "updated":
        rows.append(
            {
                **rows[0],
                "id": 10051,
                "number": 51,
                "title": "Validate the payment sandbox",
                "body": "Check the callback with the synthetic payment fixture.",
                "html_url": f"https://github.com/{REPOSITORY}/issues/51",
                "updated_at": "2026-12-18T08:00:00Z",
            }
        )
        rows[0].update(
            title="Restore the checkout test fixture · OAuth blocker",
            body="Authentication integration is blocked by an OAuth configuration problem. "
            "The gateway depends on a valid callback URL.\n\nSynthetic issue for offline review.",
            updated_at="2026-12-19T10:20:00Z",
        )
        rows.sort(key=lambda r: str(r["updated_at"]))
        since = request.url.params.get("since", "")
        rows = [r for r in rows if str(r["updated_at"]) > since]
    return httpx.Response(200, json=rows[: int(request.url.params["per_page"])])


def create_demo() -> FastAPI:
    settings = Settings()
    if (
        settings.environment != "testing"
        or settings.database_name != "orchestrix_test"
        or settings.github_token
        or settings.github_grants
    ):
        raise RuntimeError("Use only the disposable testing profile without GitHub settings")
    app = create_app(settings)
    grant = RepositoryGrant(
        workspace_id=_fixture_id("workspace:alpha"),
        project_id=_fixture_id("project:ecommerce"),
        repository=REPOSITORY,
        repository_id=77,
        user_ids=frozenset(
            _fixture_id("user:" + role) for role in ("manager", "contributor", "viewer")
        ),
    )
    app.state.github = Integration(
        (grant,), GitHub(SecretStr(uuid4().hex), 3, httpx.MockTransport(respond)), simulated=True
    )
    return app
