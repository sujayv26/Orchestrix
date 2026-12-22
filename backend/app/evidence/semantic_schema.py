"""Separate metadata for the optional pgvector migration track."""

from importlib import import_module

from sqlalchemy import (
    CheckConstraint,
    Column,
    ForeignKeyConstraint,
    Index,
    Integer,
    MetaData,
    String,
    Table,
    UniqueConstraint,
    Uuid,
    func,
)

from app.evidence.embeddings import DIMENSIONS

SCHEMA = "orchestrix_vectors"


def semantic_metadata() -> MetaData:
    vector_type = import_module("pgvector.sqlalchemy").Vector
    metadata = MetaData()
    # Alembic needs the referenced keys to resolve this external foreign key.
    Table(
        "document_versions",
        metadata,
        Column("project_id", Uuid),
        Column("id", Uuid),
        info={"external": True},
    )
    Table(
        "embeddings",
        metadata,
        Column("id", Uuid, primary_key=True, server_default=func.gen_random_uuid()),
        Column("project_id", Uuid, nullable=False),
        Column("document_version_id", Uuid, nullable=False),
        Column("model_name", String(120), nullable=False),
        Column("model_revision", String(80), nullable=False),
        Column("preprocessing", String(80), nullable=False),
        Column("chunk_index", Integer, nullable=False),
        Column("excerpt_start", Integer, nullable=False),
        Column("excerpt_end", Integer, nullable=False),
        Column("embedding", vector_type(DIMENSIONS), nullable=False),
        ForeignKeyConstraint(
            ["project_id", "document_version_id"],
            ["document_versions.project_id", "document_versions.id"],
            name="fk_embeddings_version",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "document_version_id",
            "model_name",
            "model_revision",
            "preprocessing",
            "chunk_index",
            name="uq_embeddings_version_model_chunk",
        ),
        CheckConstraint(
            "chunk_index >= 0 AND excerpt_start >= 0 AND excerpt_end > excerpt_start",
            name="ck_embeddings_range",
        ),
        Index(
            "ix_embeddings_project_model",
            "project_id",
            "model_name",
            "model_revision",
            "preprocessing",
        ),
        schema=SCHEMA,
    )
    return metadata
