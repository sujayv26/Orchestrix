import { apiRead, apiWrite, enumValue, id, invalid, list, name, object, planVersion } from "./api";
import {
  decodeEvidenceReference,
  retrievalModes,
  type EvidenceReference,
  type RetrievalMode,
} from "./evidence-api";
import { count, projectEndpoint, taskStatuses, type TaskStatus } from "./project-api";
import { execution } from "./workflow";

export type PlanningKind = "project_brief" | "blocker_report";
const delayUnits = ["calendar_days", "working_days", "minutes"] as const;
export type DelayUnit = (typeof delayUnits)[number];
export const delayLabels: Record<DelayUnit, string> = {
  calendar_days: "Calendar days",
  working_days: "Working days",
  minutes: "Minutes",
};

interface TaskLabel {
  id: string;
  title: string;
}

export interface PlanningResult {
  status: "draft" | "analysis" | "clarification_required";
  sourceId: string;
  version: number | null;
  proposalId: string | null;
  message: string | null;
  reason: string | null;
  candidates: TaskLabel[];
  blockedTask:
    | (TaskLabel & {
        delay: {
          value: number;
          unit: DelayUnit;
          source: "user_reported" | "extracted_from_report";
        } | null;
      })
    | null;
  affected: (TaskLabel & {
    status: TaskStatus;
    risk: "potential" | "structural_only";
    path: TaskLabel[];
    hops: number;
  })[];
  evidence: EvidenceReference[];
  evidenceMode: RetrievalMode;
  missing: string[];
  assumptions: string[];
}

const proposalStates = [
  "draft",
  "validated",
  "in_review",
  "applied",
  "invalid",
  "rejected",
  "stale",
  "changes_requested",
] as const;
const operationTypes = [
  "create_task",
  "update_task",
  "archive_task",
  "add_dependency",
  "remove_dependency",
] as const;
type OperationKind = (typeof operationTypes)[number];

export interface ProposedOperation {
  kind: OperationKind;
  target?: string;
  fields: Record<string, unknown>;
}

export interface PlanningDraft {
  id: string;
  title: string;
  summary: string;
  version: number | null;
  state: (typeof proposalStates)[number];
  operations: ProposedOperation[];
  evidence: EvidenceReference[];
  unavailable: number;
  issues: { code: string; operation: number | null }[];
}

export interface ManualChange {
  title: string;
  summary: string;
  operation:
    | { operation: "create_task"; temporary_id: string; task: { title: string } }
    | { operation: "update_task"; task_id: string; changes: { status: TaskStatus } };
  sources: string[];
}

function label(raw: unknown): TaskLabel {
  const row = object(raw);
  return { id: id(row.id), title: name(row.title) };
}

function nullableText(value: unknown) {
  return value === null ? null : name(value);
}

function decodeResult(raw: unknown, projectId: string): PlanningResult {
  const data = object(object(raw).data);
  if (data.schedule_assessment !== "not_assessed") return invalid();
  const blocked = data.blocked_task === null ? null : object(data.blocked_task);
  const delay = blocked?.reported_delay == null ? null : object(blocked.reported_delay);
  return {
    status: enumValue(data.status, ["draft", "analysis", "clarification_required"] as const),
    sourceId: id(data.source_version_id),
    version: planVersion(data.base_version),
    proposalId: data.proposal_id === null ? null : id(data.proposal_id),
    message: nullableText(data.message),
    reason: nullableText(data.reason),
    candidates: list(data.candidates, label),
    blockedTask: blocked
      ? {
          ...label(blocked),
          delay: delay
            ? {
                value: count(delay.value),
                unit: enumValue(delay.unit, delayUnits),
                source: enumValue(delay.source, [
                  "user_reported",
                  "extracted_from_report",
                ] as const),
              }
            : null,
        }
      : null,
    affected: list(data.affected_tasks, (raw) => {
      const row = object(raw);
      return {
        ...label(row),
        status: enumValue(row.status, taskStatuses),
        risk: enumValue(row.risk, ["potential", "structural_only"] as const),
        path: list(row.dependency_path, label),
        hops: count(row.dependency_distance),
      };
    }),
    evidence: list(data.evidence, (raw) => decodeEvidenceReference(raw, projectId)),
    evidenceMode: enumValue(data.evidence_mode, retrievalModes),
    missing: list(data.missing_information, name),
    assumptions: list(data.assumptions, name),
  };
}

function decodeOperation(raw: unknown): ProposedOperation {
  const operation = object(raw);
  const kind = enumValue(operation.operation, operationTypes);
  switch (kind) {
    case "create_task":
      return { kind, fields: object(operation.task) };
    case "update_task":
      return { kind, target: id(operation.task_id), fields: object(operation.changes) };
    case "archive_task":
      return { kind, target: id(operation.task_id), fields: {} };
    case "add_dependency":
      return {
        kind,
        fields: {
          prerequisite_task_id: name(operation.prerequisite_task_id),
          dependent_task_id: name(operation.dependent_task_id),
        },
      };
    case "remove_dependency":
      return { kind, fields: { dependency_id: id(operation.dependency_id) } };
  }
}

function decodeDraft(raw: unknown, projectId: string, proposalId?: string): PlanningDraft {
  const data = object(object(raw).data);
  const draftId = id(data.id);
  if (data.project_id !== projectId || (proposalId && draftId !== proposalId)) return invalid();
  const evidence = list(data.sources, object)
    .filter(
      (source) => source.source_type === "manual_note" || source.source_type === "github_issue",
    )
    .map((source) => decodeEvidenceReference({ ...source, project_id: projectId }, projectId));
  return {
    id: draftId,
    title: name(data.title),
    summary: name(data.summary),
    version: planVersion(data.base_version),
    state: enumValue(data.state, proposalStates),
    operations: list(data.operations, decodeOperation),
    evidence,
    unavailable: count(data.unavailable_required_sources),
    issues: list(data.validation_issues, (raw) => {
      const row = object(raw);
      return {
        code: name(row.code),
        operation: row.operation_index === null ? null : count(row.operation_index),
      };
    }),
  };
}

export function planInput(
  projectId: string,
  kind: PlanningKind,
  body: object,
  key: string,
  retry: boolean,
) {
  const path = (kind === "project_brief" ? "/plans" : "/updates") + (retry ? "/retry" : "");
  return apiWrite(
    path,
    "POST",
    (raw, headers) => ({
      ...decodeResult(raw, projectId),
      workflow: execution(headers, kind === "project_brief" ? "brief" : "blocker"),
    }),
    body,
    {
      "Idempotency-Key": key,
    },
  );
}

export function readPlanningSource(projectId: string, sourceId: string, signal: AbortSignal) {
  return apiRead(
    projectEndpoint(projectId, "planning-sources/" + id(sourceId)),
    (raw) => {
      const data = object(object(raw).data);
      if (
        data.project_id !== projectId ||
        data.source_version_id !== sourceId ||
        typeof data.content !== "string"
      )
        return invalid();
      return {
        content: data.content,
        kind: enumValue(data.kind, ["project_brief", "blocker_report"] as const),
      };
    },
    signal,
  );
}

export function readPlanningDraft(projectId: string, proposalId: string, signal: AbortSignal) {
  return apiRead(
    "/plans/" + id(proposalId),
    (raw) => decodeDraft(raw, projectId, proposalId),
    signal,
  );
}

export function validatePlanningDraft(projectId: string, proposalId: string) {
  return apiWrite("/plans/" + id(proposalId) + "/validate", "POST", (raw) =>
    decodeDraft(raw, projectId, proposalId),
  );
}

export function createManualDraft(projectId: string, data: ManualChange, key: string) {
  return apiWrite(
    projectEndpoint(projectId, "proposals"),
    "POST",
    (raw) => decodeDraft(raw, projectId),
    {
      title: data.title,
      summary: data.summary,
      schema_version: 1,
      proposal_type:
        data.operation.operation === "create_task" ? "initial_project_plan" : "task_update",
      operations: [data.operation],
      sources: data.sources.map((document_version_id) => ({ document_version_id })),
    },
    { "Idempotency-Key": key },
  );
}
