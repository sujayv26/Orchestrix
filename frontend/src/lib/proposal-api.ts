import {
  apiRead,
  apiWrite,
  enumValue,
  id,
  invalid,
  isResourceId,
  list,
  name,
  object,
  planVersion,
  timestamp,
} from "./api";
import { decodeTaskImpact } from "./dependency-api";
import { decodeEvidenceReference } from "./evidence-api";
import { count, decodePage, projectEndpoint, type TaskFields } from "./project-api";

export function humanLabel(value: string) {
  const words = value.replaceAll("_", " ").replaceAll(".", " ");
  return words.charAt(0).toUpperCase() + words.slice(1).toLowerCase();
}

export const proposalStates = [
  "draft",
  "validated",
  "in_review",
  "applied",
  "invalid",
  "rejected",
  "stale",
  "changes_requested",
] as const;
export type ProposalState = (typeof proposalStates)[number];
export const proposalTypes = [
  "initial_project_plan",
  "task_update",
  "blocker_impact",
  "dependency_change",
] as const;
export const operationKinds = [
  "create_task",
  "update_task",
  "archive_task",
  "add_dependency",
  "remove_dependency",
] as const;
export type OperationKind = (typeof operationKinds)[number];

export const stateLabels: Record<ProposalState, string> = {
  draft: "Draft",
  validated: "Validated",
  in_review: "In review",
  applied: "Applied",
  invalid: "Invalid",
  rejected: "Rejected",
  stale: "Stale",
  changes_requested: "Changes requested",
};
export const operationLabels: Record<OperationKind, string> = {
  create_task: "Create task",
  update_task: "Update task",
  archive_task: "Archive task",
  add_dependency: "Add dependency",
  remove_dependency: "Remove dependency",
};
export const proposalTypeLabels = {
  initial_project_plan: "Project plan",
  task_update: "Task update",
  blocker_impact: "Blocker impact",
  dependency_change: "Dependency change",
  schedule_adjustment: "Schedule adjustment",
};

export type ProposalOperation =
  | {
      operation: "create_task";
      temporary_id: string;
      task: Partial<TaskFields> & { title: string };
    }
  | { operation: "update_task"; task_id: string; changes: Partial<TaskFields> }
  | { operation: "archive_task"; task_id: string }
  | { operation: "add_dependency"; prerequisite_task_id: string; dependent_task_id: string }
  | { operation: "remove_dependency"; dependency_id: string };

export interface SourcePin {
  document_version_id: string;
  is_required: boolean;
  excerpt_start?: number;
  excerpt_end?: number;
}

export interface ProposalContent {
  title: string;
  summary: string;
  proposal_type: keyof typeof proposalTypeLabels;
  schema_version: 1;
  operations: ProposalOperation[];
  sources: SourcePin[];
}

export function nullableId(value: unknown) {
  return value == null ? null : id(value);
}

export function numberVersion(value: unknown) {
  return planVersion(value) ?? invalid();
}

export function taskReference(value: unknown) {
  if (isResourceId(value)) return id(value);
  return typeof value === "string" && /^temp:[a-z][a-z0-9_-]{0,31}$/.test(value)
    ? value
    : invalid();
}

function decodeOperation(raw: unknown): ProposalOperation {
  const row = object(raw);
  const operation = enumValue(row.operation, operationKinds);
  switch (operation) {
    case "create_task":
      return {
        operation,
        temporary_id: taskReference(row.temporary_id),
        task: { ...object(row.task), title: name(object(row.task).title) },
      };
    case "update_task":
      return { operation, task_id: id(row.task_id), changes: object(row.changes) };
    case "archive_task":
      return { operation, task_id: id(row.task_id) };
    case "add_dependency":
      return {
        operation,
        prerequisite_task_id: taskReference(row.prerequisite_task_id),
        dependent_task_id: taskReference(row.dependent_task_id),
      };
    case "remove_dependency":
      return { operation, dependency_id: id(row.dependency_id) };
  }
}

function decodeSummary(raw: unknown, projectId: string) {
  const row = object(raw);
  if (row.project_id !== projectId) return invalid();
  return {
    id: id(row.id),
    title: name(row.title),
    summary: name(row.summary),
    type: enumValue(row.proposal_type, [...proposalTypes, "schedule_adjustment"]),
    state: enumValue(row.state, proposalStates),
    authorId: id(row.created_by),
    author: row.author_name == null ? null : name(row.author_name),
    predecessor: nullableId(row.predecessor_proposal_id),
    baseVersion: numberVersion(row.base_version),
    appliedVersion: row.applied_version == null ? null : planVersion(row.applied_version),
    submittedAt: row.entered_review_at == null ? null : timestamp(row.entered_review_at),
    updatedAt: timestamp(row.updated_at),
  };
}
export type ProposalSummary = ReturnType<typeof decodeSummary>;

function decodeSource(raw: unknown, projectId: string) {
  const row = object(raw);
  if (typeof row.is_required !== "boolean" || typeof row.is_synthetic !== "boolean")
    return invalid();
  if (row.excerpt !== null && typeof row.excerpt !== "string") return invalid();
  return {
    ...decodeEvidenceReference({ ...row, project_id: projectId }, projectId),
    required: row.is_required,
    type: name(row.source_type),
    synthetic: row.is_synthetic,
    excerpt: row.excerpt,
  };
}
export type ProposalSource = ReturnType<typeof decodeSource>;

function decodeIssue(raw: unknown) {
  const row = object(raw);
  return {
    code: name(row.code),
    operation: row.operation_index == null ? null : count(row.operation_index),
  };
}

function decodeProposal(raw: unknown, projectId: string, proposalId?: string) {
  const row = object(raw);
  const summary = decodeSummary(row, projectId);
  if (proposalId && summary.id !== proposalId) return invalid();
  return {
    ...summary,
    operations: list(row.operations, decodeOperation),
    sources: list(row.sources, (source) => decodeSource(source, projectId)),
    issues: list(row.validation_issues, decodeIssue),
    unavailable: count(row.unavailable_required_sources),
  };
}
export type Proposal = ReturnType<typeof decodeProposal>;

export function decodeDecision(raw: unknown, proposalId: string) {
  const row = object(raw);
  if (row.proposal_id !== proposalId) return invalid();
  return {
    id: id(row.id),
    actorId: id(row.decided_by),
    kind: enumValue(row.decision, ["approved", "rejected", "changes_requested"] as const),
    reason: row.reason == null ? null : name(row.reason),
    version: numberVersion(row.reviewed_project_version),
    createdAt: timestamp(row.created_at),
  };
}

export function decodeReview(raw: unknown, projectId: string, proposalId: string) {
  const row = object(object(raw).data);
  const proposal = decodeProposal(row.proposal, projectId, proposalId);
  const diff = object(row.diff);
  if (
    diff.proposal_id !== proposalId ||
    diff.base_version !== proposal.baseVersion ||
    diff.state !== proposal.state ||
    typeof diff.historical !== "boolean"
  )
    return invalid();
  const comparison = diff.comparison == null ? null : object(diff.comparison);
  return {
    proposal,
    projectVersion: numberVersion(diff.project_version),
    historical: diff.historical,
    decision: row.review_decision == null ? null : decodeDecision(row.review_decision, proposalId),
    issues: list(diff.validation_issues, decodeIssue),
    comparison: comparison && {
      differences: list(comparison.differences, (entry) => {
        const fields = object(entry);
        return {
          operation: enumValue(fields.operation, operationKinds),
          before: fields.before == null ? null : object(fields.before),
          after: fields.after == null ? null : object(fields.after),
        };
      }),
      impact: comparison.impact == null ? null : decodeTaskImpact(comparison.impact, projectId),
      assumptions: list(comparison.assumptions, name),
    },
  };
}
export type ProposalReview = ReturnType<typeof decodeReview>;

function planEndpoint(proposalId: string) {
  return "/plans/" + id(proposalId);
}

export function approveProposal(proposalId: string, reviewedVersion: number) {
  return apiWrite(
    planEndpoint(proposalId) + "/approve",
    "POST",
    (raw, headers) => {
      const data = object(object(raw).data);
      const previous = numberVersion(data.previous_version);
      const applied = numberVersion(data.project_version);
      const decision = decodeDecision(data.review_decision, proposalId);
      if (
        data.proposal_id !== proposalId ||
        data.state !== "applied" ||
        decision.kind !== "approved" ||
        previous !== reviewedVersion ||
        decision.version !== previous ||
        applied !== previous + 1 ||
        headers.get("X-Project-Version") !== String(applied)
      )
        return invalid();
      return { previous, applied, auditId: id(data.audit_event_id), decision };
    },
    {},
    { "X-Expected-Project-Version": String(reviewedVersion) },
  );
}

export function closeProposalReview(
  projectId: string,
  proposalId: string,
  action: "reject" | "request-changes",
  reason: string,
) {
  return apiWrite(
    planEndpoint(proposalId) + "/" + action,
    "POST",
    (raw) => {
      const data = object(object(raw).data);
      const proposal = decodeProposal(data, projectId, proposalId);
      const decision = decodeDecision(data.review_decision, proposalId);
      const expected = action === "reject" ? "rejected" : "changes_requested";
      if (proposal.state !== expected || decision.kind !== expected) return invalid();
      return { decision, auditId: id(data.audit_event_id) };
    },
    { reason: reason.trim() },
  );
}

export function readProposals(
  projectId: string,
  state: ProposalState | "",
  cursor: string | null,
  signal: AbortSignal,
) {
  const params = new URLSearchParams({ limit: "12" });
  if (state) params.set("state", state);
  if (cursor) params.set("cursor", cursor);
  return apiRead(
    projectEndpoint(projectId, "proposals?") + params,
    (raw) => decodePage(raw, (row) => decodeSummary(row, projectId)),
    signal,
  );
}

export function readProposalReview(projectId: string, proposalId: string, signal: AbortSignal) {
  return apiRead(
    projectEndpoint(projectId, "proposals/" + id(proposalId) + "/review"),
    (raw) => decodeReview(raw, projectId, proposalId),
    signal,
  );
}

export function saveProposal(
  projectId: string,
  data: ProposalContent,
  key: string,
  mode: "create" | "edit" | "revision" | "fork",
  proposalId?: string,
  replaceSources = true,
) {
  const path =
    (mode === "edit" || mode === "revision") && proposalId
      ? planEndpoint(proposalId) + (mode === "revision" ? "/revisions" : "")
      : projectEndpoint(projectId, "proposals");
  const body =
    mode === "edit"
      ? {
          title: data.title,
          summary: data.summary,
          operations: data.operations,
          ...(replaceSources ? { sources: data.sources } : {}),
        }
      : { ...data, ...(mode === "fork" ? { predecessor_proposal_id: proposalId } : {}) };
  return apiWrite(
    path,
    mode === "edit" ? "PATCH" : "POST",
    (raw) => decodeProposal(object(raw).data, projectId, mode === "edit" ? proposalId : undefined),
    body,
    mode === "edit" ? undefined : { "Idempotency-Key": key },
  );
}

export function transitionProposal(
  projectId: string,
  proposalId: string,
  action: "validate" | "submit" | "refresh",
  key?: string,
) {
  return apiWrite(
    planEndpoint(proposalId) + "/" + action,
    "POST",
    (raw) =>
      decodeProposal(object(raw).data, projectId, action === "refresh" ? undefined : proposalId),
    undefined,
    key ? { "Idempotency-Key": key } : undefined,
  );
}

export function canEditProposal(
  proposal: Proposal,
  actorId: string,
  isManager: boolean,
  archived: boolean,
) {
  return (
    !archived &&
    (isManager || proposal.authorId === actorId) &&
    !proposal.submittedAt &&
    (proposal.state === "draft" || proposal.state === "invalid" || proposal.state === "validated")
  );
}
