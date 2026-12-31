"""A second migration command must fail before reading or updating the revision."""

import pytest
from alembic import command
from alembic.util import CommandError
from sqlalchemy import Engine, text

from app.core.config import Settings
from tests.integration.conftest import migration_config


def test_busy_migration(migrated_engine: Engine, migrated_database: Settings) -> None:
    with migrated_engine.begin() as connection:
        connection.execute(text("SELECT pg_advisory_xact_lock(6839172041)"))
        with pytest.raises(CommandError, match="Another Orchestrix migration"):
            command.upgrade(migration_config(migrated_database), "head")
    command.upgrade(migration_config(migrated_database), "head")
