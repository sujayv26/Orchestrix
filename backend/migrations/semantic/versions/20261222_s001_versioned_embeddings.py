"""Create derived evidence vectors after provisioning pgvector."""

import sqlalchemy as sa
from alembic import op

revision = "20261222_s001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        sa.text("""
        CREATE TABLE orchestrix_vectors.embeddings (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            project_id uuid NOT NULL,
            document_version_id uuid NOT NULL,
            model_name varchar(120) NOT NULL,
            model_revision varchar(80) NOT NULL,
            preprocessing varchar(80) NOT NULL,
            chunk_index integer NOT NULL,
            excerpt_start integer NOT NULL,
            excerpt_end integer NOT NULL,
            embedding public.vector(384) NOT NULL,
            CONSTRAINT fk_embeddings_version FOREIGN KEY (project_id, document_version_id)
                REFERENCES public.document_versions (project_id, id) ON DELETE RESTRICT,
            CONSTRAINT uq_embeddings_version_model_chunk UNIQUE (
                document_version_id, model_name, model_revision, preprocessing, chunk_index
            ),
            CONSTRAINT ck_embeddings_range
                CHECK (chunk_index >= 0 AND excerpt_start >= 0 AND excerpt_end > excerpt_start)
        )
        """)
    )
    op.create_index(
        "ix_embeddings_project_model",
        "embeddings",
        ["project_id", "model_name", "model_revision", "preprocessing"],
        schema="orchestrix_vectors",
    )


def downgrade() -> None:
    op.drop_table("embeddings", schema="orchestrix_vectors")
