"""Verify session ownership, rollback and operational behavior against PostgreSQL."""

from collections.abc import Iterator
from threading import Event
from typing import Annotated

import httpx
import pytest
from fastapi import Depends
from pydantic import SecretStr
from sqlalchemy import select, text
from sqlalchemy.exc import InvalidRequestError
from sqlalchemy.orm import Session
from sqlalchemy.pool import QueuePool

from app.core.config import Settings
from app.core.database import Database, get_session
from app.main import create_app
from app.models import User


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
def database(migrated_database: Settings) -> Iterator[Database]:
    database = Database(migrated_database)
    try:
        yield database
    finally:
        database.dispose()


def test_session_closes_and_rolls_back_uncommitted_work(database: Database) -> None:
    email = "uncommitted@lifecycle.example"
    pool = database.engine.pool
    assert isinstance(pool, QueuePool)
    with database.session() as session:
        session.add(User(full_name="Uncommitted", email=email))
        session.flush()
        assert session.scalar(select(User).where(User.email == email)) is not None
        assert pool.checkedout() == 1

    assert pool.checkedout() == 0
    with pytest.raises(InvalidRequestError):
        session.scalar(text("SELECT 1"))
    with database.session() as independent_session:
        assert independent_session.scalar(select(User).where(User.email == email)) is None


def test_service_transaction_rolls_back_and_supports_a_later_commit(database: Database) -> None:
    email = "transaction@lifecycle.example"
    with database.session() as session:
        with pytest.raises(RuntimeError, match="synthetic operation failure"), session.begin():
            session.add(User(full_name="Rolled back", email=email))
            session.flush()
            raise RuntimeError("synthetic operation failure")
        with session.begin():
            assert session.scalar(select(User).where(User.email == email)) is None
            session.add(User(full_name="Committed", email=email))

    with database.session() as next_session:
        user = next_session.scalar(select(User).where(User.email == email))
        assert user is not None
        assert user.full_name == "Committed"


@pytest.mark.anyio
async def test_fastapi_dependency_and_lifespan(migrated_database: Settings) -> None:
    app = create_app(migrated_database)
    sessions: list[Session] = []

    @app.get("/test-only-session")
    def use_session(session: Annotated[Session, Depends(get_session)]) -> None:
        session.execute(text("SELECT 1"))
        sessions.append(session)

    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client,
    ):
        database: Database = app.state.database
        pool = database.engine.pool
        assert isinstance(pool, QueuePool)
        for _ in range(2):
            assert (await client.get("/test-only-session")).status_code == 200
        assert sessions[0] is not sessions[1]
        assert pool.checkedout() == 0
        for session in sessions:
            with pytest.raises(InvalidRequestError):
                session.scalar(text("SELECT 1"))

    assert app.state.database is None
    assert isinstance(database.engine.pool, QueuePool)
    assert database.engine.pool.checkedin() == 0


@pytest.mark.anyio
@pytest.mark.parametrize("reachable", [True, False])
async def test_postgres_readiness_and_safe_failure(
    migrated_database: Settings, capsys: pytest.CaptureFixture[str], reachable: bool
) -> None:
    invalid_password = "synthetic-invalid-connection-secret"
    settings = migrated_database
    if not reachable:
        settings = settings.model_copy(update={"database_password": SecretStr(invalid_password)})
    app = create_app(settings)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client,
    ):
        response = await client.get("/ready")
        assert (await client.get("/health")).status_code == 200

    if reachable:
        assert response.status_code == 200
        assert response.json() == {
            "status": "ready",
            "checks": {"application": "ready", "database": "ready"},
        }
    else:
        assert response.status_code == 503
        assert response.json() == {
            "error": {
                "code": "SERVICE_UNAVAILABLE",
                "message": "Service Unavailable",
                "details": {},
            }
        }
        secret = migrated_database.database_password
        assert secret is not None
        captured = capsys.readouterr().err
        for value in (invalid_password, secret.get_secret_value(), migrated_database.database_name):
            assert value not in response.text
            assert value not in captured


@pytest.mark.anyio
async def test_readiness_deadline_preserves_liveness(
    migrated_database: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    release_driver = Event()
    calls: list[bool] = []

    def slow_probe(_database: Database) -> bool:
        calls.append(True)
        return release_driver.wait(5)

    monkeypatch.setattr(Database, "_ping", slow_probe)
    monkeypatch.setattr("app.core.database._READINESS_TIMEOUT_SECONDS", 0.05)
    app = create_app(migrated_database)
    try:
        async with (
            app.router.lifespan_context(app),
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://test"
            ) as client,
        ):
            assert (await client.get("/ready")).status_code == 503
            assert (await client.get("/ready")).status_code == 503
            assert (await client.get("/health")).status_code == 200
            assert calls == [True]
    finally:
        release_driver.set()
