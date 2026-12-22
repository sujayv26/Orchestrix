"""Index keyword evidence without changing preserved source rows.

Revision ID: 20261222_0008
Revises: 20261221_0007
"""

import sqlalchemy as sa
from alembic import op

revision = "20261222_0008"
down_revision = "20261221_0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index(
        "ix_document_versions_keywords",
        "document_versions",
        [
            sa.text(
                "to_tsvector('simple'::regconfig, regexp_replace("
                '"left"(content, 16000), '
                "'[^[:alnum:]]+', ' ', 'g'))"
            )
        ],
        postgresql_using="gin",
    )
    op.create_index(
        "ix_documents_active_project_notes",
        "documents",
        ["project_id", "created_at", "id"],
        postgresql_where=sa.text("archived_at IS NULL AND source_type = 'manual_note'"),
    )


def downgrade() -> None:
    op.drop_index("ix_documents_active_project_notes", table_name="documents")
    op.drop_index("ix_document_versions_keywords", table_name="document_versions")
