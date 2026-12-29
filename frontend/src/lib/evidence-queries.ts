import { infiniteQueryOptions, queryOptions, useQuery } from "@tanstack/react-query";
import {
  keywordCapabilities,
  readDocument,
  readDocuments,
  readEvidenceCapabilities,
  readEvidenceOriginal,
  readVersions,
} from "./evidence-api";
import { projectKey, type ProjectScope } from "./project-queries";

export function evidenceKey(scope: ProjectScope) {
  return [...projectKey(scope), "evidence"] as const;
}

export function documentsOptions(scope: ProjectScope) {
  return infiniteQueryOptions({
    queryKey: [...evidenceKey(scope), "documents"],
    queryFn: ({ pageParam, signal }) => readDocuments(scope.project.id, pageParam, signal),
    initialPageParam: null as string | null,
    getNextPageParam: (last) => last.next ?? undefined,
  });
}

export function documentOptions(scope: ProjectScope, document: string) {
  return queryOptions({
    queryKey: [...evidenceKey(scope), "document", document],
    queryFn: ({ signal }) => readDocument(scope.project.id, document, signal),
  });
}

export function versionsOptions(scope: ProjectScope, document: string) {
  return infiniteQueryOptions({
    queryKey: [...documentOptions(scope, document).queryKey, "history"],
    queryFn: ({ pageParam, signal }) => readVersions(scope.project.id, document, pageParam, signal),
    initialPageParam: null as string | null,
    getNextPageParam: (last) => last.next ?? undefined,
  });
}

export function originalOptions(scope: ProjectScope, document: string, version: string) {
  return queryOptions({
    queryKey: [...documentOptions(scope, document).queryKey, version],
    gcTime: 0,
    staleTime: 0,
    refetchOnMount: "always",
    queryFn: ({ signal }) => readEvidenceOriginal(scope.project.id, document, version, signal),
  });
}

export function useEvidenceCapabilities(scope: ProjectScope) {
  const query = useQuery({
    queryKey: [...evidenceKey(scope), "capabilities"],
    queryFn: ({ signal }) => readEvidenceCapabilities(scope.project.id, signal),
  });
  return query.isSuccess ? query.data : keywordCapabilities;
}
