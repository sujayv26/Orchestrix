import { infiniteQueryOptions, QueryCache, QueryClient, queryOptions } from "@tanstack/react-query";
import {
  ApiError,
  readMembers,
  readProject,
  readProjects,
  readSession,
  readWorkspace,
  readWorkspaces,
  type Session,
} from "./api";

export const sessionKey = ["session"] as const;
const expiredKey = ["session-expired"] as const;
const scopePrefix = "authorized";

export function createQueryClient() {
  const client: QueryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false, staleTime: 0, gcTime: 60_000 },
    },
    queryCache: new QueryCache({
      onError(error, query) {
        if (
          query.queryKey[0] === scopePrefix &&
          error instanceof ApiError &&
          error.status === 401
        ) {
          if (client.getQueryData<Session>(sessionKey)?.id === query.queryKey[1]) {
            endSession(client, true);
          }
        }
      },
    }),
  });
  return client;
}

export function endSession(client: QueryClient, expired: boolean) {
  void client.cancelQueries({ queryKey: sessionKey });
  clearOtherScopes(client, null, null);
  client.setQueryData(expiredKey, expired);
  client.setQueryData(sessionKey, null);
}

export function startSession(client: QueryClient, actor: Session) {
  void client.cancelQueries({ queryKey: sessionKey });
  clearOtherScopes(client, null, null);
  client.setQueryData(expiredKey, false);
  client.setQueryData(sessionKey, actor);
}

export function sessionExpired(client: QueryClient) {
  return client.getQueryData(expiredKey) === true;
}

export function clearOtherScopes(
  client: QueryClient,
  actorId: string | null,
  workspaceId: string | null,
) {
  client.removeQueries({
    predicate: ({ queryKey }) =>
      queryKey[0] === scopePrefix &&
      (queryKey[1] !== actorId || (queryKey[2] === "workspace" && queryKey[3] !== workspaceId)),
  });
}

export const sessionOptions = queryOptions({
  queryKey: sessionKey,
  queryFn: async ({ signal, client }) => {
    const actor = await readSession(signal);
    const previous = client.getQueryData<Session | null>(sessionKey);
    if (previous && !actor) client.setQueryData(expiredKey, true);
    if (previous?.id !== actor?.id) clearOtherScopes(client, null, null);
    return actor;
  },
  refetchOnWindowFocus: "always",
  refetchOnReconnect: "always",
});

export function workspacesOptions(actor: string) {
  return infiniteQueryOptions({
    queryKey: [scopePrefix, actor, "workspaces"],
    queryFn: ({ signal, pageParam }) => readWorkspaces(pageParam, signal),
    initialPageParam: null as string | null,
    getNextPageParam: (last) => last.next ?? undefined,
  });
}

export function workspaceOptions(actor: string, workspaceId: string) {
  const queryKey = [scopePrefix, actor, "workspace", workspaceId] as const;
  return queryOptions({
    queryKey,
    queryFn: async ({ signal, client }) => {
      try {
        const workspace = await readWorkspace(workspaceId, signal);
        if (!workspace.isAdmin) client.removeQueries({ queryKey: [...queryKey, "members"] });
        if (workspace.role !== "manager") {
          client.removeQueries({
            queryKey: [...queryKey, "projects"],
            predicate: (query) => {
              const resource = query.queryKey[queryKey.length + 2];
              return (
                resource === "recent-activity" ||
                (workspace.role === "viewer" &&
                  (resource === "pending-proposals" || resource === "eligible-assignees"))
              );
            },
          });
        }
        return workspace;
      } catch (error) {
        if (error instanceof ApiError && (error.status === 403 || error.status === 404)) {
          client.removeQueries({
            queryKey,
            predicate: (query) => query.queryKey.length > queryKey.length,
          });
        }
        throw error;
      }
    },
  });
}

export function membersOptions(actor: string, workspaceId: string) {
  return infiniteQueryOptions({
    queryKey: [...workspaceOptions(actor, workspaceId).queryKey, "members"],
    queryFn: ({ signal, pageParam }) => readMembers(workspaceId, pageParam, signal),
    initialPageParam: null as string | null,
    getNextPageParam: (last) => last.next ?? undefined,
  });
}

export function projectsOptions(actor: string, workspaceId: string) {
  return infiniteQueryOptions({
    queryKey: [scopePrefix, actor, "workspace", workspaceId, "projects"],
    queryFn: ({ signal, pageParam }) => readProjects(workspaceId, pageParam, signal),
    initialPageParam: null as string | null,
    getNextPageParam: (last) => last.next ?? undefined,
  });
}

export function projectOptions(
  actor: string,
  workspaceId: string,
  projectId: string,
  includeArchived = false,
) {
  const key = [scopePrefix, actor, "workspace", workspaceId, "projects", projectId] as const;
  return queryOptions({
    queryKey: includeArchived ? [...key, "including-archived"] : key,
    queryFn: ({ signal }) => readProject(workspaceId, projectId, signal, includeArchived),
  });
}
