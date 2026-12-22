"""Provision scratch databases on the dedicated PostgreSQL test instance."""

from collections.abc import Iterator
from contextlib import contextmanager
from importlib.util import find_spec
from os import environ
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from pydantic_settings import SettingsConfigDict
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.database import create_migration_engine


class TestDatabaseSettings(Settings):
    model_config = SettingsConfigDict(env_prefix="ORCHESTRIX_TEST_")
    __test__ = False


def migration_config(settings: Settings) -> Config:
    config = Config(Path(__file__).resolve().parents[2] / "alembic.ini")
    config.attributes["settings"] = settings
    return config


@pytest.fixture(scope="session")
def postgres_settings(pytestconfig: pytest.Config) -> Settings:
    settings = TestDatabaseSettings(environment="testing", database_name="orchestrix_test")
    if settings.database_password is None:
        message = "Set ORCHESTRIX_TEST_DATABASE_PASSWORD for the dedicated PostgreSQL instance."
        if pytestconfig.getoption("--require-postgres"):
            pytest.fail(message)
        pytest.skip(message)
    return settings


@contextmanager
def disposable_database(maintenance: Settings) -> Iterator[Settings]:
    # Only the randomly named database created by this fixture can be dropped.
    name = f"orchestrix_test_{uuid4().hex}"
    engine = create_migration_engine(maintenance)
    try:
        with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
            quoted = connection.dialect.identifier_preparer.quote(name)
            connection.exec_driver_sql(f"CREATE DATABASE {quoted} TEMPLATE template0")
            try:
                yield maintenance.model_copy(update={"database_name": name})
            finally:
                connection.exec_driver_sql(f"DROP DATABASE {quoted}")
    finally:
        engine.dispose()


@pytest.fixture
def empty_database(postgres_settings: Settings) -> Iterator[Settings]:
    with disposable_database(postgres_settings) as settings:
        yield settings


@pytest.fixture
def empty_migration_config(empty_database: Settings) -> Config:
    return migration_config(empty_database)


@pytest.fixture
def plan_database(empty_database: Settings, empty_migration_config: Config) -> Settings:
    """Isolate API tests whose workspace and plan writes commit through the app."""
    command.upgrade(empty_migration_config, "head")
    return empty_database


@pytest.fixture
def plan_engine(plan_database: Settings) -> Iterator[Engine]:
    engine = create_migration_engine(plan_database)
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def semantic_migration_config(plan_database: Settings, plan_engine: Engine) -> Config:
    """Provision the extension only inside this test's disposable database."""
    with plan_engine.begin() as connection:
        available = connection.scalar(
            text("SELECT EXISTS (SELECT 1 FROM pg_available_extensions WHERE name = 'vector')")
        )
        if not available or find_spec("pgvector") is None:
            reason = "Optional tests require pgvector in PostgreSQL and the Python semantic extra."
            if environ.get("ORCHESTRIX_REQUIRE_SEMANTIC_TESTS") == "1":
                pytest.fail(reason)
            pytest.skip(reason)
        connection.exec_driver_sql("CREATE EXTENSION vector WITH SCHEMA public")
        connection.exec_driver_sql("CREATE SCHEMA orchestrix_vectors")
    config = Config(Path(__file__).resolve().parents[2] / "alembic-semantic.ini")
    config.attributes["settings"] = plan_database
    return config


@pytest.fixture
def semantic_database(plan_database: Settings, semantic_migration_config: Config) -> Settings:
    command.upgrade(semantic_migration_config, "head")
    return plan_database


@pytest.fixture(scope="session")
def migrated_database(postgres_settings: Settings) -> Iterator[Settings]:
    with disposable_database(postgres_settings) as settings:
        command.upgrade(migration_config(settings), "head")
        yield settings


@pytest.fixture(scope="session")
def migrated_engine(migrated_database: Settings) -> Iterator[Engine]:
    engine = create_migration_engine(migrated_database)
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def db_session(migrated_engine: Engine) -> Iterator[Session]:
    with (
        migrated_engine.connect() as connection,
        connection.begin() as transaction,
        Session(bind=connection, join_transaction_mode="create_savepoint") as session,
    ):
        try:
            yield session
        finally:
            session.close()
            transaction.rollback()
