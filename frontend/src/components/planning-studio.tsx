import {
  useInfiniteQuery,
  useQuery,
  useQueryClient,
  type UseQueryResult,
} from "@tanstack/react-query";
import { ArrowRight, ArrowUpRight, FileText, GitMerge, Pencil } from "lucide-react";
import { lazy, Suspense, useRef, useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router";
import { ApiError, isResourceId } from "@/lib/api";
import {
  evidenceParams,
  splitExcerpt,
  type EvidenceReference,
  type RetrievalMode,
} from "@/lib/evidence-api";
import { documentsOptions, originalOptions, useEvidenceCapabilities } from "@/lib/evidence-queries";
import {
  createManualDraft,
  delayLabels,
  planInput,
  readPlanningDraft,
  readPlanningSource,
  validatePlanningDraft,
  type DelayUnit,
  type ManualChange,
  type PlanningDraft,
  type PlanningKind,
  type PlanningResult,
} from "@/lib/planning-api";
import {
  defaultTaskFilters,
  readTasks,
  statusLabels,
  taskStatuses,
  type Task,
  type TaskStatus,
} from "@/lib/project-api";
import {
  canWriteTasks,
  projectKey,
  taskOptions,
  refreshProjectData,
  type ProjectScope,
} from "@/lib/project-queries";
import { projectPath, proposalPath } from "@/lib/routes";
import { useAction } from "@/lib/use-action";
import type { Execution } from "@/lib/workflow";
import { ExecutionTimeline } from "./execution";
import { TaskStatusBadge } from "./project-status";
import { Button, Input } from "./ui/controls";
import { Dialog } from "./ui/dialog";
import { ActionFeedback, LoadingState, StateCard, Status } from "./ui/state";

const DraftEditor = lazy(() => import("./planning-draft-editor"));
const kindLabels: Record<PlanningKind, string> = {
  project_brief: "Project brief",
  blocker_report: "Blocker report",
};

export default function PlanningStudio({ scope }: { scope: ProjectScope }) {
  if (!canWriteTasks(scope.role))
    return (
      <StateCard
        icon={FileText}
        title="Planning access required"
        description="Project managers and contributors can generate and inspect planning drafts."
      />
    );
  return <Studio scope={scope} />;
}

function Studio({ scope }: { scope: ProjectScope }) {
  const { project } = scope;
  const client = useQueryClient();
  const [params, setParams] = useSearchParams();
  const source = params.get("source");
  const proposal = params.get("proposal");
  const sourceId = isResourceId(source) ? source.toLowerCase() : null;
  const proposalId = isResourceId(proposal) ? proposal.toLowerCase() : null;
  const linkedTask = params.get("task");
  const [kind, setKind] = useState<PlanningKind>(
    isResourceId(linkedTask) ? "blocker_report" : "project_brief",
  );
  const [inputs, setInputs] = useState<Record<PlanningKind, string>>({
    project_brief: "",
    blocker_report: "",
  });
  const [taskId, setTaskId] = useState(isResourceId(linkedTask) ? linkedTask.toLowerCase() : "");
  const [chosen, setChosen] = useState("");
  const [analysisOnly, setAnalysisOnly] = useState(false);
  const [delay, setDelay] = useState("");
  const [unit, setUnit] = useState<DelayUnit>("calendar_days");
  const [mode, setMode] = useState<RetrievalMode>("keyword");
  const [sources, setSources] = useState<string[]>([]);
  const [selectionTouched, setSelectionTouched] = useState(false);
  const [result, setResult] = useState<PlanningResult>();
  const [run, setRun] = useState<Execution>();
  const [validation, setValidation] = useState("");
  const [recovering, setRecovering] = useState(false);
  const last = useRef<{ signature: string; key: string } | undefined>(undefined);
  const action = useAction(scope.actorId, project.workspaceId);
  const caps = useEvidenceCapabilities(scope);
  const notes = useInfiniteQuery(documentsOptions(scope));
  const tasks = useInfiniteQuery({
    queryKey: [...projectKey(scope), "planning", "tasks"],
    queryFn: ({ signal, pageParam }) =>
      readTasks(project.workspaceId, project.id, defaultTaskFilters, pageParam, 50, signal),
    initialPageParam: null as string | null,
    getNextPageParam: (page) => page.next ?? undefined,
    enabled: project.status !== "archived",
  });
  const original = useQuery({
    queryKey: [...projectKey(scope), "planning", "source", sourceId],
    queryFn: ({ signal }) => readPlanningSource(project.id, sourceId!, signal),
    enabled: Boolean(sourceId),
  });
  const draft = useQuery({
    queryKey: [...projectKey(scope), "planning", "draft", proposalId],
    queryFn: ({ signal }) => readPlanningDraft(project.id, proposalId!, signal),
    enabled: Boolean(proposalId),
  });
  const cited = proposalId
    ? draft.isSuccess
      ? draft.data.evidence
      : []
    : (result?.evidence ?? []);
  const taskList = tasks.data?.pages.flatMap((page) => page.items) ?? [];
  const missingTask = !!taskId && !taskList.some((t) => t.id === taskId);
  const linked = useQuery({
    ...taskOptions(scope, taskId),
    enabled: missingTask && kind === "blocker_report" && project.status !== "archived",
  });
  if (missingTask && linked.isSuccess) taskList.unshift(linked.data.task);
  const unresolved = kind === "blocker_report" && missingTask && !linked.isSuccess;
  const documents = notes.data?.pages.flatMap((page) => page.items) ?? [];
  const active = project.status !== "archived";
  function planningStatus() {
    if (action.pending) return "Processing input";
    if (action.error)
      return sourceId && original.isSuccess ? "Input saved · retry available" : "Request failed";
    if (proposalId) {
      if (draft.isError) return "Draft unavailable";
      return draft.isSuccess
        ? "Proposal · " + draft.data.state.replaceAll("_", " ")
        : "Reading proposal";
    }
    if (result?.status === "clarification_required") return "Clarification needed";
    if (result?.status === "analysis") return "Analysis ready";
    if (sourceId)
      return original.isSuccess
        ? "Saved input"
        : original.isError
          ? "Input unavailable"
          : "Reading saved input";
    return "Ready for input";
  }
  function selection(id: string, enabled: boolean) {
    setSelectionTouched(true);
    setSources((current) =>
      enabled ? [...current, id].slice(0, 19) : current.filter((source) => source !== id),
    );
  }
  const route = (section: string) => projectPath(project.workspaceId, project.id, section);

  function remember(source: string | null, proposal: string | null) {
    const next = new URLSearchParams();
    if (source) next.set("source", source);
    if (proposal) next.set("proposal", proposal);
    void setParams(next, { replace: true, preventScrollReset: true });
  }

  function generate(retry: boolean) {
    if (!active || (!retry && unresolved) || (retry && (!sourceId || !original.data))) return;
    const currentKind = retry ? original.data!.kind : kind;
    const selectedTask = retry ? chosen : taskId;
    const raw = inputs[kind];
    if (!retry && (!raw.trim() || Array.from(raw).length > 16000)) {
      setValidation("Enter a brief or blocker report of up to 16,000 characters.");
      return;
    }
    if (
      retry &&
      result?.status === "clarification_required" &&
      result.candidates.length > 0 &&
      !selectedTask
    ) {
      setValidation("Select the affected task before retrying.");
      return;
    }
    setValidation("");
    const body = {
      ...(retry
        ? { source_version_id: sourceId }
        : { project_id: project.id, [kind === "project_brief" ? "brief" : "note"]: raw }),
      ...(!retry || selectionTouched ? { source_version_ids: sources } : {}),
      ...(caps.modes.length > 1
        ? { evidence_mode: caps.modes.includes(mode) ? mode : "keyword" }
        : {}),
      ...(currentKind === "blocker_report"
        ? {
            ...(selectedTask ? { task_id: selectedTask } : {}),
            ...(!retry ? { create_proposal: !analysisOnly } : {}),
            ...(delay ? { reported_delay: { value: Number(delay), unit } } : {}),
          }
        : {}),
    };
    const signature = JSON.stringify([currentKind, retry, body]);
    const key = last.current?.signature === signature ? last.current.key : crypto.randomUUID();
    last.current = { signature, key };
    setRun(undefined);
    if (!retry) {
      setResult(undefined);
      setRecovering(false);
      remember(null, null);
    }
    void action.run(async () => {
      try {
        const outcome = await planInput(project.id, currentKind, body, key, retry);
        last.current = undefined;
        setResult(outcome);
        setRun(outcome.workflow);
        setRecovering(false);
        setChosen("");
        remember(outcome.sourceId, outcome.proposalId);
        void refreshProjectData(client, scope);
      } catch (failure) {
        setRun(failure instanceof ApiError ? failure.workflow : undefined);
        const saved = failure instanceof ApiError ? failure.details?.source_version_id : undefined;
        if (isResourceId(saved)) {
          remember(saved, null);
          setRecovering(true);
          last.current = undefined;
        }
        throw failure;
      }
    });
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    generate(false);
  }

  return (
    <div className="planning-layout">
      <div className="project-flow planning-intake">
        <section className="surface workflow-panel planning-input" aria-labelledby="planning-input">
          <div className="workflow-heading">
            <h2 id="planning-input">Plan input</h2>
            <Status tone="pending">Offline mock planner</Status>
          </div>
          {active ? (
            <form className="workflow-form" onSubmit={submit}>
              <div className="dependency-segments" role="group" aria-label="Planning workflow">
                {(["project_brief", "blocker_report"] as const).map((item) => (
                  <Button
                    variant="ghost"
                    key={item}
                    aria-pressed={kind === item}
                    disabled={action.pending}
                    onClick={() => setKind(item)}
                  >
                    {kindLabels[item]}
                  </Button>
                ))}
              </div>
              <label htmlFor="planning-input-text">{kindLabels[kind]}</label>
              <textarea
                id="planning-input-text"
                className="input"
                rows={5}
                required
                readOnly={action.pending}
                value={inputs[kind]}
                placeholder={
                  kind === "project_brief"
                    ? "Create tasks for gateway validation and release readiness."
                    : "Authentication is blocked because the test fixture is unavailable."
                }
                onChange={(event) => setInputs({ ...inputs, [kind]: event.target.value })}
              />
              {kind === "blocker_report" && (
                <>
                  <label>
                    Affected task
                    <select
                      className="input"
                      value={taskId}
                      onChange={(event) => setTaskId(event.target.value)}
                      disabled={action.pending}
                    >
                      <option value="">Detect from my description</option>
                      {unresolved && (
                        <option value={taskId}>
                          {linked.isError ? "Task unavailable" : "Checking task…"}
                        </option>
                      )}
                      {taskList.map((item) => (
                        <option key={item.id} value={item.id}>
                          {item.title} · {item.id.slice(0, 8)}
                        </option>
                      ))}
                    </select>
                  </label>
                  {unresolved && linked.isError && (
                    <p role="alert">
                      This task could not be verified. Choose another task or{" "}
                      <button
                        type="button"
                        className="text-action"
                        onClick={() => void linked.refetch()}
                      >
                        retry
                      </button>
                      .
                    </p>
                  )}
                  {tasks.isError && (
                    <Button variant="secondary" onClick={() => void tasks.refetch()}>
                      Retry task list
                    </Button>
                  )}
                  {tasks.hasNextPage && (
                    <Button
                      variant="secondary"
                      disabled={tasks.isFetchingNextPage}
                      onClick={() => void tasks.fetchNextPage()}
                    >
                      Load more tasks
                    </Button>
                  )}
                  <div className="task-field-pair">
                    <label>
                      Reported delay (optional)
                      <Input
                        type="number"
                        min={1}
                        max={2147483647}
                        step={1}
                        value={delay}
                        onChange={(event) => setDelay(event.target.value)}
                      />
                    </label>
                    <label>
                      Delay unit
                      <select
                        className="input"
                        value={unit}
                        onChange={(event) => setUnit(event.target.value as DelayUnit)}
                      >
                        {Object.entries(delayLabels).map(([value, label]) => (
                          <option key={value} value={value}>
                            {label}
                          </option>
                        ))}
                      </select>
                    </label>
                  </div>
                  <label className="planning-check">
                    <input
                      type="checkbox"
                      checked={analysisOnly}
                      onChange={(event) => setAnalysisOnly(event.target.checked)}
                    />{" "}
                    Analyze impact without creating a draft
                  </label>
                </>
              )}
              {caps.modes.length > 1 && (
                <label>
                  Retrieval mode
                  <select
                    className="input"
                    value={mode}
                    onChange={(event) => setMode(event.target.value as RetrievalMode)}
                  >
                    {caps.modes.map((value) => (
                      <option key={value} value={value}>
                        {value}
                      </option>
                    ))}
                  </select>
                </label>
              )}
              <details className="planning-source-picker">
                <summary>
                  Evidence selection {sources.length ? `· ${sources.length} selected` : ""}
                </summary>
                <div className="workflow-stack">
                  {notes.isPending ? (
                    <p role="status">Loading authorized notes…</p>
                  ) : notes.isError ? (
                    <Button variant="secondary" onClick={() => void notes.refetch()}>
                      Retry evidence list
                    </Button>
                  ) : !documents.length ? (
                    <p className="workflow-muted">
                      No project notes are available.{" "}
                      <Link className="text-action" to={route("evidence")}>
                        Open evidence
                      </Link>
                    </p>
                  ) : (
                    documents.map((note) => (
                      <label key={note.id} className="planning-check">
                        <input
                          type="checkbox"
                          checked={sources.includes(note.current.id)}
                          disabled={
                            action.pending ||
                            (sources.length >= 19 && !sources.includes(note.current.id))
                          }
                          onChange={(event) => selection(note.current.id, event.target.checked)}
                        />
                        <span>
                          {note.title}{" "}
                          <span className="workflow-muted">v{note.current.number}</span>
                        </span>
                      </label>
                    ))
                  )}
                  {notes.hasNextPage && (
                    <Button
                      variant="secondary"
                      disabled={notes.isFetchingNextPage}
                      onClick={() => void notes.fetchNextPage()}
                    >
                      Load more evidence
                    </Button>
                  )}
                  {sourceId && !proposalId && (
                    <Button
                      variant="ghost"
                      disabled={action.pending}
                      onClick={() => {
                        setSources([]);
                        setSelectionTouched(true);
                      }}
                    >
                      Use automatic evidence only
                    </Button>
                  )}
                </div>
              </details>
              <div className="workflow-actions">
                <Button type="submit" disabled={action.pending || unresolved}>
                  {kind === "project_brief" ? "Generate draft" : "Analyze blocker"}{" "}
                  <ArrowRight size={16} aria-hidden="true" />
                </Button>
                <ManualDraftForm
                  scope={scope}
                  tasks={taskList}
                  sources={sources}
                  sourceId={sourceId}
                  disabled={action.pending}
                  onSaved={(draft) => remember(sourceId, draft.id)}
                />
              </div>
            </form>
          ) : (
            <p className="workflow-muted">Archived project · saved inputs only</p>
          )}
          {action.pending && <LoadingState label="Waiting for the offline planner…" />}
          <ActionFeedback error={validation || action.error} />
          {result?.status === "draft" && proposalId && (
            <p role="status">
              <a className="text-action" href="#proposed-changes">
                Draft ready · inspect proposed changes
              </a>
            </p>
          )}
        </section>
        {sourceId && (
          <section className="surface workflow-panel" aria-labelledby="saved-planning-input">
            <h2 id="saved-planning-input">Saved original input</h2>
            {original.isPending ? (
              <LoadingState label="Loading saved input…" />
            ) : original.isError ? (
              <>
                <ActionFeedback error="The saved input is unavailable." />
                <Button variant="secondary" onClick={() => void original.refetch()}>
                  Retry saved input read
                </Button>
              </>
            ) : (
              <>
                <p className="workflow-muted">{kindLabels[original.data.kind]}</p>
                <div
                  className="evidence-original"
                  role="region"
                  aria-label="Saved original text"
                  tabIndex={0}
                >
                  {original.data.content}
                </div>
                {active &&
                  !proposalId &&
                  (!result || result.status === "clarification_required" || recovering) && (
                    <div className="workflow-stack">
                      {result?.status === "clarification_required" && (
                        <>
                          <ActionFeedback
                            error={result.message ?? "The planner needs more information."}
                          />
                          {result.candidates.length > 0 && (
                            <label>
                              Select the affected task
                              <select
                                className="input"
                                value={chosen}
                                onChange={(event) => setChosen(event.target.value)}
                              >
                                <option value="">Select a candidate</option>
                                {result.candidates.map((task) => (
                                  <option key={task.id} value={task.id}>
                                    {task.title} · {task.id.slice(0, 8)}
                                  </option>
                                ))}
                              </select>
                            </label>
                          )}
                          {result.missing.length > 0 && (
                            <ul className="planning-list">
                              {result.missing.map((item) => (
                                <li key={item}>{item}</li>
                              ))}
                            </ul>
                          )}
                        </>
                      )}
                      {(!result ||
                        (result.status === "clarification_required" &&
                          !result.candidates.length)) &&
                        original.data.kind === "blocker_report" &&
                        !recovering && (
                          <label>
                            Clarify an affected task
                            <select
                              className="input"
                              value={chosen}
                              onChange={(event) => setChosen(event.target.value)}
                            >
                              <option value="">Reanalyze the saved report</option>
                              {taskList.map((item) => (
                                <option key={item.id} value={item.id}>
                                  {item.title} · {item.id.slice(0, 8)}
                                </option>
                              ))}
                            </select>
                          </label>
                        )}
                      <div className="workflow-actions">
                        <Button
                          variant="secondary"
                          disabled={action.pending}
                          onClick={() => generate(true)}
                        >
                          Retry saved input
                        </Button>
                        <Button
                          variant="ghost"
                          disabled={action.pending}
                          onClick={() => {
                            setKind(original.data.kind);
                            setInputs({ ...inputs, [original.data.kind]: original.data.content });
                            remember(null, null);
                            setResult(undefined);
                            setRun(undefined);
                            setRecovering(false);
                          }}
                        >
                          Use text in a new input
                        </Button>
                      </div>
                    </div>
                  )}
              </>
            )}
          </section>
        )}
      </div>
      <aside className="project-flow planning-summary" aria-label="Planning context and evidence">
        <ExecutionTimeline run={run} />
        <section className="surface workflow-panel planning-context">
          <h2>Planning status</h2>
          <p className="stage-summary" role="status">
            {planningStatus()}
          </p>
          <p className="workflow-muted">
            Drafts leave the official plan unchanged. A manager reviews and approves any changes.
          </p>
          <strong>{project.name}</strong>
          <p className="workflow-muted">
            Plan {project.version === null ? "version unavailable" : "v" + project.version}
          </p>
          <Button asChild variant="secondary">
            <Link
              to={
                route("dependencies") +
                (kind === "blocker_report" && taskId && !unresolved ? "?task=" + taskId : "")
              }
            >
              <GitMerge size={15} aria-hidden="true" /> Explore dependencies
            </Link>
          </Button>
        </section>
        {cited.length > 0 && (
          <PlanningEvidence scope={scope} evidence={cited} mode={result?.evidenceMode} />
        )}
      </aside>
      <div className="project-flow planning-results">
        {result?.blockedTask && (
          <BlockerAnalysis result={result} graphPath={route("dependencies")} />
        )}
        {proposalId && (
          <DraftPreview scope={scope} proposalId={proposalId} query={draft} taskList={taskList} />
        )}
      </div>
    </div>
  );
}

function BlockerAnalysis({ result, graphPath }: { result: PlanningResult; graphPath: string }) {
  const blocked = result.blockedTask!;
  const [expanded, setExpanded] = useState(false);
  return (
    <section className="surface workflow-panel">
      <h2>Blocker analysis</h2>
      <strong>{blocked.title}</strong>
      {result.reason && <p>{result.reason}</p>}
      {blocked.delay && (
        <p className="workflow-muted">
          {blocked.delay.source === "user_reported"
            ? "Reported delay"
            : "Delay extracted from report"}{" "}
          · {blocked.delay.value} {delayLabels[blocked.delay.unit].toLowerCase()}
        </p>
      )}
      <p className="workflow-muted">Schedule not assessed.</p>
      {result.affected.length > 0 && (
        <ul className="project-read-list">
          {result.affected.slice(0, expanded ? 30 : 5).map((task) => (
            <li key={task.id}>
              <div>
                <strong>{task.title}</strong>
                <p className="workflow-muted">
                  {task.path.map((step) => step.title).join(" → ")} · {task.hops}{" "}
                  {task.hops === 1 ? "hop" : "hops"} ·{" "}
                  {task.risk === "potential" ? "Potential impact" : "Structural relationship"}
                </p>
              </div>
              <TaskStatusBadge status={task.status} />
            </li>
          ))}
        </ul>
      )}
      {result.affected.length > 5 && !expanded && (
        <Button variant="secondary" onClick={() => setExpanded(true)}>
          Show more affected tasks
        </Button>
      )}
      {!!result.assumptions.length && (
        <details className="workflow-muted">
          <summary>Analysis assumptions</summary>
          <ul className="planning-list">
            {result.assumptions.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </details>
      )}
      <Link className="text-action" to={graphPath + "?task=" + blocked.id}>
        Inspect full dependency paths
      </Link>
    </section>
  );
}

function PlanningEvidence({
  scope,
  evidence,
  mode,
}: {
  scope: ProjectScope;
  evidence: EvidenceReference[];
  mode?: RetrievalMode;
}) {
  const [limit, setLimit] = useState(3);
  return (
    <section className="surface workflow-panel">
      <div className="workflow-heading">
        <h2>Retrieved evidence</h2>
        {mode && <span className="workflow-muted capitalize">{mode}</span>}
      </div>
      <p className="workflow-muted">
        These sources matched the request. Inspect each excerpt for support or conflicting
        information.
      </p>
      {evidence.slice(0, limit).map((item) => (
        <PlanningCitation key={item.versionId} scope={scope} item={item} />
      ))}
      {limit < evidence.length && (
        <Button variant="secondary" onClick={() => setLimit(limit + 3)}>
          Show more evidence
        </Button>
      )}
    </section>
  );
}

function PlanningCitation({ scope, item }: { scope: ProjectScope; item: EvidenceReference }) {
  const original = useQuery(originalOptions(scope, item.documentId, item.versionId));
  if (original.isPending || original.isFetching)
    return (
      <p role="status" className="workflow-muted">
        Checking source access…
      </p>
    );
  if (!original.isSuccess) return <p className="workflow-muted">A pinned source is unavailable.</p>;
  const excerpt =
    item.start !== null && item.end !== null
      ? splitExcerpt(original.data.content, item.start, item.end)
      : null;
  return (
    <div className="planning-citation">
      <Link
        className="text-action"
        to={
          projectPath(scope.project.workspaceId, scope.project.id, "evidence") +
          "?" +
          evidenceParams(item)
        }
      >
        {item.github
          ? "GitHub · " +
            item.github.repository +
            " #" +
            item.github.number +
            " · " +
            item.github.title
          : item.title}{" "}
        · v{item.version}
      </Link>
      {excerpt ? (
        <blockquote className="evidence-excerpt">{excerpt.match}</blockquote>
      ) : (
        <p className="workflow-muted">
          {item.start === null ? "Pinned source version" : "Exact excerpt is unavailable."}
        </p>
      )}
    </div>
  );
}

const operationLabels = {
  create_task: "Create task",
  update_task: "Update task",
  archive_task: "Archive task",
  add_dependency: "Add dependency",
  remove_dependency: "Remove dependency",
};

function DraftPreview({
  scope,
  proposalId,
  query,
  taskList,
}: {
  scope: ProjectScope;
  proposalId: string;
  query: UseQueryResult<PlanningDraft>;
  taskList: Task[];
}) {
  const client = useQueryClient();
  const action = useAction(scope.actorId, scope.project.workspaceId);
  const key = [...projectKey(scope), "planning", "draft", proposalId];
  if (query.isPending) return <LoadingState label="Loading proposed changes…" />;
  if (query.isError)
    return (
      <section className="surface workflow-panel">
        <ActionFeedback error="The draft is unavailable." />
        <Button variant="secondary" onClick={() => void query.refetch()}>
          Retry draft read
        </Button>
      </section>
    );
  const draft = query.data;
  const validationAllowed =
    scope.project.status !== "archived" && ["draft", "invalid", "validated"].includes(draft.state);
  const taskTitle = (id: string) => taskList.find((task) => task.id === id)?.title ?? id;
  return (
    <>
      {!!draft.unavailable && (
        <ActionFeedback
          error={`${draft.unavailable} required evidence ${draft.unavailable === 1 ? "source is" : "sources are"} unavailable.`}
        />
      )}
      <section className="surface workflow-panel">
        <div className="workflow-heading">
          <h2 id="proposed-changes" tabIndex={-1}>
            Proposed changes
          </h2>
          <Status
            tone={draft.state === "stale" || draft.state === "invalid" ? "attention" : "pending"}
          >
            {draft.state.replaceAll("_", " ")}
          </Status>
        </div>
        <strong>{draft.title}</strong>
        <p className="workflow-muted">{draft.summary}</p>
        <p className="workflow-muted">
          Based on plan {draft.version === null ? "version unavailable" : "v" + draft.version}
        </p>
        <ol className="planning-operations">
          {draft.operations.map((operation, index) => (
            <li key={index}>
              <strong>
                {operationLabels[operation.kind]}
                {operation.target && " · " + taskTitle(operation.target)}
              </strong>
              <dl>
                {Object.entries(operation.fields)
                  .filter(
                    ([, value]) =>
                      value !== undefined && (value !== null || operation.kind === "update_task"),
                  )
                  .map(([field, value]) => (
                    <div key={field}>
                      <dt>{field.replaceAll("_", " ")}</dt>
                      <dd>
                        {typeof value === "string"
                          ? field === "status"
                            ? value.replaceAll("_", " ")
                            : taskTitle(value)
                          : value === null
                            ? "None"
                            : String(value)}
                      </dd>
                    </div>
                  ))}
              </dl>
            </li>
          ))}
        </ol>
      </section>
      <section className="surface workflow-panel">
        <h2>Validation</h2>
        {draft.state === "stale" ? (
          <p className="workflow-muted">
            The committed plan changed. Open proposal review to refresh this draft.
          </p>
        ) : draft.issues.length > 0 ? (
          <ul className="planning-list">
            {draft.issues.map((issue, index) => (
              <li key={index}>
                {issue.code.toLowerCase().replaceAll("_", " ")}
                {issue.operation !== null && ` · operation ${issue.operation + 1}`}
              </li>
            ))}
          </ul>
        ) : (
          <p className="workflow-muted" role="status">
            {draft.state === "validated"
              ? "This draft passed deterministic validation."
              : validationAllowed
                ? "Validate the draft before requesting review."
                : "Open the proposal to see its review history."}
          </p>
        )}
        <ActionFeedback error={action.error} />
        {validationAllowed && (
          <Button
            variant="secondary"
            disabled={action.pending}
            onClick={() =>
              void action.run(async () => {
                const checked = await validatePlanningDraft(scope.project.id, proposalId);
                if (client.getQueryData(key)) client.setQueryData(key, checked);
              })
            }
          >
            {action.pending ? "Validating…" : "Validate draft"}
          </Button>
        )}
        {validationAllowed && (
          <Suspense fallback={<LoadingState label="Opening editor…" />}>
            <DraftEditor scope={scope} proposalId={draft.id} />
          </Suspense>
        )}
        <Button asChild>
          <Link to={proposalPath(scope.project.workspaceId, scope.project.id, draft.id)}>
            Open in proposal review <ArrowUpRight size={15} aria-hidden="true" />
          </Link>
        </Button>
      </section>
    </>
  );
}

function ManualDraftForm({
  scope,
  tasks,
  sources,
  sourceId,
  disabled,
  onSaved,
}: {
  scope: ProjectScope;
  tasks: Task[];
  sources: string[];
  sourceId: string | null;
  disabled: boolean;
  onSaved: (draft: PlanningDraft) => void;
}) {
  const [open, setOpen] = useState(false);
  return (
    <Dialog
      open={open}
      onOpenChange={setOpen}
      title="Manual draft"
      description="Describe one proposed task change for human review."
      trigger={
        <Button variant="secondary" disabled={disabled}>
          <Pencil size={15} aria-hidden="true" /> Manual draft
        </Button>
      }
    >
      <ManualFields
        scope={scope}
        tasks={tasks}
        sources={sources}
        sourceId={sourceId}
        onSaved={(draft) => {
          onSaved(draft);
          setOpen(false);
        }}
      />
    </Dialog>
  );
}

function ManualFields({
  scope,
  tasks,
  sources,
  sourceId,
  onSaved,
}: {
  scope: ProjectScope;
  tasks: Task[];
  sources: string[];
  sourceId: string | null;
  onSaved: (draft: PlanningDraft) => void;
}) {
  const action = useAction(scope.actorId, scope.project.workspaceId);
  const [change, setChange] = useState("create");
  const last = useRef<{ signature: string; key: string } | undefined>(undefined);
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    event.stopPropagation();
    const fields = new FormData(event.currentTarget);
    const field = (key: string) => String(fields.get(key) ?? "").trim();
    const operation: ManualChange["operation"] =
      change === "create"
        ? {
            operation: "create_task",
            temporary_id: "temp:manual-task",
            task: { title: field("task_title") },
          }
        : {
            operation: "update_task",
            task_id: field("task_id"),
            changes: { status: field("status") as TaskStatus },
          };
    const changeBody = {
      title: field("title"),
      summary: field("summary"),
      operation,
      sources: [...new Set(sourceId ? [sourceId, ...sources] : sources)],
    };
    const signature = JSON.stringify(changeBody);
    const key = last.current?.signature === signature ? last.current.key : crypto.randomUUID();
    last.current = { signature, key };
    void action.run(async () =>
      onSaved(await createManualDraft(scope.project.id, changeBody, key)),
    );
  }
  return (
    <form className="workflow-form" onSubmit={submit}>
      <label>
        Draft title
        <Input name="title" required maxLength={250} />
      </label>
      <label>
        Summary
        <textarea name="summary" className="input" rows={3} required maxLength={5000} />
      </label>
      <label>
        Proposed operation
        <select
          className="input"
          value={change}
          onChange={(event) => setChange(event.target.value)}
        >
          <option value="create">Add a task</option>
          <option value="update">Update task status</option>
        </select>
      </label>
      {change === "create" ? (
        <label>
          New task title
          <Input name="task_title" required maxLength={250} />
        </label>
      ) : (
        <>
          <label>
            Existing task
            <select className="input" name="task_id" required>
              <option value="">Select a task</option>
              {tasks.map((task) => (
                <option key={task.id} value={task.id}>
                  {task.title}
                </option>
              ))}
            </select>
          </label>
          <label>
            Proposed status
            <select className="input" name="status">
              {taskStatuses.map((status) => (
                <option key={status} value={status}>
                  {statusLabels[status]}
                </option>
              ))}
            </select>
          </label>
        </>
      )}
      <ActionFeedback error={action.error} />
      <Button type="submit" disabled={action.pending}>
        Save manual draft
      </Button>
    </form>
  );
}
