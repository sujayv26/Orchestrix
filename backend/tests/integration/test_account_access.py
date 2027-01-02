"""Exercise verification and recovery against isolated PostgreSQL and in-memory mail."""

from datetime import UTC, datetime, timedelta
from secrets import token_urlsafe

import pytest
from sqlalchemy import select, update
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.auth import token_digest
from app.core.config import Settings
from app.models import EmailChallenge, VerifiedEmail
from tests.integration.api_helpers import browser, credentials, registration_code, write

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


async def test_email_proof_and_recovery(
    plan_database: Settings, plan_engine: Engine, capsys: pytest.CaptureFixture[str]
) -> None:
    account = credentials()
    email = account["email"]
    body = {**account, "full_name": "Test owner"}
    async with browser(
        plan_database, auth_recovery_enabled=True, auth_registration_limit=25
    ) as client:
        assert (await client.get("/api/v1/auth/options")).json() == {
            "register": True,
            "reset": True,
            "google": False,
        }
        assert (await write(client, "POST", "/auth/register", body)).status_code == 422
        old = await registration_code(client, email)
        code = await registration_code(client, email)
        assert (await write(client, "POST", "/auth/login", account)).status_code == 401
        with Session(plan_engine) as db:
            pending = db.scalars(select(EmailChallenge)).one()
            assert pending.digest == token_digest(code)
        for payload in (
            {**body, "code": old},
            {**body, "email": credentials()["email"], "code": code},
        ):
            assert (await write(client, "POST", "/auth/register", payload)).status_code == 400
        assert (
            await write(client, "POST", "/auth/register", {**body, "code": code})
        ).status_code == 204
        assert (
            await write(client, "POST", "/auth/register", {**body, "code": code})
        ).status_code == 400
        with Session(plan_engine) as db:
            assert db.scalars(select(VerifiedEmail)).one().email == email
        assert (await write(client, "POST", "/auth/login", account)).status_code == 200
        unknown = credentials()["email"]
        for recipient in (unknown, email):
            payload = {"email": recipient, "purpose": "reset"}
            assert (await write(client, "POST", "/auth/email-code", payload)).status_code == 204
        assert (unknown, "reset") not in client.inbox
        recovery = client.inbox[email, "reset"]
        assert (
            await write(client, "POST", "/auth/register", {**body, "code": recovery})
        ).status_code == 400
        new = {"email": email, "password": token_urlsafe(24)}
        reset = {**new, "code": recovery}
        assert (
            await write(client, "POST", "/auth/reset-password", {**reset, "password": "short"})
        ).status_code == 422
        assert (await write(client, "POST", "/auth/reset-password", reset)).status_code == 204
        assert (await client.get("/api/v1/auth/me")).status_code == 401
        assert (await write(client, "POST", "/auth/reset-password", reset)).status_code == 400
        assert (await write(client, "POST", "/auth/login", account)).status_code == 401
        assert (await write(client, "POST", "/auth/login", new)).status_code == 200
        logs = capsys.readouterr().err
        assert all(value not in logs for value in (code, recovery, email, new["password"]))


async def test_expiry_limits_and_disabled_recovery(
    plan_database: Settings, plan_engine: Engine
) -> None:
    account = credentials()
    async with browser(plan_database, auth_registration_limit=1) as client:
        email = account["email"]
        payload = {"email": email, "purpose": "register"}
        assert (await client.post("/api/v1/auth/email-code", json=payload)).status_code == 403
        assert (
            await write(client, "POST", "/auth/email-code", {**payload, "purpose": "reset"})
        ).status_code == 403
        code = await registration_code(client, email)
        assert (await write(client, "POST", "/auth/email-code", payload)).status_code == 429
        with Session(plan_engine) as db, db.begin():
            db.execute(
                update(EmailChallenge).values(expires_at=datetime.now(UTC) - timedelta(minutes=1))
            )
        registration = {**account, "code": code, "full_name": "Expired"}
        assert (await write(client, "POST", "/auth/register", registration)).status_code == 400
        assert (await write(client, "POST", "/auth/login", account)).status_code == 401
