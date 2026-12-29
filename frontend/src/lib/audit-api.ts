import { apiRead, enumValue, id, invalid, list, name, object, timestamp } from "./api";
import { count, decodePage, projectEndpoint } from "./project-api";
import { nullableId, numberVersion, operationKinds } from "./proposal-api";

export const auditActions = [
  "project.created",
  "project.updated",
  "project.archived",
  "task.created",
  "task.updated",
  "task.archived",
  "task.assignment_cleared",
  "dependency.created",
  "dependency.removed",
  "document.created",
  "document.version_created",
  "document.archived",
  "github.connected",
  "github.disconnected",
  "github.imported",
  "github.synchronized",
  "proposal.created",
  "proposal.edited",
  "proposal.validated",
  "proposal.invalid",
  "proposal.submitted",
  "proposal.stale",
  "proposal.refreshed",
  "proposal.revised",
  "proposal.applied",
  "proposal.rejected",
  "proposal.changes_requested",
] as const;

export type AuditAction = (typeof auditActions)[number];

export interface AuditFilters {
  action: AuditAction | "";
  actor_id: string;
  proposal_id: string;
  from: string;
  to: string;
}

function version(value: unknown) {
  return value === null ? null : numberVersion(value);
}

function values(value: unknown) {
  return value === null ? null : object(value);
}

function auditEvent(raw: unknown, workspaceId: string, projectId: string) {
  const data = object(raw);
  if (data.project_id !== projectId || data.workspace_id !== workspaceId) return invalid();
  return {
    id: id(data.id),
    actorId: id(data.actor_id),
    action: enumValue(data.action, auditActions),
    entityId: id(data.entity_id),
    createdAt: timestamp(data.created_at),
    beforeVersion: version(data.project_version_before),
    afterVersion: version(data.project_version_after),
    proposalId: nullableId(data.proposal_id),
    decisionId: nullableId(data.decision_id),
    reason: data.review_reason == null ? null : name(data.review_reason),
    before: values(data.before),
    after: values(data.after),
    operations:
      data.operations == null
        ? []
        : list(data.operations, (raw) => {
            const row = object(raw);
            return {
              index: count(row.operation_index),
              kind: enumValue(row.operation, operationKinds),
              entityId: id(row.entity_id),
              before: values(row.before),
              after: values(row.after),
            };
          }),
  };
}

export type AuditEvent = ReturnType<typeof auditEvent>;

export function auditDate(value: string, end = false) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return "";
  const date = new Date(value + (end ? "T23:59:59.999Z" : "T00:00:00.000Z"));
  if (!Number.isFinite(date.valueOf()) || date.toISOString().slice(0, 10) !== value) return "";
  // Match PostgreSQL's timestamp precision at the inclusive upper bound.
  return end ? date.toISOString().replace(".999Z", ".999999Z") : date.toISOString();
}

export function readAudit(
  workspaceId: string,
  projectId: string,
  filters: AuditFilters,
  cursor: string | null,
  signal: AbortSignal,
) {
  const params = new URLSearchParams({ limit: "20" });
  if (cursor) params.set("cursor", cursor);
  for (const [key, value] of Object.entries(filters)) if (value) params.set(key, value);
  return apiRead(
    projectEndpoint(projectId, "audit?") + params,
    (raw) => decodePage(raw, (row) => auditEvent(row, workspaceId, projectId)),
    signal,
  );
}
