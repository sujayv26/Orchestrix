"""Synchronous PostgreSQL engines and request-scoped SQLAlchemy sessions."""

from asyncio import Task, create_task, shield, timeout, to_thread
from collections.abc import Iterator
from contextlib import contextmanager

from fastapi import HTTPException, Request, status
from sqlalchemy import URL, Engine, create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import NullPool

from app.core.config import Settings
from app.core.logging import logger

_CONNECT_TIMEOUT_SECONDS = 2
_READINESS_TIMEOUT_SECONDS = 3


def _connection_parameters(settings: Settings) -> tuple[URL, dict[str, str | int]]:
    if settings.database_password is None:
        raise ValueError("Database password is required for PostgreSQL connections")
    url = URL.create(
        "postgresql+psycopg",
        username=settings.database_user,
        password=settings.database_password.get_secret_value(),
        host=settings.database_host,
        port=settings.database_port,
        database=settings.database_name,
    )
    connect_args: dict[str, str | int] = {
        "sslmode": settings.database_sslmode,
        "connect_timeout": _CONNECT_TIMEOUT_SECONDS,
        "tcp_user_timeout": 2000,
        "keepalives_idle": 5,
        "keepalives_interval": 2,
        "keepalives_count": 2,
    }
    return url, connect_args


def create_migration_engine(settings: Settings) -> Engine:
    """Create a non-pooled engine for a one-shot database command."""
    url, connect_args = _connection_parameters(settings)
    return create_engine(url, connect_args=connect_args, poolclass=NullPool, hide_parameters=True)


class Database:
    """Own the connection pools for one application lifespan."""

    def __init__(self, settings: Settings) -> None:
        url, connect_args = _connection_parameters(settings)
        self.engine = create_engine(
            url,
            connect_args=connect_args,
            pool_pre_ping=True,
            pool_size=settings.database_pool_size,
            max_overflow=1,
            pool_timeout=3,
            hide_parameters=True,
        )
        self._session_factory = sessionmaker(self.engine, close_resets_only=False)
        self._probe_engine = create_engine(
            url,
            connect_args={**connect_args, "options": "-c statement_timeout=1000"},
            poolclass=NullPool,
            isolation_level="AUTOCOMMIT",
            skip_autocommit_rollback=True,
            hide_parameters=True,
        )
        self._probe_task: Task[bool] | None = None

    @contextmanager
    def session(self) -> Iterator[Session]:
        """Supply a session that closes and rolls back uncommitted work on exit."""
        with self._session_factory() as session:
            yield session

    def dispose(self) -> None:
        """Close pooled connections at application shutdown."""
        self.engine.dispose()
        self._probe_engine.dispose()

    def _ping(self) -> bool:
        try:
            with self._probe_engine.connect() as connection:
                return bool(connection.execute(text("SELECT 1")).scalar_one() == 1)
        except SQLAlchemyError as exc:
            logger.warning(
                "database.readiness_failed", extra={"exception_type": type(exc).__name__}
            )
            return False

    async def is_ready(self) -> bool:
        """Bound the HTTP wait for a lightweight, independent connectivity check."""
        # Concurrent callers share a probe, even if a driver call outlives an HTTP deadline.
        if self._probe_task is None or self._probe_task.done():
            self._probe_task = create_task(to_thread(self._ping))
        try:
            async with timeout(_READINESS_TIMEOUT_SECONDS):
                return await shield(self._probe_task)
        except TimeoutError:
            logger.warning("database.readiness_timed_out")
            return False


def get_session(request: Request) -> Iterator[Session]:
    """Provide one session per request. Application services own transaction boundaries."""
    database: Database | None = request.app.state.database
    if database is None:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE)
    with database.session() as session:
        settings = request.app.state.browser_security.settings
        if settings.saas_enabled:
            from sqlalchemy import event

            from app.quotas import enforce_storage

            session.info["settings"] = settings
            event.listen(session, "after_flush", enforce_storage)
        yield session
