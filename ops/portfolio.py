"""One-shot operator tool for a fresh, isolated portfolio database only.

Run from the verified image with this directory mounted. No public seed endpoint.
"""

import asyncio
import json
import os
from contextlib import AsyncExitStack
from secrets import token_urlsafe
from uuid import uuid4

import httpx
from pydantic import SecretStr
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.auth import Passwords
from app.core.config import Settings
from app.core.database import create_migration_engine
from app.main import create_app
from app.models import Project, Task, TaskDependency, User, Workspace
from app.seed import _fixture_id, seed_demo

PROJECT = str(_fixture_id("project:ecommerce"))
ROOT = "/projects/" + PROJECT


def initialize(settings, credentials):
    engine = create_migration_engine(settings)
    try:
        with Session(engine) as session, session.begin():
            session.execute(text("LOCK TABLE users IN EXCLUSIVE MODE"))
            if session.scalar(select(User.id).limit(1)) or session.scalar(
                select(Workspace.id).limit(1)
            ):
                raise SystemExit("Refusing to initialize a populated database.")
            seed_demo(session)
            passwords = Passwords()
            for role, password in credentials.items():
                user = session.get_one(User, _fixture_id("user:" + role))
                user.password_hash = passwords.hash(SecretStr(password))
            manager = _fixture_id("user:manager")
            project = session.get_one(Project, _fixture_id("project:ecommerce"))
            project.name = "Checkout reliability (synthetic)"
            workspace = session.get_one(Workspace, project.workspace_id)
            workspace.name = "Orbit Engineering Demo"
            for key, title, parent, status in (
                ("mobile", "Mobile session renewal", "authentication", "todo"),
                ("sandbox", "Payment sandbox", "checkout", "todo"),
                ("runbook", "Release checklist", "qa", "todo"),
                ("metrics", "Instrument payment latency", None, "in_progress"),
                ("copy", "Release notes", "marketing", "in_progress"),
            ):
                task = Task(
                    id=_fixture_id("task:" + key),
                    workspace_id=workspace.id,
                    project_id=project.id,
                    title=title,
                    status=status,
                    priority="medium",
                    assigned_to=manager,
                    created_by=manager,
                )
                session.add(task)
                session.flush()
                if parent:
                    session.add(
                        TaskDependency(
                            project_id=project.id,
                            dependent_task_id=task.id,
                            prerequisite_task_id=_fixture_id("task:" + parent),
                        )
                    )
    finally:
        engine.dispose()


async def write(
    client, path, data=None, *, method="POST", version=None, expected=(200, 201)
):
    csrf = await client.get("/api/v1/auth/csrf")
    headers = {
        "Origin": str(client.base_url).rstrip("/"),
        "X-CSRF-Token": csrf.json()["csrf_token"],
        "Idempotency-Key": uuid4().hex,
    }
    if version:
        headers["X-Expected-Project-Version"] = str(version)
    response = await client.request(
        method, "/api/v1" + path, headers=headers, json=data
    )
    if response.status_code not in expected:
        raise RuntimeError(f"{method} {path} returned {response.status_code}")
    return response


async def populate():
    settings = Settings()
    if not settings.portfolio_demo or settings.database_name != "orchestrix_demo":
        raise SystemExit("Use only the isolated portfolio profile.")
    credentials = {
        "manager": os.environ["DEMO_OWNER_PASSWORD"],
        "viewer": os.environ["DEMO_VIEWER_PASSWORD"],
        "contributor": token_urlsafe(32),
    }
    if len(set(credentials.values())) != 3 or any(
        not 24 <= len(p) <= 128 for p in credentials.values()
    ):
        raise SystemExit("Supply distinct generated owner and viewer passwords.")
    initialize(settings, credentials)
    app = create_app(settings)
    async with AsyncExitStack() as stack:
        await stack.enter_async_context(app.router.lifespan_context(app))
        clients = {}
        for role, password in credentials.items():
            client = await stack.enter_async_context(
                httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=app),
                    base_url=settings.auth_trusted_origins[0],
                )
            )
            await write(
                client,
                "/auth/login",
                {"email": role + "@orchestrix.invalid", "password": password},
            )
            clients[role] = client
        owner, author, viewer = (
            clients["manager"],
            clients["contributor"],
            clients["viewer"],
        )
        github = ROOT + "/integrations/github"
        connection = await write(
            owner, github + "/connection", {"repository_id": "77"}, method="PUT"
        )
        cid = connection.json()["data"]["connection_id"]
        for path in ("/imports", "/sync"):
            await write(
                owner, github + path, {"connection_id": cid, "request_id": str(uuid4())}
            )
        await write(viewer, "/workspaces", {"name": "Forbidden"}, expected=(403,))
        for index, task in enumerate(("Authentication", "Checkout")):
            result = await write(
                author,
                "/updates",
                {
                    "project_id": PROJECT,
                    "note": task + " is blocked because OAuth tests failed.",
                    "task_id": str(_fixture_id("task:" + task.lower())),
                },
            )
            trace = json.loads(result.headers["X-Orchestrix-Workflow"])
            draft = result.json()["data"]
            if (
                not trace["events"]
                or not draft["evidence"]
                or draft["status"] != "draft"
            ):
                raise RuntimeError("Expected a grounded LangGraph draft")
            plan = "/plans/" + draft["proposal_id"]
            await write(author, plan + "/validate")
            await write(author, plan + "/submit")
            await write(
                viewer,
                plan + "/approve",
                version=draft["base_version"],
                expected=(403,),
            )
            if index == 0:
                # Fixed synthetic scenario only. Exercise the actual manager transaction once.
                await write(owner, plan + "/approve", version=draft["base_version"])
        for path in ("/graph", "/reports", "/audit"):
            (await owner.get("/api/v1" + ROOT + path)).raise_for_status()
        if (await viewer.get("/api/v1" + ROOT + "/audit")).status_code != 403:
            raise RuntimeError("Unexpected viewer audit access")
        answer = await write(
            owner,
            ROOT + "/questions",
            {"question": "What evidence supports Authentication?"},
        )
        if not answer.json()["data"]["evidence"]:
            raise RuntimeError("Expected cited answer")
        for client in clients.values():
            await write(client, "/auth/logout", expected=(204,))
        print(
            "Verified synthetic project, real approval, review queue, viewer denials and citations."
        )


if __name__ == "__main__":
    asyncio.run(populate())
