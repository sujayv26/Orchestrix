import { useInfiniteQuery, useQuery } from "@tanstack/react-query";
import { ArrowLeft, ArrowRight, ListChecks, Plus, Search } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { useSearchParams } from "react-router";
import { isResourceId } from "@/lib/api";
import {
  priorityLabels,
  statusLabels,
  taskPriorities,
  taskSorts,
  taskStatuses,
  type Assignee,
  type Task,
  type TaskFilters,
} from "@/lib/project-api";
import {
  assigneesOptions,
  canWriteTasks,
  readTaskFilters,
  taskListOptions,
  type ProjectScope,
} from "@/lib/project-queries";
import { ProjectTime, TaskStatusBadge } from "./project-status";
import { TaskInspector } from "./task-inspector";
import { Button, Input } from "./ui/controls";
import { Dialog } from "./ui/dialog";
import { ActionFeedback, LoadingState, StateCard } from "./ui/state";

export function TaskWorklist({ scope }: { scope: ProjectScope }) {
  const [params, setParams] = useSearchParams();
  const [notice, setNotice] = useState("");
  const heading = useRef<HTMLHeadingElement>(null);
  const opener = useRef<HTMLButtonElement>(null);
  const searchInput = useRef<HTMLInputElement>(null);
  const writable = canWriteTasks(scope.role) && scope.project.status !== "archived";
  const filters = readTaskFilters(params, writable);
  const selected = params.get("task");
  const taskId = isResourceId(selected) ? selected.toLowerCase() : undefined;
  const creating = writable && selected === "new";
  const assignees = useInfiniteQuery(assigneesOptions(scope));
  const people = assignees.isError
    ? []
    : (assignees.data?.pages.flatMap((page) => page.items) ?? []);

  useEffect(() => {
    if (searchInput.current) searchInput.current.value = filters.q;
  }, [filters.q]);

  function changeParam(key: string, value: string, replace = false) {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value);
    else next.delete(key);
    void setParams(next, { replace, preventScrollReset: true });
  }

  function openTask(button: HTMLButtonElement, id: string) {
    opener.current = button;
    setNotice("");
    changeParam("task", id);
  }

  function confirm(message: string) {
    setNotice(message);
    changeParam("task", "", true);
  }

  function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const value = new FormData(event.currentTarget).get("q");
    changeParam("q", typeof value === "string" ? value.trim() : "");
  }

  return (
    <section className="surface directory" aria-labelledby="tasks-heading">
      <div className="directory-heading">
        <h2 id="tasks-heading" ref={heading} tabIndex={-1}>
          Work list
        </h2>
        {writable && (
          <Button onClick={(event) => openTask(event.currentTarget, "new")}>
            <Plus size={17} aria-hidden="true" /> New task
          </Button>
        )}
      </div>
      <div className="task-toolbar">
        <form className="task-search" role="search" onSubmit={search}>
          <label className="sr-only" htmlFor="task-search">
            Search tasks
          </label>
          <Input
            ref={searchInput}
            id="task-search"
            name="q"
            type="search"
            defaultValue={filters.q}
            maxLength={100}
            placeholder="Search tasks"
          />
          <Button variant="secondary" size="icon" type="submit" aria-label="Apply task search">
            <Search size={17} aria-hidden="true" />
          </Button>
        </form>
        <div className="task-filters">
          <label>
            <span>Status</span>
            <select
              className="input"
              value={filters.status}
              onChange={(event) => changeParam("status", event.target.value)}
            >
              <option value="">All statuses</option>
              {taskStatuses.map((status) => (
                <option key={status} value={status}>
                  {statusLabels[status]}
                </option>
              ))}
            </select>
          </label>
          <label>
            <span>Priority</span>
            <select
              className="input"
              value={filters.priority}
              onChange={(event) => changeParam("priority", event.target.value)}
            >
              <option value="">All priorities</option>
              {taskPriorities.map((priority) => (
                <option key={priority} value={priority}>
                  {priorityLabels[priority]}
                </option>
              ))}
            </select>
          </label>
          <label>
            <span>Sort</span>
            <select
              className="input"
              value={filters.sort}
              onChange={(event) => changeParam("sort", event.target.value)}
            >
              {taskSorts.map((sort) => (
                <option key={sort} value={sort}>
                  {sortLabels[sort]}
                </option>
              ))}
            </select>
          </label>
          {writable && (
            <label>
              <span>Assignee</span>
              <select
                className="input"
                value={filters.assigned_to}
                onChange={(event) => changeParam("assigned_to", event.target.value)}
              >
                <option value="">All assignees</option>
                <option value={scope.actorId}>My tasks</option>
                {filters.assigned_to &&
                  filters.assigned_to !== scope.actorId &&
                  !people.some(({ id }) => id === filters.assigned_to) && (
                    <option value={filters.assigned_to}>Selected assignee</option>
                  )}
                {people
                  .filter((person) => person.id !== scope.actorId)
                  .map(({ id, fullName }) => (
                    <option key={id} value={id}>
                      {fullName}
                    </option>
                  ))}
              </select>
            </label>
          )}
        </div>
        {writable &&
          (assignees.isError ? (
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
          ))}
        {notice && <ActionFeedback success={notice} />}
      </div>
      <TaskTable
        key={JSON.stringify(filters)}
        scope={scope}
        filters={filters}
        people={people}
        onOpen={openTask}
      />
      <Dialog
        placement="right"
        className="task-drawer"
        open={creating || Boolean(taskId)}
        title={creating ? "New task" : "Task details"}
        description={creating ? "Add an official task to the project plan." : scope.project.name}
        onOpenChange={(open) => {
          if (!open) changeParam("task", "", true);
        }}
        onCloseAutoFocus={(event) => {
          event.preventDefault();
          (opener.current?.isConnected ? opener.current : heading.current)?.focus();
        }}
      >
        {(creating || taskId) && (
          <TaskInspector
            key={taskId ?? "new"}
            scope={scope}
            taskId={taskId}
            onCommitted={confirm}
          />
        )}
      </Dialog>
    </section>
  );
}

const sortLabels: Record<TaskFilters["sort"], string> = {
  "-created_at": "Newest first",
  created_at: "Oldest first",
  title: "Title A–Z",
  "-title": "Title Z–A",
};

function TaskTable({
  scope,
  filters,
  people,
  onOpen,
}: {
  scope: ProjectScope;
  filters: TaskFilters;
  people: Assignee[];
  onOpen: (button: HTMLButtonElement, id: string) => void;
}) {
  const [cursors, setCursors] = useState<(string | null)[]>([null]);
  const page = useQuery(taskListOptions(scope, filters, cursors.at(-1) ?? null));
  const pagination = useRef<HTMLElement>(null);
  const assigneeNames = new Map(people.map(({ id, fullName }) => [id, fullName]));
  const tasks = page.data?.items ?? [];
  const filtered = filters.q || filters.status || filters.priority || filters.assigned_to;

  function go(next: (string | null)[]) {
    setCursors(next);
    pagination.current?.focus();
  }

  return (
    <>
      {page.isPending ? (
        <LoadingState label="Loading tasks…" />
      ) : page.isError ? (
        <div className="directory-footer">
          <p role="alert">Could not load tasks.</p>
          <Button variant="secondary" onClick={() => void page.refetch()}>
            Try again
          </Button>
        </div>
      ) : tasks.length ? (
        <div
          className="task-table-scroll"
          tabIndex={0}
          role="region"
          aria-label="Scrollable project tasks"
        >
          <table className="task-table">
            <caption className="sr-only">Tasks in {scope.project.name}</caption>
            <thead>
              <tr>
                <th scope="col">Task</th>
                <th scope="col">Status</th>
                <th scope="col">Priority</th>
                <th scope="col">Assignee</th>
                <th scope="col">Due</th>
              </tr>
            </thead>
            <tbody>
              {tasks.map((task) => (
                <tr key={task.id}>
                  <th scope="row">
                    <button
                      className="task-title-link"
                      onClick={(event) => onOpen(event.currentTarget, task.id)}
                    >
                      {task.title}
                    </button>
                  </th>
                  <td>
                    <TaskStatusBadge status={task.status} />
                  </td>
                  <td>{priorityLabels[task.priority]}</td>
                  <td>{taskAssigneeLabel(task, assigneeNames)}</td>
                  <td>{task.due_at ? <ProjectTime value={task.due_at} /> : "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <StateCard
          icon={ListChecks}
          title={
            filtered
              ? "No matching tasks"
              : cursors.length > 1
                ? "No tasks on this page"
                : "No tasks yet"
          }
          description={
            filtered
              ? "Try changing the search or filters."
              : "Tasks will appear here after they are added to the project."
          }
        />
      )}
      {(cursors.length > 1 || page.data?.next) && (
        <nav
          className="task-pagination"
          aria-label="Task pagination"
          ref={pagination}
          tabIndex={-1}
        >
          <Button
            variant="secondary"
            disabled={cursors.length === 1}
            onClick={() => go(cursors.slice(0, -1))}
          >
            <ArrowLeft size={15} aria-hidden="true" /> Previous
          </Button>
          <span role="status">Page {cursors.length}</span>
          <Button
            variant="secondary"
            disabled={!page.data?.next || page.isError}
            onClick={() => {
              if (page.data?.next) go([...cursors, page.data.next]);
            }}
          >
            Next <ArrowRight size={15} aria-hidden="true" />
          </Button>
        </nav>
      )}
    </>
  );
}

function taskAssigneeLabel(task: Task, names: Map<string, string>) {
  return task.assigned_to ? (names.get(task.assigned_to) ?? "Assigned") : "Unassigned";
}
