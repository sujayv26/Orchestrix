"""Verify that the opt-in migration preserves core evidence and its constraints."""

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import select, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.proposal_models import Document, DocumentVersion
from tests.integration.test_schema import add_scope


def test_optional_upgrade_and_downgrade_preserve_existing_versions(
    plan_engine: Engine,
    empty_migration_config: Config,
    semantic_migration_config: Config,
) -> None:
    original = "📝 Existing source \nOAuth callback must be validated."
    with Session(plan_engine) as db, db.begin():
        scope = add_scope(db)
        document = Document(
            project_id=scope.project.id,
            workspace_id=scope.workspace.id,
            title="Preexisting note",
            source_type="manual_note",
            created_by=scope.user.id,
        )
        db.add(document)
        db.flush()
        version = DocumentVersion(
            project_id=scope.project.id,
            document_id=document.id,
            version=1,
            content=original,
            content_hash="original-demo",
            created_by=scope.user.id,
        )
        db.add(version)
        db.flush()
        project_id = scope.project.id
        version_id = version.id

    command.upgrade(semantic_migration_config, "head")
    command.check(semantic_migration_config)
    command.check(empty_migration_config)
    insert = text("""
        INSERT INTO orchestrix_vectors.embeddings (
            project_id, document_version_id, model_name, model_revision, preprocessing,
            chunk_index, excerpt_start, excerpt_end, embedding
        ) VALUES (
            :project_id, :version_id, 'test', '1', 'test', 0, 0, 20, CAST(:vector AS public.vector)
        )
        """)
    vector = "[1," + ",".join(["0"] * 383) + "]"
    with plan_engine.begin() as connection:
        connection.execute(
            insert, {"project_id": project_id, "version_id": version_id, "vector": vector}
        )
    with pytest.raises(IntegrityError), plan_engine.begin() as connection:
        connection.execute(
            insert, {"project_id": project_id, "version_id": version_id, "vector": vector}
        )
    command.downgrade(semantic_migration_config, "base")
    with Session(plan_engine) as db:
        assert db.scalar(text("SELECT to_regclass('orchestrix_vectors.embeddings')")) is None
        assert db.scalar(text("SELECT to_regtype('public.vector') IS NOT NULL"))
        assert (
            db.scalar(select(DocumentVersion.content).where(DocumentVersion.id == version_id))
            == original
        )
    command.upgrade(semantic_migration_config, "head")
    command.check(semantic_migration_config)
    command.check(empty_migration_config)
