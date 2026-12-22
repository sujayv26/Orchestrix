"""Run the semantic schema independently from core Alembic migrations."""

from alembic import context
from alembic.util import CommandError
from sqlalchemy import text
from sqlalchemy.schema import SchemaItem

from app.core.config import Settings
from app.core.database import create_migration_engine
from app.evidence.semantic_schema import SCHEMA, semantic_metadata


def include_name(name: str | None, type_: str, parent_names: object) -> bool:
    return type_ != "schema" or name == SCHEMA


def include_object(
    obj: SchemaItem, name: str | None, type_: str, reflected: bool, compare_to: SchemaItem | None
) -> bool:
    return type_ != "table" or not obj.info.get("external", False)


def run_migrations() -> None:
    """Leave extension and namespace provisioning to the database administrator."""
    settings = context.config.attributes.get("settings") or Settings()
    if settings.database_password is None:
        raise CommandError("Configure PostgreSQL before running semantic migrations.")
    engine = create_migration_engine(settings)
    try:
        with engine.connect() as connection:
            if not connection.scalar(text("SELECT to_regtype('public.vector') IS NOT NULL")):
                raise CommandError("Provision pgvector in the public schema first.")
            if not connection.scalar(
                text("SELECT to_regnamespace('orchestrix_vectors') IS NOT NULL")
            ):
                raise CommandError("Provision the orchestrix_vectors schema first.")
            if not connection.scalar(
                text("SELECT to_regclass('public.document_versions') IS NOT NULL")
            ):
                raise CommandError("Apply the core migrations first.")
            connection.rollback()
            context.configure(
                connection=connection,
                target_metadata=semantic_metadata(),
                include_schemas=True,
                include_name=include_name,
                include_object=include_object,
                version_table="alembic_version",
                version_table_schema=SCHEMA,
            )
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()


if context.is_offline_mode():
    raise CommandError("Semantic migrations require a provisioned PostgreSQL connection.")
run_migrations()
