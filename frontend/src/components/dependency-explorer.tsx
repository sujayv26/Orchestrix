import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, X, ArrowRight, GitMerge, Plus, RotateCcw, List, Network } from "lucide-react";
import {
  lazy,
  Suspense,
  useEffect,
  useRef,
  useCallback,
  useMemo,
  useState,
  type FormEvent,
} from "react";
import { Link, useSearchParams } from "react-router";
import { ApiError, isResourceId } from "@/lib/api";
import {
  createDependency,
  readDependencies,
  readGraph,
  readTaskImpact,
  removeDependency,
  type AffectedTask,
  type Dependency,
  type GraphTask,
  type TaskImpact,
} from "@/lib/dependency-api";
import { statusLabels, taskStatuses } from "@/lib/project-api";
import { connections, canvasGraph, compactCanvas } from "@/lib/dependency-layout";
import {
  canWriteTasks,
  taskOptions,
  projectKey,
  refreshProjectData,
  type ProjectScope,
} from "@/lib/project-queries";
import { projectPath } from "@/lib/routes";
import { useAction } from "@/lib/use-action";
import { ImpactDetails, TaskContext } from "./impact-details";
import { TaskStatusBadge } from "./project-status";
import { Button } from "./ui/controls";
import { CloseDialog, Dialog } from "./ui/dialog";
import { ActionFeedback, LoadingState, StateCard } from "./ui/state";

const DependencyCanvas = lazy(() => import("./dependency-canvas"));

export default function DependencyExplorer({ scope }: { scope: ProjectScope }) {
  const { project } = scope;
  const [params, setParams] = useSearchParams();
  const task = params.get("task");
  const selected = isResourceId(task) ? task.toLowerCase() : "";
  const [view, setView] = useState(() =>
    window.matchMedia("(max-width: 720px)").matches && !selected ? "list" : "graph",
  );
  const [term, setTerm] = useState("");
  const [status, setStatus] = useState("");
  const [reset, setReset] = useState(0);

  const [notice, setNotice] = useState("");
  const [highlight, setHighlight] = useState<{ source: string; target: string }>();
  const editable = canWriteTasks(scope.role) && project.status !== "archived";
  const graph = useQuery({
    queryKey: [...projectKey(scope), "graph"],
    queryFn: ({ signal }) => readGraph(project.id, signal),
  });
  const graphData = graph.isSuccess ? graph.data : undefined;
  const impact = useQuery({
    queryKey: [...projectKey(scope), "impact", selected],
    queryFn: ({ signal }) => readTaskImpact(project.id, selected, signal),
    enabled: Boolean(selected) && project.status !== "archived",
  });
  const currentTask =
    graphData?.nodes.find((node) => node.id === selected) ??
    (graph.isError && impact.isSuccess ? impact.data.startingTask : undefined);
  const details = useQuery({
    ...taskOptions(scope, selected),
    enabled: !!currentTask && project.status !== "archived",
  });
  const mismatch = Boolean(
    graphData &&
    ((impact.isSuccess && graphData.version !== impact.data.version) ||
      (details.isSuccess && graphData.version !== details.data.version)),
  );
  const result = impact.isSuccess && !mismatch && currentTask ? impact.data : undefined;
  const official =
    details.isSuccess && graphData && graphData.version !== null && !mismatch && currentTask
      ? details.data.task
      : undefined;
  const relations = useMemo(() => {
    if (!graphData || view !== "list") return;
    const { before, after } = connections(graphData);
    const names = new Map(graphData.nodes.map((n) => [n.id, n.title]));
    const labels = (ids: string[] = []) => ids.map((id) => names.get(id)).join(", ");
    return (id: string) => ({ before: labels(before.get(id)), after: labels(after.get(id)) });
  }, [graphData, view]);
  const prerequisites = useMemo(() => {
    const ids = new Set(graphData?.edges.filter((e) => e.target === selected).map((e) => e.source));
    return graphData?.nodes.filter((n) => ids.has(n.id)) ?? [];
  }, [graphData, selected]);
  const inspector = useRef<HTMLElement>(null);
  const opener = useRef<HTMLElement | null>(null);
  const picker = useRef<HTMLSelectElement>(null);
  useEffect(() => {
    if (!selected) return;
    const panel = inspector.current;
    if (!panel) return;
    panel.scrollTop = 0;
    const active = document.activeElement;
    if (active instanceof HTMLElement && !panel.contains(active) && active !== document.body)
      opener.current = active;
    if (window.matchMedia("(max-width: 1080px)").matches || active?.matches(":focus-visible")) {
      // Let route focus restoration finish before moving to the newly opened panel.
      const frame = requestAnimationFrame(() => {
        panel.querySelector("h2")?.focus({ preventScroll: true });
        panel.scrollIntoView({ block: "start" });
      });
      return () => cancelAnimationFrame(frame);
    }
  }, [selected]);
  const focused = graphData && compactCanvas(graphData);
  const diagram = useMemo(
    () => (graphData ? canvasGraph(graphData, selected, result) : undefined),
    [graphData, selected, result],
  );
  const showText = view === "relationships" || graph.isError;
  const independent = useMemo(() => {
    const linked = new Set(graphData?.edges.flatMap((e) => [e.source, e.target]));
    return new Set(graphData?.nodes.filter((n) => !linked.has(n.id)).map((n) => n.id));
  }, [graphData]);
  const filtered = useMemo(
    () =>
      graphData?.nodes.filter(
        (n) =>
          (!status || (status === "independent" ? independent.has(n.id) : n.status === status)) &&
          n.title.toLowerCase().includes(term.trim().toLowerCase()),
      ) ?? [],
    [graphData, term, status, independent],
  );
  const matches = useMemo(
    () => (term || status ? new Set(filtered.map((n) => n.id)) : undefined),
    [term, status, filtered],
  );

  const select = useCallback(
    (taskId: string) => {
      setHighlight(undefined);
      setParams(
        (current) => {
          const next = new URLSearchParams(current);
          if (taskId) next.set("task", taskId);
          else next.delete("task");
          return next;
        },
        { replace: true, preventScrollReset: true },
      );
    },
    [setParams, setHighlight],
  );

  const closeInspector = useCallback(() => {
    select("");
    const target = opener.current;
    requestAnimationFrame(() => {
      (target?.isConnected ? target : picker.current)?.focus();
    });
  }, [select]);
  useEffect(() => {
    if (!selected) return;
    function escape(event: KeyboardEvent) {
      if (
        event.key === "Escape" &&
        !event.defaultPrevented &&
        !document.querySelector('[role="dialog"]')
      )
        closeInspector();
    }
    document.addEventListener("keydown", escape);
    return () => document.removeEventListener("keydown", escape);
  }, [selected, closeInspector]);
  return (
    <div className={"intelligence-grid dependency-space" + (selected ? " inspected" : "")}>
      <div className="project-flow">
        <section className="surface directory" aria-labelledby="dependency-title">
          <div className="directory-heading">
            <h2 id="dependency-title">
              {graphData
                ? "Committed plan · " +
                  (graphData.version === null ? "version unavailable" : "v" + graphData.version) +
                  " / " +
                  graphData.nodes.length +
                  " tasks · " +
                  graphData.edges.length +
                  " links"
                : "Dependency explorer"}
            </h2>
            {editable && graphData && graphData.nodes.length > 1 && graphData.version !== null && (
              <DependencyEdit
                scope={scope}
                tasks={graphData.nodes}
                version={graphData.version}
                source={selected}
              />
            )}
          </div>
          <div className={"dependency-toolbar" + (focused ? " focused-toolbar" : "")}>
            <div className="dependency-segments" role="group" aria-label="Dependency view">
              <Button
                variant="ghost"
                aria-pressed={!showText && view === "graph"}
                disabled={graph.isError}
                onClick={() => setView("graph")}
              >
                <Network size={16} aria-hidden="true" />
                Graph
              </Button>
              <Button
                variant="ghost"
                aria-pressed={view === "list" && !showText}
                disabled={graph.isError}
                onClick={() => setView("list")}
              >
                <List size={16} aria-hidden="true" />
                List
              </Button>{" "}
              <Button
                variant="ghost"
                aria-pressed={showText}
                onClick={() => setView("relationships")}
              >
                Relationships
              </Button>
            </div>
            {!!graphData?.nodes.length && (
              <>
                {!showText && (
                  <>
                    <input
                      type="search"
                      className="input graph-find"
                      placeholder="Search tasks"
                      aria-label="Search graph tasks"
                      value={term}
                      maxLength={200}
                      onChange={(e) => setTerm(e.target.value)}
                      onKeyDown={(e) => {
                        if (e.key === "Enter" && filtered[0]) select(filtered[0].id);
                      }}
                    />
                    <select
                      className="input graph-filter"
                      aria-label="Filter tasks"
                      value={status}
                      onChange={(e) => setStatus(e.target.value)}
                    >
                      <option value="">All statuses</option>
                      {taskStatuses.map((s) => (
                        <option value={s} key={s}>
                          {statusLabels[s]}
                        </option>
                      ))}
                      <option value="independent">Independent</option>
                    </select>
                  </>
                )}
                <label className="dependency-select">
                  <span className="sr-only">Inspect task</span>
                  <select
                    className="input"
                    ref={picker}
                    value={currentTask?.id ?? ""}
                    onChange={(event) => select(event.target.value)}
                  >
                    <option value="">Inspect task</option>
                    {(showText ? graphData.nodes : filtered).map((node) => (
                      <option key={node.id} value={node.id}>
                        {node.title}
                      </option>
                    ))}
                  </select>
                </label>
                <Button
                  variant="secondary"
                  size="icon"
                  aria-label="Reset graph"
                  title="Reset layout, filters and selection"
                  onClick={() => {
                    setTerm("");
                    setStatus("");
                    select("");
                    setReset((r) => r + 1);
                  }}
                >
                  <RotateCcw size={16} aria-hidden="true" />
                </Button>
                {matches && !showText && (
                  <span className="workflow-muted" role="status">
                    {filtered.length} matches ·{" "}
                    {view === "graph"
                      ? "Other tasks dimmed. Press Enter in search to inspect the first match."
                      : "Filtered list"}
                  </span>
                )}
              </>
            )}
          </div>
          {project.status === "archived" && (
            <p className="dependency-note">Archived project · read-only dependency snapshot</p>
          )}

          {graph.isError && (
            <div className="dependency-note workflow-stack">
              <ActionFeedback
                error={
                  graph.error instanceof ApiError && graph.error.code === "GRAPH_TOO_LARGE"
                    ? "The project exceeds the graph limit. Browse its stored relationships below."
                    : "The dependency graph could not load."
                }
              />
              <Button variant="secondary" onClick={() => void graph.refetch()}>
                Retry graph
              </Button>
            </div>
          )}
          {notice && (
            <div className="dependency-note">
              <ActionFeedback success={notice} />
            </div>
          )}
          {showText ? (
            <Relationships
              scope={scope}
              tasks={graphData?.nodes ?? []}
              editable={editable}
              onSelect={select}
              onRemove={() => setNotice("Dependency removed.")}
            />
          ) : graph.isPending ? (
            <LoadingState label="Loading dependency graph…" />
          ) : !graphData?.nodes.length ? (
            <StateCard
              icon={GitMerge}
              title="No active tasks"
              description="Add an active task to start exploring dependencies."
            />
          ) : view === "list" ? (
            <div className="graph-list">
              <ul className="project-read-list">
                {filtered.map((task) => {
                  const links = relations?.(task.id);
                  return (
                    <li key={task.id}>
                      <div>
                        <button
                          className="task-title-link"
                          aria-pressed={selected === task.id}
                          onClick={() => select(task.id)}
                        >
                          {task.title}
                          {independent.has(task.id) && <small>Independent</small>}
                        </button>
                        {links?.before && <small>Waits for {links.before}</small>}
                        {links?.after && <small>Needed by {links.after}</small>}
                      </div>
                      <TaskStatusBadge status={task.status} />
                    </li>
                  );
                })}
              </ul>
            </div>
          ) : focused && !currentTask ? (
            <StateCard
              icon={GitMerge}
              title="Select a task to focus the graph"
              description="This project has a large graph. Select a task to see nearby relationships, or browse the complete text list."
            />
          ) : diagram ? (
            <>
              <Suspense
                fallback={
                  <div className="dependency-canvas dependency-canvas-loading">
                    <LoadingState label="Opening graph canvas…" />
                  </div>
                }
              >
                <DependencyCanvas
                  key={reset}
                  graph={diagram}
                  matches={matches}
                  independent={independent}
                  selected={selected}
                  impact={result}
                  selectedPath={highlight?.source === selected ? highlight.target : undefined}
                  onSelect={select}
                />
              </Suspense>
              <p className="dependency-note">
                {focused
                  ? "Focused graph view. Relationships includes the complete stored list."
                  : graphData.edges.length
                    ? "Prerequisite → dependent" +
                      (selected ? " · Long dashes upstream · Short dashes downstream" : "")
                    : "The active tasks have no dependencies."}
              </p>
            </>
          ) : null}
        </section>
      </div>
      {selected && (
        <section
          ref={inspector}
          className="surface workflow-panel dependency-inspector"
          aria-labelledby="impact-title"
        >
          <div className="workflow-heading">
            <h2 id="impact-title" tabIndex={-1}>
              Task impact
            </h2>
            <Button
              variant="ghost"
              size="icon"
              aria-label="Close inspector"
              title="Close inspector"
              onClick={closeInspector}
            >
              <X size={18} aria-hidden="true" />
            </Button>
          </div>
          {currentTask && (
            <>
              <div className="workflow-heading">
                <h3>{currentTask.title}</h3>
                <TaskStatusBadge status={currentTask.status} />
              </div>
              {official ? (
                <ImpactDetails scope={scope} task={official} />
              ) : (
                project.status !== "archived" &&
                !mismatch &&
                (details.isPending ? (
                  <p className="loading-task-detail" role="status">
                    Loading task details…
                  </p>
                ) : (
                  <div className="workflow-muted">
                    Task details unavailable for this plan.{" "}
                    <Button variant="ghost" onClick={() => void details.refetch()}>
                      Retry details
                    </Button>
                  </div>
                ))
              )}
              {impact.isPending && project.status !== "archived" && (
                <div className="impact-summary pending-impact">Checking dependencies…</div>
              )}
              {result && (
                <div className="impact-summary" aria-live="polite">
                  <div className="dependency-counts">
                    <span>
                      <strong>{result.downstream}</strong> downstream
                    </span>
                    <span>
                      <strong>{result.potential}</strong> potentially affected
                    </span>
                  </div>
                  <p>Schedule not assessed.</p>
                </div>
              )}
              {graphData && (
                <div className="prerequisites">
                  <h4>Direct prerequisites</h4>
                  {prerequisites.length ? (
                    prerequisites.map((n) => (
                      <button className="text-action" key={n.id} onClick={() => select(n.id)}>
                        <ArrowLeft size={15} aria-hidden="true" />
                        {n.title}
                      </button>
                    ))
                  ) : (
                    <p className="workflow-muted">
                      {independent.has(selected) ? "Independent task" : "No prerequisites"}
                    </p>
                  )}
                </div>
              )}
            </>
          )}
          {project.status === "archived" ? (
            <p className="workflow-muted">Task impact is unavailable for archived projects.</p>
          ) : mismatch || impact.isError || (graph.isSuccess && !currentTask) ? (
            <>
              <ActionFeedback
                error={
                  mismatch
                    ? "Plan versions differ. Refresh before comparing task details and impact."
                    : impact.error instanceof ApiError && impact.error.code === "IMPACT_TOO_LARGE"
                      ? "This task has too many explanation paths. Explore a nearer dependent task or browse Relationships."
                      : "Impact is unavailable for this task."
                }
              />
              <Button
                variant="secondary"
                onClick={() => {
                  void graph.refetch();
                  void impact.refetch();
                  if (currentTask) void details.refetch();
                }}
              >
                Refresh impact
              </Button>
            </>
          ) : result ? (
            <ImpactList
              key={selected + "/" + result.version}
              result={result}
              onSelect={select}
              onHighlight={(target) =>
                setHighlight(target ? { source: selected, target } : undefined)
              }
            />
          ) : (
            <LoadingState label="Loading task impact…" />
          )}
          {currentTask && project.status !== "archived" && !mismatch && !impact.isPending && (
            <>
              <div className="workflow-stack">
                <Button asChild variant="secondary">
                  <Link
                    to={projectPath(project.workspaceId, project.id, "tasks") + "?task=" + selected}
                  >
                    {editable ? "View or edit task" : "View task details"}
                  </Link>
                </Button>
                {editable && (
                  <Button asChild>
                    <Link
                      to={
                        projectPath(project.workspaceId, project.id, "planning") +
                        "?task=" +
                        selected
                      }
                    >
                      Report blocker
                    </Link>
                  </Button>
                )}
              </div>
              {official && graphData?.version != null && (
                <TaskContext
                  key={selected}
                  scope={scope}
                  task={official}
                  version={graphData.version}
                />
              )}
            </>
          )}
        </section>
      )}
    </div>
  );
}

function ImpactList({
  result,
  onSelect,
  onHighlight,
}: {
  result: TaskImpact;
  onSelect: (id: string) => void;
  onHighlight: (id: string) => void;
}) {
  const [open, setOpen] = useState("");
  const [limit, setLimit] = useState(10);
  const [pathLimit, setPathLimit] = useState(35);
  function toggle(task: AffectedTask) {
    const target = open === task.id ? "" : task.id;
    setOpen(target);
    onHighlight(target);
    setPathLimit(35);
  }
  return (
    <div className="workflow-stack">
      <h4>Downstream paths</h4>
      {result.affected.length ? (
        <ul className="impact-list">
          {result.affected.slice(0, limit).map((task) => (
            <li key={task.id}>
              <button
                className="impact-row"
                aria-expanded={open === task.id}
                onClick={() => toggle(task)}
              >
                <strong>{task.title}</strong>
                <span className="workflow-muted">
                  {task.distance} {task.distance === 1 ? "hop" : "hops"} ·{" "}
                  {task.risk === "potential" ? "Potential impact" : "Structural relationship"}
                </span>
              </button>
              <div className="workflow-heading">
                <TaskStatusBadge status={task.status} />
                <button
                  className="text-action"
                  aria-label={"Inspect " + task.title}
                  onClick={() => onSelect(task.id)}
                >
                  Inspect <ArrowRight size={14} aria-hidden="true" />
                </button>
              </div>
              {open === task.id && (
                <div className="impact-path">
                  <ol aria-label={`Explanation path to ${task.title}`}>
                    {task.path.slice(0, pathLimit).map((step) => (
                      <li key={step.id}>
                        <button className="text-action" onClick={() => onSelect(step.id)}>
                          {step.title}
                        </button>
                      </li>
                    ))}
                  </ol>
                  {task.path.length > pathLimit && (
                    <Button variant="secondary" onClick={() => setPathLimit(pathLimit + 35)}>
                      Show more steps
                    </Button>
                  )}
                </div>
              )}
            </li>
          ))}
        </ul>
      ) : (
        <p>No downstream tasks are reachable from this task.</p>
      )}
      {result.affected.length > limit && (
        <Button variant="secondary" onClick={() => setLimit(limit + 10)}>
          Show more affected tasks
        </Button>
      )}
      {!!result.assumptions.length && (
        <details className="workflow-muted">
          <summary>Analysis assumptions</summary>
          <ul>
            {result.assumptions.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </details>
      )}
    </div>
  );
}

function Relationships({
  scope,
  tasks,
  editable,
  onSelect,
  onRemove,
}: {
  scope: ProjectScope;
  tasks: GraphTask[];
  editable: boolean;
  onSelect: (id: string) => void;
  onRemove: () => void;
}) {
  const [cursors, setCursors] = useState<(string | null)[]>([null]);
  const cursor = cursors.at(-1) ?? null;
  const page = useQuery({
    queryKey: [...projectKey(scope), "relationships", cursor],
    queryFn: ({ signal }) => readDependencies(scope.project.id, cursor, signal),
  });
  const names = new Map(tasks.map((task) => [task.id, task.title]));
  const taskLink = (id: string) =>
    names.has(id) ? (
      <button className="text-action" onClick={() => onSelect(id)}>
        {names.get(id)}
      </button>
    ) : (
      <Link
        className="text-action"
        to={projectPath(scope.project.workspaceId, scope.project.id, "tasks") + "?task=" + id}
      >
        Task {id.slice(0, 8)}
      </Link>
    );
  if (page.isPending) return <LoadingState label="Loading relationships…" />;
  if (page.isError)
    return (
      <div className="dependency-note workflow-stack">
        <ActionFeedback error="Stored relationships could not load." />
        <Button variant="secondary" onClick={() => void page.refetch()}>
          Retry relationships
        </Button>
      </div>
    );
  return (
    <div className="relationship-list">
      <p className="workflow-muted">Prerequisite → dependent</p>
      {page.data.items.length ? (
        <ul className="project-read-list">
          {page.data.items.map((edge) => (
            <li key={edge.id}>
              <div className="relationship-label">
                {taskLink(edge.source)} <ArrowRight size={15} aria-hidden="true" />{" "}
                {taskLink(edge.target)}
              </div>
              {editable && page.data.version !== null && (
                <DependencyEdit
                  scope={scope}
                  tasks={tasks}
                  version={page.data.version}
                  edge={edge}
                  onRemove={onRemove}
                />
              )}
            </li>
          ))}
        </ul>
      ) : (
        <p>No stored relationships on this page.</p>
      )}
      {(cursors.length > 1 || page.data.next) && (
        <div className="workflow-actions">
          <Button
            variant="secondary"
            disabled={cursors.length === 1}
            onClick={() => setCursors(cursors.slice(0, -1))}
          >
            Previous
          </Button>
          <span role="status">Page {cursors.length}</span>
          <Button
            variant="secondary"
            disabled={!page.data.next}
            onClick={() => setCursors([...cursors, page.data.next])}
          >
            Next
          </Button>
        </div>
      )}
    </div>
  );
}

function DependencyEdit(props: {
  scope: ProjectScope;
  tasks: GraphTask[];
  version: number;
  source?: string;
  edge?: Dependency;
  onRemove?: () => void;
}) {
  const [open, setOpen] = useState(false);
  const [openingVersion, setOpeningVersion] = useState(props.version);
  const removing = Boolean(props.edge);
  return (
    <Dialog
      title={removing ? "Remove dependency" : "Add dependency"}
      description={
        removing
          ? "Review the relationship before removing it from the official plan."
          : "Choose the prerequisite first, then the task that depends on it."
      }
      open={open}
      onOpenChange={(value) => {
        if (value) setOpeningVersion(props.version);
        setOpen(value);
      }}
      trigger={
        removing ? (
          <Button
            variant="secondary"
            aria-label={`Remove dependency ${props.edge?.id.slice(0, 8)}`}
          >
            Remove
          </Button>
        ) : (
          <Button variant="secondary">
            <Plus size={16} aria-hidden="true" /> Add dependency
          </Button>
        )
      }
    >
      <DependencyForm {...props} version={openingVersion} />
    </Dialog>
  );
}

function DependencyForm({
  scope,
  tasks,
  version,
  source,
  edge,
  onRemove,
}: {
  scope: ProjectScope;
  tasks: GraphTask[];
  version: number;
  source?: string;
  edge?: Dependency;
  onRemove?: () => void;
}) {
  const client = useQueryClient();
  const action = useAction(scope.actorId, scope.project.workspaceId);
  const [prerequisite, setPrerequisite] = useState(source ?? "");
  const [dependent, setDependent] = useState("");
  const [expected, setExpected] = useState<number | null>(version);
  const [conflict, setConflict] = useState(false);
  const [confirmed, setConfirmed] = useState(false);
  const [validation, setValidation] = useState("");
  const projectId = scope.project.id;

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (expected === null || conflict || confirmed) return;
    if (!edge && prerequisite === dependent) {
      setValidation("A task cannot be its own prerequisite.");
      return;
    }
    setValidation("");
    void action.run(async () => {
      try {
        if (edge) await removeDependency(projectId, edge.id, expected);
        else await createDependency(projectId, prerequisite, dependent, expected);
      } catch (error) {
        if (error instanceof ApiError && error.code === "VERSION_CONFLICT") {
          setConflict(true);
          return;
        }
        throw error;
      }
      setConfirmed(true);
      if (edge) onRemove?.();
      await refreshProjectData(client, scope);
    });
  }

  function refresh() {
    void action.run(async () => {
      const latest = await refreshProjectData(client, scope).then(async () => {
        if (!edge)
          return (
            await client.fetchQuery({
              queryKey: [...projectKey(scope), "graph"],
              queryFn: ({ signal }) => readGraph(projectId, signal),
            })
          ).version;
        // Any relationships page carries the current plan version.
        return (
          await client.fetchQuery({
            queryKey: [...projectKey(scope), "relationships", null],
            queryFn: ({ signal }) => readDependencies(projectId, null, signal),
          })
        ).version;
      });
      setExpected(latest);
      setConflict(false);
    }, "Latest plan loaded. Review the dependency before retrying.");
  }

  const options = tasks.map((task) => (
    <option key={task.id} value={task.id}>
      {task.title}
    </option>
  ));
  const label = (id: string) =>
    tasks.find((task) => task.id === id)?.title ?? `Task ${id.slice(0, 8)}`;
  return (
    <form className="workflow-form" onSubmit={submit}>
      <p className="workflow-muted">
        Plan {expected === null ? "version unavailable" : "v" + expected}
      </p>
      {edge ? (
        <p>
          {label(edge.source)} → {label(edge.target)}
        </p>
      ) : (
        <>
          <label>
            Prerequisite task
            <select
              className="input"
              required
              disabled={confirmed || action.pending}
              value={prerequisite}
              onChange={(event) => setPrerequisite(event.target.value)}
            >
              <option value="">Select prerequisite</option>
              {options}
            </select>
          </label>
          <label>
            Dependent task
            <select
              className="input"
              required
              disabled={confirmed || action.pending}
              value={dependent}
              onChange={(event) => setDependent(event.target.value)}
            >
              <option value="">Select dependent</option>
              {options}
            </select>
          </label>
        </>
      )}
      {conflict && (
        <>
          <ActionFeedback error="The project changed. Refresh the plan before retrying." />
          <Button variant="secondary" disabled={action.pending} onClick={refresh}>
            Refresh latest version
          </Button>
        </>
      )}
      <ActionFeedback
        error={validation || action.error}
        success={confirmed ? (edge ? "" : "Dependency added.") : action.success}
      />
      <div className="workflow-actions">
        {confirmed ? (
          <CloseDialog>
            <Button>Done</Button>
          </CloseDialog>
        ) : (
          <Button type="submit" disabled={expected === null || conflict || action.pending}>
            {edge ? "Confirm removal" : "Save dependency"}
          </Button>
        )}
      </div>
    </form>
  );
}
