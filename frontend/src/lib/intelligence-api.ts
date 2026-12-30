import {
  apiRead,
  apiWrite,
  enumValue,
  id,
  invalid,
  list,
  name,
  object,
  planVersion,
  timestamp,
} from "./api";
import { decodeEvidenceReference } from "./evidence-api";
import { count, projectEndpoint, taskStatuses } from "./project-api";
import { execution, type Execution } from "./workflow";

function label(value: unknown) {
  const row = object(value);
  return { id: id(row.id), title: name(row.title) };
}
function task(value: unknown) {
  return { ...label(value), status: enumValue(object(value).status, taskStatuses) };
}
function common(value: unknown, project: string) {
  const row = object(value);
  const version = planVersion(row.project_version);
  if (row.project_id !== project || !version || row.schedule !== "not_assessed") return invalid();
  const impacts = list(row.impacts, (raw) => {
    const item = object(raw),
      path = list(item.path, label),
      target = task(item.task);
    if (path.length < 2 || path.at(-1)?.id !== target.id) return invalid();
    return {
      task: target,
      path,
      risk: enumValue(item.risk, ["potential", "structural_only"] as const),
    };
  });
  const evidence = list(row.evidence, (raw) => {
    const item = object(raw),
      ref = decodeEvidenceReference(raw, project);
    const excerpt = name(item.excerpt);
    if (
      ref.start === null ||
      ref.end === null ||
      ref.end - ref.start !== Array.from(excerpt).length ||
      (item.source_type !== "manual_note" && item.source_type !== "github_issue")
    )
      return invalid();
    return { ...ref, excerpt };
  });
  const activity =
    row.activity === null
      ? null
      : list(row.activity, (raw) => {
          const item = object(raw);
          return {
            action: name(item.action),
            count: count(item.count),
            latest: timestamp(item.latest),
          };
        });
  return { version, asOf: timestamp(row.as_of), impacts, evidence, activity };
}
export function decodeReport(value: unknown, project: string) {
  const row = object(object(value).data),
    info = common(row, project);
  const statuses = object(row.statuses);
  const distribution = taskStatuses.map((status) => ({ status, total: count(statuses[status]) }));
  const issues = row.issues === null ? null : object(row.issues);
  if (issues && typeof issues.has_more !== "boolean") return invalid();
  const downstream = count(row.downstream_count),
    potential = count(row.potential_count);
  if (potential > downstream || downstream < info.impacts.length) return invalid();
  return {
    ...info,
    distribution,
    downstream,
    potential,
    weekStart: timestamp(row.week_start),
    blockers: list(row.blockers, task),
    reviews: row.in_review === null ? null : count(row.in_review),
    notes: count(row.notes),
    issues: issues
      ? {
          open: count(issues.open),
          closed: count(issues.closed),
          more: issues.has_more === true,
          sync: issues.synced_at === null ? null : timestamp(issues.synced_at),
        }
      : null,
  };
}
export function decodeAnswer(value: unknown, project: string, question: string) {
  const row = object(object(value).data);
  if (row.question !== question || row.interpretation !== "offline_mock") return invalid();
  return {
    ...common(row, project),
    question,
    explanation: name(row.explanation),
    kind: enumValue(row.kind, [
      "blocked",
      "impact",
      "why",
      "github",
      "evidence",
      "reviews",
      "changes",
      "unclear",
    ] as const),
    outcome: enumValue(row.outcome, ["answered", "clarify", "insufficient", "restricted"] as const),
    tasks: list(row.tasks, task),
    downstream: row.downstream_count === null ? null : count(row.downstream_count),
  };
}

export type Summary = ReturnType<typeof decodeReport> & { workflow?: Execution };
export type Answer = ReturnType<typeof decodeAnswer> & { workflow?: Execution };

export function getReport(project: string, signal: AbortSignal) {
  return apiRead(
    projectEndpoint(project, "reports"),
    (raw, headers) => ({
      ...decodeReport(raw, project),
      workflow: execution(headers, "report"),
    }),
    signal,
  );
}
export function askProject(project: string, question: string) {
  return apiWrite(
    projectEndpoint(project, "questions"),
    "POST",
    (raw, headers) => ({
      ...decodeAnswer(raw, project, question),
      workflow: execution(headers, "question"),
    }),
    { question },
  );
}
