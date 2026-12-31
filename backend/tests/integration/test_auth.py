"""Verify the browser authentication lifecycle against PostgreSQL."""

from datetime import UTC, datetime, timedelta

import pytest
from argon2 import PasswordHasher
from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.auth import token_digest
from app.core.config import Settings
from app.models import AuthSession, User
from tests.integration.api_helpers import (
    ORIGIN,
    browser,
    credentials,
    csrf_headers,
    registration_code,
    write,
)

pytestmark = pytest.mark.anyio
COOKIE = "__Host-orchestrix_session"


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


async def test_registration_password_login_rotation_and_logout(
    migrated_database: Settings, migrated_engine: Engine
) -> None:
    data = credentials()
    async with browser(migrated_database) as client:
        registration = await write(
            client,
            "POST",
            "/auth/register",
            {
                "full_name": "Registered User",
                "code": await registration_code(client, data["email"]),
                **data,
                "email": f" {data['email'].upper()} ",
            },
        )
        duplicate = await write(
            client,
            "POST",
            "/auth/register",
            {"full_name": "Other", "code": await registration_code(client, data["email"]), **data},
        )
        assert duplicate.status_code == registration.status_code == 204
        with Session(migrated_engine) as db:
            user = db.scalars(select(User).where(User.email == data["email"])).one()
            assert user.password_hash is not None
            assert user.password_hash != data["password"]
            assert PasswordHasher().verify(user.password_hash, data["password"])
            # A previously supported Argon2id cost is upgraded on successful sign-in.
            user.password_hash = PasswordHasher(time_cost=1, memory_cost=12288).hash(
                data["password"]
            )
            db.commit()

        login = await write(client, "POST", "/auth/login", data)
        assert login.status_code == 200
        assert set(login.json()) == {"id", "email", "full_name"}
        assert login.json()["full_name"] == "Registered User"
        assert login.headers["cache-control"] == "no-store"
        header = next(
            value for value in login.headers.get_list("set-cookie") if value.startswith(COOKIE)
        )
        assert all(
            flag in header
            for flag in ("HttpOnly", "Secure", "Path=/", "SameSite=strict", "Max-Age=28800")
        )
        assert "Domain=" not in header
        first_token = client.cookies.get(COOKIE)
        assert first_token is not None
        assert (await client.get("/api/v1/auth/me")).json() == login.json()
        with Session(migrated_engine) as db:
            stored = db.scalars(
                select(AuthSession).where(AuthSession.token_digest == token_digest(first_token))
            ).one()
            assert stored.token_digest != first_token.encode()
            assert stored.expires_at - stored.created_at == timedelta(hours=8)
            assert stored.last_seen_at > stored.created_at
            rehashed = db.get(User, stored.user_id)
            assert rehashed is not None and rehashed.password_hash is not None
            assert not PasswordHasher(
                time_cost=2, memory_cost=19456, parallelism=1
            ).check_needs_rehash(rehashed.password_hash)

        old_csrf = await csrf_headers(client)
        assert (
            await client.post("/api/v1/auth/login", json=data, headers=old_csrf)
        ).status_code == 200
        second_token = client.cookies.get(COOKIE)
        assert second_token is not None and second_token != first_token
        assert (await client.post("/api/v1/auth/logout", headers=old_csrf)).status_code == 403
        assert (await write(client, "POST", "/auth/logout")).status_code == 204
        assert (await client.get("/api/v1/auth/me")).status_code == 401
        for token in (first_token, second_token):
            response = await client.get("/api/v1/auth/me", headers={"Cookie": f"{COOKIE}={token}"})
            assert response.status_code == 401
        with Session(migrated_engine) as db:
            reasons = {
                item.revocation_reason
                for item in db.scalars(
                    select(AuthSession).where(
                        AuthSession.token_digest.in_(
                            [token_digest(first_token), token_digest(second_token)]
                        )
                    )
                )
            }
            assert reasons == {"rotation", "logout"}


async def test_login_errors_are_generic_and_credentials_are_redacted(
    migrated_database: Settings, migrated_engine: Engine, capsys: pytest.CaptureFixture[str]
) -> None:
    data = credentials()
    async with browser(migrated_database, auth_login_limit=20) as client:
        await write(
            client,
            "POST",
            "/auth/register",
            {"full_name": "User", "code": await registration_code(client, data["email"]), **data},
        )
        unknown = await write(client, "POST", "/auth/login", credentials())
        wrong = await write(client, "POST", "/auth/login", {**data, "password": "wrong"})
        fixture_email = f"fixture-{data['email']}"
        with Session(migrated_engine) as db, db.begin():
            user = db.scalars(select(User).where(User.email == data["email"])).one()
            user.is_active = False
            db.add(User(full_name="Fixture", email=fixture_email))
        inactive = await write(client, "POST", "/auth/login", data)
        synthetic = await write(client, "POST", "/auth/login", {**data, "email": fixture_email})
    assert (
        unknown.status_code
        == wrong.status_code
        == inactive.status_code
        == synthetic.status_code
        == 401
    )
    assert unknown.json() == wrong.json() == inactive.json() == synthetic.json()
    assert data["password"] not in capsys.readouterr().err


@pytest.mark.parametrize("reason", ["idle", "absolute", "inactive"])
async def test_expired_or_inactive_sessions_are_rejected(
    migrated_database: Settings, migrated_engine: Engine, reason: str
) -> None:
    data = credentials()
    async with browser(migrated_database) as client:
        assert (
            await write(
                client,
                "POST",
                "/auth/register",
                {
                    "full_name": "Test User",
                    "code": await registration_code(client, data["email"]),
                    **data,
                },
            )
        ).status_code == 204
        assert (await write(client, "POST", "/auth/login", data)).status_code == 200
        digest = token_digest(client.cookies.get(COOKIE))
        with Session(migrated_engine) as db, db.begin():
            record = db.scalars(select(AuthSession).where(AuthSession.token_digest == digest)).one()
            user = db.get(User, record.user_id)
            assert user is not None
            now = datetime.now(UTC)
            if reason == "inactive":
                user.is_active = False
            elif reason == "idle":
                record.created_at = now - timedelta(hours=2)
                record.last_seen_at = now - timedelta(minutes=31)
            else:
                record.created_at = now - timedelta(hours=9)
                record.last_seen_at = now - timedelta(hours=2)
                record.expires_at = now - timedelta(hours=1)
        assert (await client.get("/api/v1/auth/me")).status_code == 401
        if reason == "inactive":
            with Session(migrated_engine) as db:
                record = db.scalars(
                    select(AuthSession).where(AuthSession.token_digest == digest)
                ).one()
                assert record.revocation_reason == "inactive"


async def test_csrf_registration_limits_and_forged_cookie(migrated_database: Settings) -> None:
    data = {**credentials(), "full_name": "Test User", "code": "x" * 43}
    async with browser(migrated_database, register=False) as client:
        assert (await write(client, "POST", "/auth/register", data)).status_code == 403
    async with browser(migrated_database, auth_registration_limit=1, auth_login_limit=1) as client:
        data["code"] = await registration_code(client, data["email"])
        headers = await csrf_headers(client)
        for bogus in (
            {},
            {**headers, "Origin": "https://untrusted.example"},
            {**headers, "X-CSRF-Token": "bad"},
        ):
            assert (
                await client.post("/api/v1/auth/register", headers=bogus, json=data)
            ).status_code == 403
        preflight = await client.options(
            "/api/v1/auth/login",
            headers={
                "Origin": "https://untrusted.example",
                "Access-Control-Request-Method": "POST",
            },
        )
        assert "access-control-allow-origin" not in preflight.headers
        assert (
            await client.post("/api/v1/auth/register", headers=headers, json=data)
        ).status_code == 204
        limited = await write(client, "POST", "/auth/register", data)
        assert limited.status_code == 429 and limited.headers["retry-after"] == "60"
        creds = {key: data[key] for key in ("email", "password")}
        assert (
            await write(client, "POST", "/auth/login", {**creds, "password": "incorrect"})
        ).status_code == 401
        assert (await write(client, "POST", "/auth/login", creds)).status_code == 429
        forged = await client.get("/api/v1/auth/me", headers={"Cookie": f"{COOKIE}=invalid"})
        assert forged.status_code == 401
        allowed = await client.options(
            "/api/v1/auth/login",
            headers={
                "Origin": ORIGIN,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "X-CSRF-Token",
            },
        )
        assert allowed.headers["access-control-allow-origin"] == ORIGIN
