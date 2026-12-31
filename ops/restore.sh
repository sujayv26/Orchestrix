#!/bin/sh
# Run only inside the disposable Compose database. Never overwrite an existing target.
set -eu
test "$POSTGRES_DB" = orchestrix_demo
test "$POSTGRES_USER" = demo
export PGUSER="$POSTGRES_USER"
restore="restore_$$"
dump="$(mktemp)"
trap 'rm -f "$dump"' EXIT
pg_dump --format=custom --file="$dump" "$POSTGRES_DB"
createdb --template=template0 "$restore"
pg_restore --exit-on-error --single-transaction --no-owner --dbname="$restore" "$dump"
fingerprint() {
  psql -XAt -v ON_ERROR_STOP=1 -d "$1" <<'SQL'
SELECT version_num FROM alembic_version;
SELECT count(*),sum(version) FROM projects;
SELECT count(*),count(*) FILTER (WHERE status='blocked') FROM tasks;
SELECT count(*) FROM task_dependencies;
SELECT count(*) FROM github_issues;
SELECT count(*),sum(length(content)) FROM document_versions;
SELECT count(*),count(*) FILTER (WHERE state='in_review') FROM proposals;
SELECT count(*) FROM approval_decisions;
SELECT count(*) FROM workspace_audit_events;
SELECT count(*) FROM proposal_sources;
SQL
}
source_rows="$(fingerprint "$POSTGRES_DB")"
restored_rows="$(fingerprint "$restore")"
test "$source_rows" = "$restored_rows"
test "$(psql -XAt -d "$restore" -c "SELECT count(*) FROM workspace_audit_events WHERE action='proposal.applied'")" = 1
printf 'Restored %s with matching revision, project, graph, evidence, review and audit aggregates\n%s\n' "$restore" "$restored_rows"
