import {
  apiRead,
  apiWrite,
  decodeEmpty,
  description,
  enumValue,
  id,
  invalid,
  list,
  name,
  object,
  planVersion,
  timestamp,
  type Page,
} from "./api";

export const taskStatuses = ["todo", "in_progress", "blocked", "completed", "cancelled"] as const;
export const taskPriorities = ["low", "medium", "high", "critical"] as const;
export const taskSorts = ["-created_at", "created_at", "title", "-title"] as const;
export type TaskStatus = (typeof taskStatuses)[number];
export type TaskPriority = (typeof taskPriorities)[number];

export const statusLabels: Record<TaskStatus, string> = {
  todo: "To do",
  in_progress: "In progress",
  blocked: "Blocked",
  completed: "Completed",
  cancelled: "Cancelled",
};

export const priorityLabels: Record<TaskPriority, string> = {
  low: "Low",
  medium: "Medium",
  high: "High",
  critical: "Critical",
};

export interface TaskFields {
  title: string;
  description: string | null;
  status: TaskStatus;
  priority: TaskPriority;
  assigned_to: string | null;
  start_at: string | null;
  due_at: string | null;
  duration_minutes: number | null;
}

export interface Task extends TaskFields {
  id: string;
  created_at: string;
  updated_at: string;
  completed_at: string | null;
}

export interface TaskFilters {
  q: string;
  status: TaskStatus | "";
  priority: TaskPriority | "";
  assigned_to: string;
  sort: (typeof taskSorts)[number];
}

export const defaultTaskFilters: TaskFilters = {
  q: "",
  status: "",
  priority: "",
  assigned_to: "",
  sort: "-created_at",
};

export interface Assignee {
  id: string;
  fullName: string;
}

export type TaskCounts = Record<TaskStatus, number> & { total_active_tasks: number };

export function count(value: unknown) {
  if (typeof value !== "number" || !Number.isSafeInteger(value) || value < 0) return invalid();
  return value;
}

function nullableDate(value: unknown) {
  return value === null ? null : timestamp(value);
}

export function projectEndpoint(projectId: string, child: string) {
  return "/projects/" + id(projectId) + "/" + child;
}

function decodeTask(value: unknown, workspaceId: string, projectId: string): Task {
  const response = object(value);
  if (response.workspace_id !== workspaceId || response.project_id !== projectId) return invalid();
  return {
    id: id(response.id),
    title: name(response.title),
    description: description(response.description),
    status: enumValue(response.status, taskStatuses),
    priority: enumValue(response.priority, taskPriorities),
    assigned_to: response.assigned_to === null ? null : id(response.assigned_to),
    start_at: nullableDate(response.start_at),
    due_at: nullableDate(response.due_at),
    duration_minutes: response.duration_minutes === null ? null : count(response.duration_minutes),
    created_at: timestamp(response.created_at),
    updated_at: timestamp(response.updated_at),
    completed_at: nullableDate(response.completed_at),
  };
}

function decodeTaskResult(value: unknown, workspaceId: string, projectId: string, taskId?: string) {
  const response = object(value);
  const task = decodeTask(response.data, workspaceId, projectId);
  if (taskId && task.id !== taskId) return invalid();
  return { task, version: planVersion(object(response.meta).project_version) };
}

export function decodePage<T>(value: unknown, decode: (value: unknown) => T): Page<T> {
  const response = object(value);
  const next = object(response.meta).next_cursor;
  if (next !== null && (typeof next !== "string" || !next)) return invalid();
  return { items: list(response.data, decode), next };
}

export function readTasks(
  workspaceId: string,
  projectId: string,
  filters: TaskFilters,
  cursor: string | null,
  limit: number,
  signal: AbortSignal,
) {
  const params = new URLSearchParams({ limit: String(limit) });
  for (const [key, value] of Object.entries(filters)) {
    if (value) params.set(key, value);
  }
  if (cursor) params.set("cursor", cursor);
  return apiRead(
    projectEndpoint(projectId, "tasks") + "?" + params,
    (value) => decodePage(value, (item) => decodeTask(item, workspaceId, projectId)),
    signal,
  );
}

export function readTask(
  workspaceId: string,
  projectId: string,
  taskId: string,
  signal?: AbortSignal,
) {
  return apiRead(
    projectEndpoint(projectId, "tasks/" + id(taskId)),
    (value) => decodeTaskResult(value, workspaceId, projectId, taskId),
    signal,
  );
}

export function saveTask(
  workspaceId: string,
  projectId: string,
  version: number,
  fields: Partial<TaskFields>,
  taskId?: string,
) {
  return apiWrite(
    projectEndpoint(projectId, taskId ? "tasks/" + id(taskId) : "tasks"),
    taskId ? "PATCH" : "POST",
    (value) => decodeTaskResult(value, workspaceId, projectId, taskId),
    fields,
    { "X-Expected-Project-Version": String(version) },
  );
}

export function archiveTask(projectId: string, taskId: string, version: number) {
  return apiWrite(
    projectEndpoint(projectId, "tasks/" + id(taskId)),
    "DELETE",
    decodeEmpty,
    undefined,
    { "X-Expected-Project-Version": String(version) },
  );
}

export function readAssignees(projectId: string, after: string | null, signal: AbortSignal) {
  const limit = 100;
  const params = new URLSearchParams({ limit: String(limit) });
  if (after) params.set("after", id(after));
  return apiRead(
    projectEndpoint(projectId, "eligible-assignees") + "?" + params,
    (value): Page<Assignee> => {
      const items = list(value, (item) => {
        const entry = object(item);
        return { id: id(entry.user_id), fullName: name(entry.full_name) };
      });
      return { items, next: items.length === limit ? (items.at(-1)?.id ?? null) : null };
    },
    signal,
  );
}

export function readDashboard(projectId: string, signal: AbortSignal) {
  return apiRead(
    projectEndpoint(projectId, "dashboard"),
    (value): TaskCounts => {
      const data = object(object(value).data);
      return {
        total_active_tasks: count(data.total_active_tasks),
        todo: count(data.todo),
        in_progress: count(data.in_progress),
        blocked: count(data.blocked),
        completed: count(data.completed),
        cancelled: count(data.cancelled),
      };
    },
    signal,
  );
}

export function readPendingProposals(projectId: string, signal: AbortSignal) {
  return apiRead(
    projectEndpoint(projectId, "proposals?state=in_review&limit=3"),
    (value) =>
      decodePage(value, (item) => {
        const entry = object(item);
        if (entry.project_id !== projectId || entry.state !== "in_review") return invalid();
        return {
          id: id(entry.id),
          title: name(entry.title),
          updatedAt: timestamp(entry.updated_at),
        };
      }),
    signal,
  );
}

export function readRecentActivity(projectId: string, signal: AbortSignal) {
  return apiRead(
    projectEndpoint(projectId, "audit?limit=4"),
    (value) =>
      decodePage(value, (item) => {
        const entry = object(item);
        if (entry.project_id !== projectId) return invalid();
        const before = entry.before === null ? {} : object(entry.before);
        const after = entry.after === null ? {} : object(entry.after);
        const title = [after.title, after.name, before.title, before.name].find(
          (value) => typeof value === "string",
        );
        return {
          id: id(entry.id),
          action: name(entry.action),
          title: typeof title === "string" ? title : null,
          createdAt: timestamp(entry.created_at),
        };
      }),
    signal,
  );
}
