import { useInfiniteQuery, useQuery, useQueryClient } from "@tanstack/react-query";
import { Archive, Pencil } from "lucide-react";
import { useEffect, useId, useRef, useState, type FormEvent } from "react";
import { Link } from "react-router";
import { projectPath } from "@/lib/routes";
import { ApiError } from "@/lib/api";
import {
  archiveTask,
  priorityLabels,
  saveTask,
  statusLabels,
  taskPriorities,
  taskStatuses,
  type Assignee,
  type Task,
} from "@/lib/project-api";
import {
  assigneesOptions,
  canWriteTasks,
  refreshProjectData,
  taskOptions,
  type ProjectScope,
} from "@/lib/project-queries";
import { projectOptions } from "@/lib/queries";
import {
  changedFields,
  rebaseTaskDraft,
  taskDraft,
  taskFieldLabels,
  taskWriteFields,
  type TaskDraft,
} from "@/lib/task-draft";
import { useAction } from "@/lib/use-action";
import { ProjectTime, TaskStatusBadge } from "./project-status";
import { Button, Input } from "./ui/controls";
import { ActionFeedback, LoadingState } from "./ui/state";

interface InspectorProps {
  scope: ProjectScope;
  onCommitted: (message: string) => void;
}

export function TaskInspector({
  scope,
  taskId,
  onCommitted,
}: InspectorProps & { taskId?: string }) {
  if (taskId) return <ExistingTask scope={scope} taskId={taskId} onCommitted={onCommitted} />;
  return <TaskEditor scope={scope} version={scope.project.version} onCommitted={onCommitted} />;
}

function ExistingTask({ scope, taskId, onCommitted }: InspectorProps & { taskId: string }) {
  const query = useQuery(taskOptions(scope, taskId));
  const assignees = useInfiniteQuery(assigneesOptions(scope));
  const [editing, setEditing] = useState(false);
  const people = assignees.data?.pages.flatMap((page) => page.items) ?? [];
  const canEdit = canWriteTasks(scope.role) && scope.project.status !== "archived";
  const unavailable =
    query.error instanceof ApiError && [403, 404].includes(query.error.status ?? 0);

  if (!query.data || (unavailable && !editing)) {
    if (query.isPending) return <LoadingState label="Loading task details…" />;
    return (
      <div className="workflow-stack">
        <ActionFeedback
          error={
            unavailable
              ? "This task is unavailable or has been archived."
              : "Could not load task details."
          }
        />
        <Button variant="secondary" onClick={() => void query.refetch()}>
          Try again
        </Button>
      </div>
    );
  }

  const { task, version } = query.data;
  if (editing && canEdit) {
    return (
      <TaskEditor
        scope={scope}
        version={version}
        task={task}
        onCommitted={onCommitted}
        onCancel={() => setEditing(false)}
      />
    );
  }

  return (
    <div className="workflow-stack task-inspection">
      <h3>{task.title}</h3>
      {task.description && <p className="task-description">{task.description}</p>}
      <dl className="inspection-list">
        <div>
          <dt>Status</dt>
          <dd>
            <TaskStatusBadge status={task.status} />
          </dd>
        </div>
        <div>
          <dt>Priority</dt>
          <dd>{priorityLabels[task.priority]}</dd>
        </div>
        <div>
          <dt>Assignee</dt>
          <dd>{assigneeName(task.assigned_to, canEdit ? people : [])}</dd>
        </div>
        <div>
          <dt>Start</dt>
          <dd>{task.start_at ? <ProjectTime value={task.start_at} time /> : "Unscheduled"}</dd>
        </div>
        <div>
          <dt>Due</dt>
          <dd>{task.due_at ? <ProjectTime value={task.due_at} time /> : "Unscheduled"}</dd>
        </div>
        {task.duration_minutes !== null && (
          <div>
            <dt>Duration</dt>
            <dd>{task.duration_minutes} minutes</dd>
          </div>
        )}
        {task.completed_at && (
          <div>
            <dt>Completed</dt>
            <dd>
              <ProjectTime value={task.completed_at} time />
            </dd>
          </div>
        )}
        <div>
          <dt>Updated</dt>
          <dd>
            <ProjectTime value={task.updated_at} time />
          </dd>
        </div>
      </dl>
      <Link
        className="text-action"
        to={
          projectPath(scope.project.workspaceId, scope.project.id, "dependencies") +
          "?task=" +
          task.id
        }
      >
        Explore task impact
      </Link>
      {canEdit && (
        <div className="workflow-actions">
          <Button asChild variant="secondary">
            <Link
              to={
                projectPath(scope.project.workspaceId, scope.project.id, "planning") +
                "?task=" +
                task.id
              }
            >
              Report blocker
            </Link>
          </Button>
          <Button onClick={() => setEditing(true)} disabled={version === null}>
            <Pencil size={15} aria-hidden="true" /> Edit task
          </Button>
          {version === null && (
            <p className="workflow-muted">The current plan version is unavailable.</p>
          )}
        </div>
      )}
    </div>
  );
}

function assigneeName(id: string | null, people: Assignee[]) {
  return id ? (people.find((person) => person.id === id)?.fullName ?? "Assigned") : "Unassigned";
}

function TaskEditor({
  scope,
  task,
  version,
  onCommitted,
  onCancel,
}: InspectorProps & {
  task?: Task;
  version: number | null;
  onCancel?: () => void;
}) {
  const client = useQueryClient();
  const { project, actorId } = scope;
  const action = useAction(actorId, project.workspaceId);
  const assignees = useInfiniteQuery(assigneesOptions(scope));
  const people = assignees.isError
    ? []
    : (assignees.data?.pages.flatMap((page) => page.items) ?? []);
  const [draft, setDraft] = useState(() => taskDraft(task));
  const [baseline, setBaseline] = useState(() => taskDraft(task));
  const [baseVersion, setBaseVersion] = useState(version);
  const [validation, setValidation] = useState<"" | "title" | "due">("");
  const [recovery, setRecovery] = useState<"conflict" | "unknown" | null>(null);
  const [updatedFields, setUpdatedFields] = useState<(keyof TaskDraft)[]>([]);
  const [refreshed, setRefreshed] = useState(false);
  const [confirmArchive, setConfirmArchive] = useState(false);
  const base = useId();
  const active = useRef(false);
  const titleInput = useRef<HTMLInputElement>(null);
  const editingExisting = Boolean(task);
  const changed = changedFields(baseline, draft);

  useEffect(() => {
    active.current = true;
    if (editingExisting) titleInput.current?.focus();
    return () => {
      active.current = false;
    };
  }, [editingExisting]);

  function update<K extends keyof TaskDraft>(field: K, value: TaskDraft[K]) {
    setDraft((current) => ({ ...current, [field]: value }));
    setValidation("");
  }

  function commit(archive: boolean) {
    if (baseVersion === null || recovery) return;
    if (!archive && !draft.title.trim()) {
      setValidation("title");
      titleInput.current?.focus();
      return;
    }
    if (!archive && draft.start_at && draft.due_at && draft.due_at < draft.start_at) {
      setValidation("due");
      document.getElementById(base + "-due")?.focus();
      return;
    }
    setValidation("");
    const fields = archive ? {} : taskWriteFields(draft, task ? baseline : undefined);
    void action.run(async () => {
      try {
        if (archive && task) await archiveTask(project.id, task.id, baseVersion);
        else await saveTask(project.workspaceId, project.id, baseVersion, fields, task?.id);
      } catch (error) {
        if (error instanceof ApiError && error.code === "VERSION_CONFLICT") {
          setRecovery("conflict");
          setConfirmArchive(false);
          return;
        }
        if (error instanceof ApiError && (error.kind !== "http" || (error.status ?? 0) >= 500)) {
          setRecovery("unknown");
          setConfirmArchive(false);
          return;
        }
        if (error instanceof ApiError && error.code === "INELIGIBLE_ASSIGNEE")
          void assignees.refetch();
        throw error;
      }
      await refreshProjectData(client, scope);
      if (active.current) {
        onCommitted(archive ? "Task archived." : task ? "Task updated." : "Task created.");
      }
    });
  }

  function refresh() {
    void action.run(async () => {
      if (task) {
        const latest = await client.fetchQuery(taskOptions(scope, task.id));
        const current = taskDraft(latest.task);
        setUpdatedFields(changedFields(baseline, current));
        setDraft(rebaseTaskDraft(baseline, draft, current));
        setBaseline(current);
        setBaseVersion(latest.version);
      } else {
        const latest = await client.fetchQuery(
          projectOptions(actorId, project.workspaceId, project.id),
        );
        setBaseVersion(latest.version);
      }
      setRecovery(null);
      setRefreshed(true);
      void refreshProjectData(client, scope);
    });
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    commit(false);
  }

  return (
    <div className="workflow-stack">
      {task && <h3 className="task-editor-heading">Edit {baseline.title}</h3>}
      <p className="workflow-muted">
        Editing plan {baseVersion === null ? "version unavailable" : "v" + baseVersion}
      </p>
      {recovery && (
        <section className="task-conflict workflow-stack" aria-label="Task update recovery">
          <p role="alert">
            {recovery === "conflict"
              ? "The project changed while you were editing. Your edits are still here."
              : "The server could not confirm the action. Your edits are still here."}
          </p>
          <Button variant="secondary" disabled={action.pending} onClick={refresh}>
            {action.pending ? "Refreshing…" : "Refresh latest version"}
          </Button>
        </section>
      )}
      {refreshed && !recovery && (
        <section className="task-rebased workflow-stack" aria-label="Latest committed version">
          <p role="status">Latest version loaded. Review the committed values before retrying.</p>
          {updatedFields.length > 0 && (
            <dl>
              {updatedFields.map((field) => (
                <div key={field}>
                  <dt>{taskFieldLabels[field]}</dt>
                  <dd>{draftValue(baseline, field, people)}</dd>
                </div>
              ))}
            </dl>
          )}
          {task && !!changed.length && (
            <Button
              variant="secondary"
              onClick={() => setDraft(baseline)}
              disabled={action.pending}
            >
              Use latest values
            </Button>
          )}
        </section>
      )}
      <form className="workflow-form" onSubmit={submit}>
        <fieldset className="workflow-form task-fieldset" disabled={action.pending}>
          <label htmlFor={base + "-title"}>Title</label>
          <Input
            id={base + "-title"}
            aria-invalid={validation === "title"}
            aria-describedby={validation === "title" ? base + "-title-error" : undefined}
            required
            ref={titleInput}
            maxLength={250}
            value={draft.title}
            onChange={(event) => update("title", event.target.value)}
          />
          {validation === "title" && (
            <p role="alert" id={base + "-title-error"} className="form-feedback form-error">
              Enter a task title.
            </p>
          )}
          <label htmlFor={base + "-description"}>Description</label>
          <textarea
            className="input"
            id={base + "-description"}
            rows={3}
            maxLength={5000}
            value={draft.description}
            onChange={(event) => update("description", event.target.value)}
          />
          <div className="task-field-pair">
            <label>
              Status
              <select
                className="input"
                value={draft.status}
                onChange={(event) => update("status", event.target.value as TaskDraft["status"])}
              >
                {taskStatuses.map((status) => (
                  <option key={status} value={status}>
                    {statusLabels[status]}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Priority
              <select
                className="input"
                value={draft.priority}
                onChange={(event) =>
                  update("priority", event.target.value as TaskDraft["priority"])
                }
              >
                {taskPriorities.map((priority) => (
                  <option key={priority} value={priority}>
                    {priorityLabels[priority]}
                  </option>
                ))}
              </select>
            </label>
          </div>
          <label htmlFor={base + "-assignee"}>Assignee</label>
          <select
            className="input"
            id={base + "-assignee"}
            value={draft.assigned_to}
            onChange={(event) => update("assigned_to", event.target.value)}
          >
            <option value="">Unassigned</option>
            {draft.assigned_to && !people.some(({ id }) => id === draft.assigned_to) && (
              <option value={draft.assigned_to}>Selected assignee</option>
            )}
            {people.map(({ id, fullName }) => (
              <option key={id} value={id}>
                {fullName}
              </option>
            ))}
          </select>
          {assignees.isPending && (
            <p className="workflow-muted" role="status">
              Loading eligible assignees…
            </p>
          )}
          {assignees.isError ? (
            <Button variant="secondary" onClick={() => void assignees.refetch()}>
              Retry assignee lookup
            </Button>
          ) : (
            assignees.hasNextPage && (
              <Button
                variant="secondary"
                disabled={assignees.isFetchingNextPage}
                onClick={() => void assignees.fetchNextPage()}
              >
                Load more assignees
              </Button>
            )
          )}
          <label htmlFor={base + "-start"}>Start (UTC)</label>
          <Input
            id={base + "-start"}
            type="datetime-local"
            min="0001-01-01T00:00"
            max="9999-12-31T23:59"
            value={draft.start_at}
            onChange={(event) => update("start_at", event.target.value)}
          />
          <label htmlFor={base + "-due"}>Due (UTC)</label>
          <Input
            id={base + "-due"}
            aria-invalid={validation === "due"}
            aria-describedby={validation === "due" ? base + "-date-error" : undefined}
            type="datetime-local"
            min="0001-01-01T00:00"
            max="9999-12-31T23:59"
            value={draft.due_at}
            onChange={(event) => update("due_at", event.target.value)}
          />
          {validation === "due" && (
            <p role="alert" id={base + "-date-error"} className="form-feedback form-error">
              The due time must be at or after the start time.
            </p>
          )}
          <label htmlFor={base + "-duration"}>Duration in minutes</label>
          <Input
            id={base + "-duration"}
            type="number"
            min={1}
            max={2147483647}
            step={1}
            value={draft.duration_minutes}
            onChange={(event) => update("duration_minutes", event.target.value)}
          />
        </fieldset>
        <ActionFeedback error={action.error} />
        <div className="workflow-actions">
          <Button
            type="submit"
            disabled={
              action.pending || baseVersion === null || !!recovery || (!!task && !changed.length)
            }
          >
            {task ? "Save changes" : "Create task"}
          </Button>
          {onCancel && (
            <Button variant="secondary" disabled={action.pending} onClick={onCancel}>
              Cancel edit
            </Button>
          )}
        </div>
      </form>
      {task &&
        (confirmArchive ? (
          <div className="task-conflict workflow-stack" aria-label="Confirm archive">
            <p>Archive this task? It will leave the active work list.</p>
            <div className="workflow-actions">
              <Button
                variant="secondary"
                disabled={action.pending || !!recovery}
                onClick={() => commit(true)}
              >
                Confirm archive
              </Button>
              <Button
                variant="ghost"
                disabled={action.pending}
                onClick={() => setConfirmArchive(false)}
              >
                Keep task
              </Button>
            </div>
          </div>
        ) : (
          <Button
            className="task-archive-button"
            variant="ghost"
            disabled={action.pending || !!recovery || baseVersion === null}
            onClick={() => setConfirmArchive(true)}
          >
            <Archive size={15} aria-hidden="true" /> Archive task
          </Button>
        ))}
      {action.pending && !recovery && (
        <p role="status" className="workflow-muted">
          Waiting for the server…
        </p>
      )}
    </div>
  );
}

function draftValue(draft: TaskDraft, key: keyof TaskDraft, people: Assignee[]) {
  if (key === "assigned_to") return assigneeName(draft.assigned_to || null, people);
  if (key === "status") return statusLabels[draft.status];
  if (key === "priority") return priorityLabels[draft.priority];
  return draft[key] || "Empty";
}
