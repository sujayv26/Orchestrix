import { infiniteQueryOptions, queryOptions, type QueryClient } from "@tanstack/react-query";
import { isResourceId, type Project, type Role } from "./api";
import {
  defaultTaskFilters,
  readAssignees,
  readDashboard,
  readPendingProposals,
  readRecentActivity,
  readTask,
  readTasks,
  taskPriorities,
  taskSorts,
  taskStatuses,
  type TaskFilters,
} from "./project-api";
import { projectOptions, projectsOptions } from "./queries";

export interface ProjectScope {
  actorId: string;
  project: Project;
  role: Role;
}

export function canWriteTasks(role: Role) {
  return role === "manager" || role === "contributor";
}

export function projectKey({ actorId, project }: ProjectScope) {
  return projectOptions(actorId, project.workspaceId, project.id).queryKey;
}

export function dashboardOptions(scope: ProjectScope) {
  return queryOptions({
    queryKey: [...projectKey(scope), "dashboard"],
    queryFn: ({ signal }) => readDashboard(scope.project.id, signal),
  });
}

export function taskListOptions(
  scope: ProjectScope,
  filters = defaultTaskFilters,
  cursor: string | null = null,
  limit = 12,
) {
  const { project } = scope;
  return queryOptions({
    queryKey: [...projectKey(scope), "task-list", filters, cursor, limit],
    queryFn: ({ signal }) =>
      readTasks(project.workspaceId, project.id, filters, cursor, limit, signal),
  });
}

export function taskOptions(scope: ProjectScope, taskId: string) {
  const { project } = scope;
  return queryOptions({
    queryKey: [...projectKey(scope), "task", taskId],
    queryFn: ({ signal }) => readTask(project.workspaceId, project.id, taskId, signal),
  });
}

export function assigneesOptions(scope: ProjectScope) {
  return infiniteQueryOptions({
    queryKey: [...projectKey(scope), "eligible-assignees"],
    queryFn: ({ signal, pageParam }) => readAssignees(scope.project.id, pageParam, signal),
    initialPageParam: null as string | null,
    getNextPageParam: (last) => last.next ?? undefined,
    enabled: canWriteTasks(scope.role),
  });
}

export function pendingProposalsOptions(scope: ProjectScope) {
  return queryOptions({
    queryKey: [...projectKey(scope), "pending-proposals"],
    queryFn: ({ signal }) => readPendingProposals(scope.project.id, signal),
    enabled: canWriteTasks(scope.role),
  });
}

export function recentActivityOptions(scope: ProjectScope) {
  return queryOptions({
    queryKey: [...projectKey(scope), "recent-activity"],
    queryFn: ({ signal }) => readRecentActivity(scope.project.id, signal),
    enabled: scope.role === "manager",
  });
}

export function refreshProjectData(client: QueryClient, scope: ProjectScope) {
  return Promise.all([
    client.invalidateQueries({ queryKey: projectKey(scope) }),
    client.invalidateQueries({
      queryKey: projectsOptions(scope.actorId, scope.project.workspaceId).queryKey,
      exact: true,
    }),
  ]);
}

export function readTaskFilters(params: URLSearchParams, allowed: boolean): TaskFilters {
  const status = params.get("status") ?? "";
  const priority = params.get("priority") ?? "";
  const assigned = params.get("assigned_to") ?? "";
  const sort = params.get("sort") ?? "";
  return {
    q: (params.get("q") ?? "").trim().slice(0, 100),
    status: supportedStatus(status),
    priority: supportedPriority(priority),
    assigned_to: allowed && isResourceId(assigned) ? assigned : "",
    sort: taskSorts.find((value) => value === sort) ?? "-created_at",
  };
}

function supportedStatus(status: string) {
  return taskStatuses.find((value) => value === status) ?? "";
}

function supportedPriority(priority: string) {
  return taskPriorities.find((value) => value === priority) ?? "";
}
