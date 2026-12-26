import { infiniteQueryOptions, QueryCache, QueryClient, queryOptions } from "@tanstack/react-query";
import {
  ApiError,
  readProject,
  readProjects,
  readSession,
  readWorkspace,
  readWorkspaces,
} from "./api";

export const sessionKey = ["session"] as const;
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
          client.setQueryData(sessionKey, null);
          client.removeQueries({ queryKey: [scopePrefix] });
        }
      },
    }),
  });
  return client;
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
  queryFn: ({ signal }) => readSession(signal),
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
  return queryOptions({
    queryKey: [scopePrefix, actor, "workspace", workspaceId],
    queryFn: ({ signal }) => readWorkspace(workspaceId, signal),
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

export function projectOptions(actor: string, workspaceId: string, projectId: string) {
  return queryOptions({
    queryKey: [scopePrefix, actor, "workspace", workspaceId, "projects", projectId],
    queryFn: ({ signal }) => readProject(workspaceId, projectId, signal),
  });
}
