import { useQuery } from "@tanstack/react-query";
import { ArrowRight, FileText } from "lucide-react";
import { useRef, useState } from "react";
import { ApiError } from "@/lib/api";
import { originalOptions } from "@/lib/evidence-queries";
import { readPlanningSource } from "@/lib/planning-api";
import { projectKey, type ProjectScope } from "@/lib/project-queries";
import {
  priorityLabels,
  statusLabels,
  type TaskPriority,
  type TaskStatus,
} from "@/lib/project-api";
import {
  humanLabel,
  operationLabels,
  type ProposalReview,
  type ProposalSource,
} from "@/lib/proposal-api";
import { OriginalEvidenceText, GitHubProvenance } from "./evidence-original";
import { Button } from "./ui/controls";
import { Dialog } from "./ui/dialog";
import { ActionFeedback, LoadingState, Status } from "./ui/state";

const fieldLabels: Record<string, string> = {
  title: "Title",
  name: "Name",
  description: "Description",
  status: "Status",
  priority: "Priority",
  assigned_to: "Assignee",
  start_at: "Start time",
  due_at: "Due time",
  duration_minutes: "Duration (minutes)",
  completed_at: "Completed at",
  archived_at: "Archived at",
  archived: "Archived",
  prerequisite_task_id: "Prerequisite",
  dependent_task_id: "Dependent task",
  state: "State",
  base_version: "Base version",
  predecessor_proposal_id: "Predecessor",
  validation_issue_count: "Validation issues",
  version: "Version",
  version_id: "Version ID",
  created_at: "Created at",
};

export function ValueComparison({
  before,
  after,
  beforeLabel = "Before",
  afterLabel = "Proposed",
  labels,
}: {
  before: Record<string, unknown> | null;
  after: Record<string, unknown> | null;
  beforeLabel?: string;
  afterLabel?: string;
  labels?: Map<string, string>;
}) {
  const keys = [...new Set([...Object.keys(before ?? {}), ...Object.keys(after ?? {})])];
  const visible = keys.filter(
    (key) =>
      !["id", "temporary_id"].includes(key) &&
      (before && after ? before[key] !== after[key] : (before ?? after)?.[key] != null),
  );
  return (
    <div className="review-values">
      {[
        [before, beforeLabel],
        [after, afterLabel],
      ].map(([values, label], index) => {
        const fields = values as Record<string, unknown> | null;
        return (
          <div key={index} className={index ? "review-after" : "review-before"}>
            <h4>{String(label)}</h4>
            {!fields ? (
              <p>None</p>
            ) : !visible.length ? (
              <p>No field changes</p>
            ) : (
              <dl>
                {visible.map((key) => (
                  <div key={key}>
                    <dt>{fieldLabels[key] ?? humanLabel(key)}</dt>
                    <dd>
                      <ChangedValue
                        value={formatValue(fields[key], labels)}
                        other={formatValue((index ? before : after)?.[key], labels)}
                        added={index === 1}
                        empty={fields[key] == null || fields[key] === ""}
                      />
                    </dd>
                  </div>
                ))}
              </dl>
            )}
          </div>
        );
      })}
    </div>
  );
}

// Preserve the shared words at each end. Linear memory even for long descriptions.
function ChangedValue({
  value,
  other,
  added,
  empty,
}: {
  value: string;
  other: string;
  added: boolean;
  empty: boolean;
}) {
  if (empty) return <>{value}</>;
  const words = value.split(/(\s+)/);
  const previous = other.split(/(\s+)/);
  let start = 0,
    end = 0;
  const limit = Math.min(words.length, previous.length);
  while (start < limit && words[start] === previous[start]) start++;
  while (end < limit - start && words.at(-end - 1) === previous.at(-end - 1)) end++;
  const Mark = added ? "ins" : "del";
  return (
    <>
      {words.slice(0, start).join("")}
      <Mark>{words.slice(start, words.length - end).join("")}</Mark>
      {words.slice(words.length - end).join("")}
    </>
  );
}
function formatValue(value: unknown, labels?: Map<string, string>) {
  if (value == null || value === "") return "—";
  if (typeof value === "boolean") return value ? "Yes" : "No";
  if (typeof value === "number") return String(value);
  if (typeof value === "string" && Object.hasOwn(statusLabels, value))
    return statusLabels[value as TaskStatus];
  if (typeof value === "string" && Object.hasOwn(priorityLabels, value))
    return priorityLabels[value as TaskPriority];
  if (typeof value === "string")
    return (
      labels?.get(value) ??
      ([
        "todo",
        "in_progress",
        "blocked",
        "completed",
        "cancelled",
        "low",
        "medium",
        "high",
        "critical",
        "in_review",
        "changes_requested",
      ].includes(value)
        ? humanLabel(value)
        : value)
    );
  return "—";
}

export function ProposalComparison({
  review,
  taskNames,
}: {
  review: ProposalReview;
  taskNames: Map<string, string>;
}) {
  const [selection, setSelection] = useState(0);
  const { comparison, historical, proposal } = review;
  const differences = comparison?.differences ?? [];
  const index = Math.min(selection, Math.max(0, differences.length - 1));
  const selected = differences[index];
  const impact = comparison?.impact;
  const displayNames = new Map(taskNames);
  for (const operation of proposal.operations)
    if (operation.operation === "create_task")
      displayNames.set(operation.temporary_id, operation.task.title);
  return (
    <section
      className="surface workflow-panel review-comparison"
      aria-labelledby="comparison-title"
    >
      <div className="workflow-heading">
        <div>
          <p className="section-label">
            {historical ? "Saved comparison" : "Current draft comparison"}
          </p>
          <h3 id="comparison-title">Proposed changes</h3>
        </div>
        <span className="review-version">Base v{proposal.baseVersion}</span>
      </div>
      {!selected ? (
        <p className="workflow-muted">
          A comparison is unavailable for this revision. Check the validation results.
        </p>
      ) : (
        <>
          {differences.length > 1 && (
            <label className="review-select">
              Inspect operation
              <select
                className="input"
                value={index}
                onChange={(event) => setSelection(Number(event.target.value))}
              >
                {differences.map(({ operation, before, after }, position) => (
                  <option key={position} value={position}>
                    {position + 1}. {operationLabels[operation]}
                    {typeof (after ?? before)?.title === "string"
                      ? " · " + (after ?? before)?.title
                      : ""}
                  </option>
                ))}
              </select>
            </label>
          )}
          <div className="review-operation" key={index}>
            <div className="workflow-heading">
              <h4>
                {typeof (selected.after ?? selected.before)?.title === "string"
                  ? String((selected.after ?? selected.before)?.title)
                  : operationLabels[selected.operation]}
              </h4>
              <Status
                tone={
                  !selected.before
                    ? "active"
                    : !selected.after || selected.operation === "archive_task"
                      ? "attention"
                      : "neutral"
                }
              >
                {!selected.before
                  ? "Addition"
                  : !selected.after || selected.operation === "archive_task"
                    ? "Removal"
                    : "Modification"}
              </Status>
            </div>
            <ValueComparison
              before={selected.before}
              after={selected.after}
              beforeLabel={
                historical
                  ? "Before · v" + proposal.baseVersion
                  : "Current · v" + proposal.baseVersion
              }
              labels={displayNames}
            />
          </div>
        </>
      )}
      {impact && (
        <details className="planning-details" open>
          <summary>
            Downstream impact · {impact.downstream} {impact.downstream === 1 ? "task" : "tasks"}
          </summary>
          <ul className="review-paths">
            {impact.affected.map((task) => (
              <li key={task.id}>
                <div className="workflow-heading">
                  <strong>{task.title}</strong>
                  <Status tone={task.risk === "potential" ? "attention" : "neutral"}>
                    {humanLabel(task.risk === "potential" ? "Potential impact" : "Structural only")}
                  </Status>
                </div>
                <p>{task.path.map((step) => step.title).join(" → ")}</p>
                <small>
                  {task.distance} {task.distance === 1 ? "hop" : "hops"}
                </small>
              </li>
            ))}
          </ul>
          <p className="workflow-muted">Schedule impact has not been assessed.</p>
        </details>
      )}
      {comparison?.assumptions.map((item) => (
        <p className="workflow-muted" key={item}>
          {item}
        </p>
      ))}
    </section>
  );
}

export function OriginalProposalInput({
  scope,
  source,
}: {
  scope: ProjectScope;
  source?: ProposalSource;
}) {
  const id = source?.versionId;
  const query = useQuery({
    queryKey: [...projectKey(scope), "review-original", id],
    queryFn: ({ signal }) => readPlanningSource(scope.project.id, id!, signal),
    enabled: Boolean(id),
    refetchOnMount: "always",
  });
  if (!source) return null;
  return (
    <section className="surface workflow-panel review-original-input">
      <p className="section-label">Saved input</p>
      <h3>
        {source.type === "blocker_report" ? "Original blocker report" : "Original project brief"}
      </h3>
      {source.synthetic ? <p className="workflow-muted">Synthetic demonstration input</p> : null}
      {query.isFetching ? (
        <LoadingState label="Reading saved input…" />
      ) : query.isError || !query.data ? (
        <ActionFeedback error="The saved original input is unavailable." />
      ) : (
        <p className="review-verbatim">{query.data.content}</p>
      )}
    </section>
  );
}

export function PinnedEvidence({
  scope,
  sources,
  unavailable,
}: {
  scope: ProjectScope;
  sources: ProposalSource[];
  unavailable: number;
}) {
  const [selected, setSelected] = useState<ProposalSource | null>(null);
  const opener = useRef<HTMLButtonElement>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  return (
    <section
      className="surface workflow-panel review-sources"
      aria-labelledby="pinned-evidence-title"
    >
      <div className="workflow-heading">
        <h3 id="pinned-evidence-title" tabIndex={-1} ref={heading}>
          Pinned evidence
        </h3>
        <FileText size={17} aria-hidden="true" />
      </div>
      {!sources.length && (
        <p className="workflow-muted">No available sources are pinned to this revision.</p>
      )}
      {unavailable > 0 && (
        <ActionFeedback
          error={
            unavailable +
            " required " +
            (unavailable === 1 ? "source is" : "sources are") +
            " unavailable."
          }
        />
      )}
      {sources.map((source, index) => (
        <article className="review-source" key={source.versionId + "/" + index}>
          <h4>
            {source.github
              ? "GitHub · " +
                source.github.repository +
                " #" +
                source.github.number +
                " · " +
                source.github.title
              : source.title}
          </h4>
          <p className="review-version">
            Pinned v{source.version} · {source.required ? "Required" : "Optional"}
          </p>
          {source.excerpt && <blockquote className="evidence-excerpt">{source.excerpt}</blockquote>}
          <Button
            variant="secondary"
            onClick={(event) => {
              opener.current = event.currentTarget;
              setSelected(source);
            }}
          >
            Inspect source <ArrowRight size={15} aria-hidden="true" />
          </Button>
        </article>
      ))}
      <Dialog
        open={!!selected}
        onOpenChange={(open) => {
          if (!open) setSelected(null);
        }}
        onCloseAutoFocus={(event) => {
          event.preventDefault();
          (opener.current?.isConnected ? opener.current : heading.current)?.focus();
        }}
        placement="right"
        className="evidence-drawer"
        title="Pinned evidence inspection"
        description={selected?.title ?? scope.project.name}
      >
        {selected && <PinnedOriginal key={selected.versionId} scope={scope} source={selected} />}
      </Dialog>
    </section>
  );
}

function PinnedOriginal({ scope, source }: { scope: ProjectScope; source: ProposalSource }) {
  const note = source.type === "manual_note" || source.type === "github_issue";
  const versionQuery = useQuery({
    ...originalOptions(scope, source.documentId, source.versionId),
    enabled: note,
    refetchOnMount: "always",
  });
  const originalQuery = useQuery({
    queryKey: [...projectKey(scope), "review-original", source.versionId],
    queryFn: ({ signal }) => readPlanningSource(scope.project.id, source.versionId, signal),
    enabled: !note && (source.type === "project_brief" || source.type === "blocker_report"),
    refetchOnMount: "always",
  });
  const active = note ? versionQuery : originalQuery;
  const denied = active.error instanceof ApiError && [403, 404].includes(active.error.status ?? 0);
  return (
    <div className="workflow-stack evidence-inspector">
      <div className="workflow-heading">
        <h3>Original text</h3>
        <Status tone="active">Pinned v{source.version}</Status>
      </div>
      <p className="workflow-muted">
        This is the exact version saved with the proposal. Later edits are kept separately.
      </p>
      {active.isFetching ? (
        <LoadingState label="Verifying this source version…" />
      ) : active.isError || !active.data ? (
        <>
          <ActionFeedback error="This pinned source version is unavailable." />
          {active.isError && !denied && (
            <Button variant="secondary" onClick={() => void active.refetch()}>
              Retry source
            </Button>
          )}
        </>
      ) : (
        <>
          {versionQuery.data?.github && <GitHubProvenance source={versionQuery.data.github} />}
          <OriginalEvidenceText
            content={active.data.content}
            start={source.start}
            end={source.end}
          />
        </>
      )}
    </div>
  );
}
