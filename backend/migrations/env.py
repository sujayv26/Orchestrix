"""Bind Alembic to the backend model registry and database configuration."""

from alembic import context
from alembic.util import CommandError
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

import app.github.models  # noqa: F401
import app.planning.models  # noqa: F401
import app.proposal_models  # noqa: F401
from app.core.config import Settings
from app.core.database import create_migration_engine
from app.workspace_models import WorkspaceAuditEvent

target_metadata = WorkspaceAuditEvent.metadata


def run_migrations_offline() -> None:
    """Render PostgreSQL migration SQL without connecting."""
    context.configure(dialect_name="postgresql", target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run schema changes with the same validated settings as the application."""
    settings = context.config.attributes.get("settings") or Settings()
    if settings.database_password is None:
        raise CommandError("Configure the PostgreSQL password before running migrations.")
    engine = create_migration_engine(settings)
    try:
        with engine.begin() as connection:
            # Serialize all online Alembic commands before inspecting the current revision.
            if not connection.scalar(text("SELECT pg_try_advisory_xact_lock(6839172041)")):
                raise CommandError("Another Orchestrix migration is running.")
            context.configure(
                connection=connection,
                target_metadata=target_metadata,
                compare_server_default=True,
            )
            with context.begin_transaction():
                context.run_migrations()
    except SQLAlchemyError as exc:
        raise CommandError(f"PostgreSQL migration failed ({type(exc).__name__}).") from None
    finally:
        engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
