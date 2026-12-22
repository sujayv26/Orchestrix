"""Project-scoped persistence and exact pgvector ranking of derived chunks."""

from collections.abc import Sequence
from importlib import import_module
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.evidence.embeddings import ChunkVector, EmbeddingModel
from app.evidence.schemas import EvidenceMatch
from app.models import Project

_ACTIVE_CURRENT = """
    FROM orchestrix_vectors.embeddings AS e
    JOIN document_versions AS v
      ON v.project_id = e.project_id AND v.id = e.document_version_id
    JOIN documents AS d ON d.project_id = v.project_id AND d.id = v.document_id
    WHERE e.project_id = :project_id AND d.workspace_id = :workspace_id
      AND d.source_type = 'manual_note' AND d.archived_at IS NULL
      AND e.model_name = :model_name AND e.model_revision = :revision
      AND e.preprocessing = :preprocessing
      AND v.version = (
          SELECT latest.version FROM document_versions AS latest
          WHERE latest.document_id = d.id AND latest.project_id = d.project_id
          ORDER BY latest.version DESC LIMIT 1
      )
"""


def _model_values(model: EmbeddingModel) -> dict[str, str]:
    return {
        "model_name": model.name,
        "revision": model.revision,
        "preprocessing": model.preprocessing,
    }


def _vector(values: Sequence[float]) -> str:
    adapter = import_module("pgvector").Vector(list(values))
    return str(adapter.to_text())


def provisioned(db: Session) -> bool:
    return bool(db.scalar(text("SELECT to_regclass('orchestrix_vectors.embeddings') IS NOT NULL")))


def has_current_vectors(db: Session, project: Project, model: EmbeddingModel) -> bool:
    params = {
        "project_id": project.id,
        "workspace_id": project.workspace_id,
        **_model_values(model),
    }
    return bool(db.scalar(text(f"SELECT EXISTS (SELECT 1 {_ACTIVE_CURRENT})"), params))


def chunk_count(db: Session, project_id: UUID, version_id: UUID, model: EmbeddingModel) -> int:
    return int(
        db.execute(
            text("""
        SELECT count(*) FROM orchestrix_vectors.embeddings
        WHERE project_id = :project_id AND document_version_id = :version_id
          AND model_name = :model_name AND model_revision = :revision
          AND preprocessing = :preprocessing
        """),
            {"project_id": project_id, "version_id": version_id, **_model_values(model)},
        ).scalar_one()
    )


def write_chunks(
    db: Session,
    project_id: UUID,
    version_id: UUID,
    model: EmbeddingModel,
    chunks: Sequence[ChunkVector],
) -> None:
    db.execute(
        text("""
        INSERT INTO orchestrix_vectors.embeddings (
            project_id, document_version_id, model_name, model_revision, preprocessing,
            chunk_index, excerpt_start, excerpt_end, embedding
        ) VALUES (
            :project_id, :version_id, :model_name, :revision, :preprocessing,
            :index, :start, :end, CAST(:embedding AS public.vector(384))
        ) ON CONFLICT ON CONSTRAINT uq_embeddings_version_model_chunk DO NOTHING
        """),
        [
            {
                "project_id": project_id,
                "version_id": version_id,
                **_model_values(model),
                "index": index,
                "start": chunk.start,
                "end": chunk.end,
                "embedding": _vector(chunk.vector),
            }
            for index, chunk in enumerate(chunks)
        ],
    )


def nearest_matches(
    db: Session,
    project: Project,
    model: EmbeddingModel,
    vector: Sequence[float],
    limit: int,
    *,
    min_similarity: float,
) -> list[EvidenceMatch]:
    """Select the closest chunk per authorized current version, then apply a stable top K."""
    rows = db.execute(
        text(f"""
        WITH scoped AS MATERIALIZED (
            SELECT e.id AS chunk_id, d.id AS document_id, d.title AS document_title,
                   v.id AS version_id, v.version, e.chunk_index, e.excerpt_start,
                   least(e.excerpt_end, e.excerpt_start + 480) AS excerpt_end,
                   e.embedding OPERATOR(public.<=>) CAST(:query AS public.vector(384)) AS distance
            {_ACTIVE_CURRENT}
              AND e.excerpt_end <= char_length(v.content)
        ), winners AS (
            SELECT DISTINCT ON (version_id) * FROM scoped
            WHERE distance <= :max_distance
            ORDER BY version_id, distance, chunk_index
        ), shortlist AS (
            SELECT * FROM winners ORDER BY distance, version_id LIMIT :limit
        )
        SELECT shortlist.*, substring(v.content FROM shortlist.excerpt_start + 1
            FOR shortlist.excerpt_end - shortlist.excerpt_start) AS excerpt
        FROM shortlist JOIN document_versions AS v ON v.id = shortlist.version_id
        ORDER BY shortlist.distance, shortlist.version_id
        """),
        {
            "project_id": project.id,
            "workspace_id": project.workspace_id,
            **_model_values(model),
            "query": _vector(vector),
            "max_distance": 1 - min_similarity,
            "limit": limit,
        },
    ).mappings()
    return [
        EvidenceMatch(
            project_id=project.id,
            document_id=row["document_id"],
            document_title=row["document_title"],
            document_version_id=row["version_id"],
            version=row["version"],
            chunk_id=row["chunk_id"],
            excerpt_start=row["excerpt_start"],
            excerpt_end=row["excerpt_end"],
            excerpt=row["excerpt"],
        )
        for row in rows
    ]
