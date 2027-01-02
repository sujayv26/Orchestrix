"""Integration tests for Google OAuth start/callback lifecycle against PostgreSQL."""

from time import time
from urllib.parse import parse_qs, urlsplit
from uuid import UUID, uuid4

import httpx
import pytest
from pydantic import SecretStr
from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.main import create_app
from app.models import AuthSession, User, VerifiedEmail
from tests.google_provider import GoogleProvider
from tests.integration.api_helpers import (
    ORIGIN,
    BrowserClient,
    create_project,
    create_workspace,
    credentials,
    registration_code,
    write,
)

pytestmark = pytest.mark.anyio
COOKIE = "__Host-orchestrix_session"
OAUTH_COOKIE = "__Host-orchestrix_oauth"
CLIENT_ID = "integration-client.apps.googleusercontent.com"
REDIRECT_URI = f"{ORIGIN}/api/v1/auth/google/callback"


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


provider = GoogleProvider()


def _google_settings(settings: Settings, *, register: bool) -> Settings:
    return settings.model_copy(
        update={
            "auth_trusted_origins": (ORIGIN,),
            "auth_registration_enabled": register,
            "google_oauth_enabled": True,
            "google_oauth_client_id": CLIENT_ID,
            "google_oauth_client_secret": SecretStr("integration-google-secret-123456"),
            "google_oauth_redirect_uri": REDIRECT_URI,
        }
    )


def _mock_google(sub: str, email: str, name: str, nonce_box: list[str]) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "GET":
            return provider.certificates(request)
        assert str(request.url) == "https://oauth2.googleapis.com/token"
        token = provider.sign(
            {
                "iss": "https://accounts.google.com",
                "aud": CLIENT_ID,
                "exp": int(time()) + 300,
                "nonce": nonce_box[0],
                "sub": sub,
                "email": email,
                "email_verified": True,
                "name": name,
                "auth_time": int(time()),
                "hd": email.split("@")[1] if name != "Third party" else None,
            }
        )
        return httpx.Response(200, json={"id_token": token})

    return httpx.MockTransport(handler)


async def test_google_oauth_signup_login_rotation_and_conflict(
    migrated_database: Settings, migrated_engine: Engine
) -> None:
    sub = f"google-sub-{uuid4().hex}"
    email = f"google-{uuid4().hex}@example.com"
    nonce_box = [""]
    settings = _google_settings(migrated_database, register=True)
    app = create_app(settings)
    app.state.google_oauth_transport = _mock_google(sub, email, "Google Tester", nonce_box)

    async with app.router.lifespan_context(app), BrowserClient(app) as client:
        options = await client.get("/api/v1/auth/options")
        assert options.status_code == 200
        assert options.json()["google"] is True

        # Start flow
        start = await client.get("/api/v1/auth/google/start", follow_redirects=False)
        assert start.status_code == 302
        oauth_header = next(
            v for v in start.headers.get_list("set-cookie") if v.startswith(OAUTH_COOKIE)
        )
        assert "SameSite=lax" in oauth_header and "HttpOnly" in oauth_header
        query = parse_qs(urlsplit(start.headers["location"]).query)
        assert query["state"][0]
        nonce_box[0] = query["nonce"][0]

        # Tampered state is rejected
        bad = await client.get(
            "/api/v1/auth/google/callback",
            params={"code": "auth-code", "state": "tampered"},
            follow_redirects=False,
        )
        assert bad.status_code == 303
        assert bad.headers["location"] == "/?access=signin&oauth_error=invalid_state"

        # Valid callback creates Google user + VerifiedEmail + strict session cookie
        start2 = await client.get("/api/v1/auth/google/start", follow_redirects=False)
        query2 = parse_qs(urlsplit(start2.headers["location"]).query)
        state2 = query2["state"][0]
        nonce_box[0] = query2["nonce"][0]

        callback = await client.get(
            "/api/v1/auth/google/callback",
            params={"code": "auth-code-1", "state": state2},
            follow_redirects=False,
        )
        assert callback.status_code == 303
        assert callback.headers["location"] == "/"
        session_header = next(
            v for v in callback.headers.get_list("set-cookie") if v.startswith(COOKIE)
        )
        assert "SameSite=strict" in session_header and "HttpOnly" in session_header
        first_token = client.cookies.get(COOKIE)
        assert first_token is not None

        me = await client.get("/api/v1/auth/me")
        assert me.status_code == 200
        assert me.json()["email"] == email

        with Session(migrated_engine) as db:
            user = db.scalars(select(User).where(User.email == email)).one()
            assert user.auth_provider == "google"
            assert user.external_subject == sub
            assert user.password_hash is None
            assert db.get(VerifiedEmail, user.id) is not None

        # Returning Google login rotates previous session
        start3 = await client.get("/api/v1/auth/google/start", follow_redirects=False)
        query3 = parse_qs(urlsplit(start3.headers["location"]).query)
        nonce_box[0] = query3["nonce"][0]
        callback2 = await client.get(
            "/api/v1/auth/google/callback",
            params={"code": "auth-code-2", "state": query3["state"][0]},
            follow_redirects=False,
        )
        assert callback2.status_code == 303
        assert client.cookies.get(COOKIE) != first_token

        with Session(migrated_engine) as db:
            sessions = db.scalars(select(AuthSession).where(AuthSession.user_id == user.id)).all()
            assert len(sessions) == 2
            assert sum(1 for s in sessions if s.revocation_reason == "rotation") == 1


async def test_google_oauth_blocks_silent_link_and_closed_registration(
    migrated_database: Settings,
) -> None:
    nonce_box = [""]
    pw_data = credentials()
    settings = _google_settings(migrated_database, register=True)
    app = create_app(settings)
    app.state.google_oauth_transport = _mock_google(
        f"conflict-sub-{uuid4().hex}", pw_data["email"], "Conflict User", nonce_box
    )

    async with app.router.lifespan_context(app), BrowserClient(app) as client:
        code = await registration_code(client, pw_data["email"])
        reg = await write(
            client, "POST", "/auth/register", {"full_name": "Existing", "code": code, **pw_data}
        )
        assert reg.status_code == 204

        start = await client.get("/api/v1/auth/google/start", follow_redirects=False)
        query = parse_qs(urlsplit(start.headers["location"]).query)
        nonce_box[0] = query["nonce"][0]
        conflict = await client.get(
            "/api/v1/auth/google/callback",
            params={"code": "auth-code", "state": query["state"][0]},
            follow_redirects=False,
        )
        assert conflict.status_code == 303
        assert conflict.headers["location"] == "/?access=signin&oauth_error=account_conflict"

    # Closed registration rejects unknown Google user
    closed_settings = _google_settings(migrated_database, register=False)
    closed_app = create_app(closed_settings)
    closed_app.state.google_oauth_transport = _mock_google(
        f"new-sub-{uuid4().hex}", f"new-{uuid4().hex}@example.com", "New User", nonce_box
    )
    async with closed_app.router.lifespan_context(closed_app), BrowserClient(closed_app) as client:
        start = await client.get("/api/v1/auth/google/start", follow_redirects=False)
        query = parse_qs(urlsplit(start.headers["location"]).query)
        nonce_box[0] = query["nonce"][0]
        rejected = await client.get(
            "/api/v1/auth/google/callback",
            params={"code": "auth-code", "state": query["state"][0]},
            follow_redirects=False,
        )
        assert rejected.status_code == 303
        assert rejected.headers["location"] == "/?access=signin&oauth_error=registration_closed"


async def _callback(client: BrowserClient, nonce: list[str], *, target: str = "") -> httpx.Response:
    if target:
        payload = {} if target == "account" else {"space": target}
        auth = await write(client, "POST", "/auth/google/reauth", payload)
        assert auth.status_code == 200
        url = auth.json()["url"]
    else:
        auth = await client.get("/api/v1/auth/google/start")
        assert auth.status_code == 302
        url = auth.headers["location"]
    query = parse_qs(urlsplit(url).query)
    if target:
        assert query["max_age"] == ["0"]
    nonce[0] = query["nonce"][0]
    return await client.get(
        "/api/v1/auth/google/callback", params={"code": "offline", "state": query["state"][0]}
    )


async def test_mailbox_proof_bound_to_browser_and_one_time(plan_database: Settings) -> None:
    email = credentials()["email"]
    nonce = [""]
    app = create_app(_google_settings(plan_database, register=True))
    app.state.google_oauth_transport = _mock_google("external", email, "Third party", nonce)
    path = "/auth/google/confirm"
    async with app.router.lifespan_context(app), BrowserClient(app) as client:
        delivery = app.state.mailer
        app.state.mailer = None
        assert "unverified_email" in (await _callback(client, nonce)).headers["location"]
        app.state.mailer = delivery
        assert (await _callback(client, nonce)).headers["location"] == "/?access=google"
        assert (await client.get("/api/v1/auth/me")).status_code == 401
        code = {"code": client.inbox[email, "google"]}
        async with BrowserClient(app) as other:
            assert (await write(other, "POST", path, code)).status_code == 400
        assert (await client.post("/api/v1" + path, json=code)).status_code == 403
        assert (await write(client, "POST", path, code)).status_code == 200
        assert (await client.get("/api/v1/auth/me")).json()["email"] == email
        assert (await write(client, "POST", path, code)).status_code == 400


async def test_google_recovery_isolation_and_bound_closure(plan_database: Settings) -> None:
    email = credentials()["email"]
    nonce = [""]
    config = _google_settings(plan_database, register=True).model_copy(
        update={
            "saas_enabled": True,
            "auth_recovery_enabled": True,
            "auth_login_limit": 50,
        }
    )
    app = create_app(config)

    def provider_for(subject: str, address: str) -> None:
        app.state.google_oauth_transport = _mock_google(subject, address, "Reviewer", nonce)

    async with app.router.lifespan_context(app), BrowserClient(app) as client:
        provider_for("alice", email)
        assert (await _callback(client, nonce)).headers["location"] == "/"
        actor = (await client.get("/api/v1/auth/me")).json()
        space = await create_workspace(client)
        project = (await create_project(client, space)).json()["data"]["id"]
        assert (
            await write(client, "POST", "/auth/email-code", {"email": email, "purpose": "reset"})
        ).status_code == 204
        assert (email, "reset") not in client.inbox
        assert (await write(client, "POST", "/auth/logout")).status_code == 204
        assert (await client.get("/api/v1/auth/me")).status_code == 401
        provider_for("alice", credentials()["email"])
        assert "account_conflict" in (await _callback(client, nonce)).headers["location"]
        provider_for("alice", email)
        assert (await _callback(client, nonce)).headers["location"] == "/"
        assert (await client.get("/api/v1/auth/me")).json() == actor
        close = {"google": True}
        account = "/beta/account"
        assert (await write(client, "DELETE", account, close)).status_code == 403
        assert (await client.post("/api/v1/auth/google/reauth", json={})).status_code == 403
        provider_for("bob", credentials()["email"])
        assert (
            "reauth=failed"
            in (await _callback(client, nonce, target="account")).headers["location"]
        )
        async with BrowserClient(app) as other:
            assert (await _callback(other, nonce)).headers["location"] == "/"
            assert (await other.get(f"/api/v1/projects/{project}")).status_code == 404
            assert (await other.get(f"/api/v1/workspaces/{space}")).status_code == 404
            provider_for("alice", email)
            assert (await _callback(other, nonce)).headers["location"] == "/"
            assert (
                "verified" in (await _callback(client, nonce, target="account")).headers["location"]
            )
            assert (await write(other, "DELETE", account, close)).status_code == 403
            assert (await write(client, "DELETE", account, close)).status_code == 409
            assert (await write(client, "DELETE", account, close)).status_code == 403
            workspace = f"/beta/spaces/{space}"
            assert (
                "verified"
                in (await _callback(client, nonce, target=str(space))).headers["location"]
            )
            assert (await write(client, "DELETE", account, close)).status_code == 403
            assert (
                "verified"
                in (await _callback(client, nonce, target=str(space))).headers["location"]
            )
            assert (await write(client, "DELETE", workspace, close)).status_code == 204
            assert (
                "verified" in (await _callback(client, nonce, target="account")).headers["location"]
            )
            assert (await write(client, "DELETE", account, close)).status_code == 204
            assert (await other.get("/api/v1/auth/me")).status_code == 401
            with Session(app.state.database.engine) as db:
                user = db.get(User, UUID(actor["id"]))
                assert user and not user.is_active and not user.external_subject
                assert not user.auth_provider and not db.get(VerifiedEmail, user.id)


async def test_google_allowlist_and_limit(plan_database: Settings) -> None:
    nonce = [""]
    settings = _google_settings(plan_database, register=True).model_copy(
        update={
            "google_oauth_allowed_emails": frozenset({"allowed@example.test"}),
            "auth_login_limit": 2,
        }
    )
    app = create_app(settings)
    app.state.google_oauth_transport = _mock_google(
        "other", "outsider@example.test", "Other", nonce
    )
    async with app.router.lifespan_context(app), BrowserClient(app) as client:
        assert "failed" in (await _callback(client, nonce)).headers["location"]
        assert (await client.get("/api/v1/auth/me")).status_code == 401
        assert (await client.get("/api/v1/auth/google/start")).status_code == 429
