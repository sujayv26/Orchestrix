"""Keep a versioned source per GitHub issue and atomic synchronization receipts."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "20261229_0010"
down_revision = "20261229_0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "github_revisions",
        sa.Column("version_id", sa.Uuid(), primary_key=True),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("payload", JSONB(), nullable=False),
        sa.ForeignKeyConstraint(
            ["project_id", "version_id"],
            ["document_versions.project_id", "document_versions.id"],
            name="fk_github_version",
        ),
    )
    op.create_table(
        "github_sync_runs",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column(
            "project_id", sa.Uuid(), sa.ForeignKey("github_connections.project_id"), nullable=False
        ),
        sa.Column("actor_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("connection_id", sa.Uuid(), nullable=False),
        sa.Column("request_id", sa.Uuid(), nullable=False),
        sa.Column(
            "synced_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.clock_timestamp(),
            nullable=False,
        ),
        *(
            sa.Column(key, sa.Integer(), nullable=False)
            for key in ("scanned", "imported", "updated", "unchanged", "next_page")
        ),
        sa.Column("since", sa.DateTime(timezone=True)),
        sa.Column("has_more", sa.Boolean(), nullable=False),
        sa.UniqueConstraint("project_id", "actor_id", "request_id", name="uq_sync_request"),
        sa.CheckConstraint(
            "scanned BETWEEN 0 AND 50 AND imported >= 0 AND updated >= 0 "
            "AND unchanged >= 0 AND imported + updated + unchanged <= scanned "
            "AND next_page BETWEEN 1 AND 1000",
            name="ck_sync_counts",
        ),
    )
    op.create_index("ix_sync_history", "github_sync_runs", ["project_id", "id"])
    # 4.1 writes issues and receipts with the same transaction timestamp.
    op.execute("""
        INSERT INTO documents(id,workspace_id,project_id,title,source_type,
            external_source_id,source_url,created_by,created_at)
        SELECT i.id,c.workspace_id,i.project_id,'GitHub #' || i.number,'github_issue',
        i.external_id::text,
        'https://github.com/' || c.repository || '/issues/' || i.number,
        (SELECT r.actor_id FROM github_imports r WHERE r.project_id=i.project_id
            AND r.imported_at=i.imported_at AND r.imported>0 LIMIT 1),i.imported_at
        FROM github_issues i JOIN github_connections c ON c.project_id=i.project_id
    """)
    op.execute("""
        INSERT INTO document_versions(document_id,project_id,version,content,
            content_hash,created_by,created_at)
        SELECT d.id,d.project_id,1,src.content,
            encode(sha256(convert_to(src.content,'UTF8')),'hex'),d.created_by,i.imported_at
        FROM documents d JOIN github_issues i ON d.id=i.id
        CROSS JOIN LATERAL (SELECT i.title || chr(10) || chr(10) || coalesce(i.body,'')
            || chr(10) || chr(10) || 'State: ' || i.state AS content) src
    """)

    op.execute("""
        INSERT INTO github_revisions(version_id,project_id,payload)
        SELECT v.id,v.project_id,
        jsonb_build_object('title',i.title,'state',i.state,'body',i.body,'updated_at',i.updated_at,
            'labels',i.labels,'assignees',i.assignees)
        FROM document_versions v JOIN github_issues i ON i.id=v.document_id
    """)


def downgrade() -> None:
    # Never leave restricted sources visible to a pre-4.2 reader or discard history.
    if op.get_bind().scalar(
        sa.text(
            "SELECT EXISTS(SELECT FROM documents WHERE source_type='github_issue') "
            "OR EXISTS(SELECT FROM github_sync_runs)"
        )
    ):
        raise RuntimeError("Restore a pre-sync backup to downgrade a populated GitHub integration")
    op.drop_table("github_sync_runs")
    op.drop_table("github_revisions")
