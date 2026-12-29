import {
  apiRead,
  apiWrite,
  decodeEmpty,
  enumValue,
  id,
  invalid,
  list,
  name,
  object,
  timestamp,
} from "./api";
import { count, decodePage, projectEndpoint } from "./project-api";

export const retrievalModes = ["keyword", "semantic", "hybrid"] as const;
export type RetrievalMode = (typeof retrievalModes)[number];
export const keywordCapabilities = { modes: ["keyword"] as RetrievalMode[], indexing: false };

export interface EvidenceVersion {
  id: string;
  number: number;
  createdAt: string;
}

export interface EvidenceDocument {
  id: string;
  title: string;
  updatedAt: string;
  current: EvidenceVersion;
}

export function decodeGitHubSource(raw: unknown) {
  const data = object(raw);
  const repository = name(data.repository);
  const number = name(data.number);
  const url = "https://github.com/" + repository + "/issues/" + number;
  if (
    !/^[a-zA-Z0-9][a-zA-Z0-9-]{0,38}\/[a-zA-Z0-9_.-]{1,100}$/.test(repository) ||
    [".", ".."].includes(repository.split("/")[1] ?? "") ||
    !/^[1-9]\d{0,18}$/.test(number) ||
    data.source_url !== url
  )
    return invalid();
  return {
    url,
    repository,
    number,
    title: name(data.title),
    state: enumValue(data.state, ["open", "closed"] as const),
    updated: timestamp(data.updated_at),
  };
}
export type GitHubSource = ReturnType<typeof decodeGitHubSource>;
export type SourceFilter = "manual_note" | "github_issue" | "";

export interface EvidenceReference {
  github?: GitHubSource;
  documentId: string;
  versionId: string;
  title: string;
  version: number;
  start: number | null;
  end: number | null;
}

export interface EvidenceHit extends EvidenceReference {
  excerpt: string | null;
}

function notePath(projectId: string, documentId?: string) {
  return projectEndpoint(projectId, "documents" + (documentId ? "/" + id(documentId) : ""));
}

function evidenceVersion(raw: unknown, projectId: string, documentId: string): EvidenceVersion {
  const row = object(raw);
  if (row.project_id !== projectId || row.document_id !== documentId) return invalid();
  const number = count(row.version);
  if (!number) return invalid();
  return { id: id(row.id), number, createdAt: timestamp(row.created_at) };
}

function document(raw: unknown, projectId: string): EvidenceDocument {
  const row = object(raw);
  const documentId = id(row.id);
  if (row.project_id !== projectId || row.archived_at !== null || row.source_type !== "manual_note")
    return invalid();
  return {
    id: documentId,
    title: name(row.title),
    updatedAt: timestamp(row.updated_at),
    current: evidenceVersion(row.current, projectId, documentId),
  };
}

function pageParams(cursor: string | null) {
  const query = new URLSearchParams({ limit: "15" });
  if (cursor) query.set("cursor", cursor);
  return "?" + query;
}

export function decodeEvidenceReference(raw: unknown, projectId: string): EvidenceReference {
  const row = object(raw);
  if (row.project_id !== projectId) return invalid();
  const start = row.excerpt_start === null ? null : count(row.excerpt_start);
  const end = row.excerpt_end === null ? null : count(row.excerpt_end);
  if ((start === null) !== (end === null) || (start !== null && end !== null && end <= start))
    return invalid();
  return {
    ...(row.source_type === "github_issue" ? { github: decodeGitHubSource(row.github) } : {}),
    documentId: id(row.document_id),
    versionId: id(row.document_version_id),
    title: name(row.document_title),
    version: count(row.version),
    start,
    end,
  };
}

export function readEvidenceCapabilities(projectId: string, signal: AbortSignal) {
  return apiRead(
    projectEndpoint(projectId, "evidence/capabilities"),
    (raw) => {
      const data = object(object(raw).data);
      if (typeof data.indexing !== "boolean") return invalid();
      return {
        modes: list(data.modes, (mode) => enumValue(mode, retrievalModes)),
        indexing: data.indexing,
      };
    },
    signal,
  );
}

export function readDocuments(projectId: string, cursor: string | null, signal: AbortSignal) {
  return apiRead(
    notePath(projectId) + pageParams(cursor),
    (raw) => decodePage(raw, (row) => document(row, projectId)),
    signal,
  );
}

export function readDocument(projectId: string, documentId: string, signal: AbortSignal) {
  return apiRead(
    notePath(projectId, documentId),
    (raw) => {
      const note = document(object(raw).data, projectId);
      return note.id === documentId ? note : invalid();
    },
    signal,
  );
}

export function readVersions(
  projectId: string,
  documentId: string,
  cursor: string | null,
  signal: AbortSignal,
) {
  return apiRead(
    notePath(projectId, documentId) + "/versions" + pageParams(cursor),
    (raw) => decodePage(raw, (row) => evidenceVersion(row, projectId, documentId)),
    signal,
  );
}

export function readEvidenceOriginal(
  projectId: string,
  documentId: string,
  versionId: string,
  signal: AbortSignal,
) {
  return apiRead(
    notePath(projectId, documentId) + "/versions/" + id(versionId),
    (raw) => {
      const row = object(object(raw).data);
      const version = evidenceVersion(row, projectId, documentId);
      if (version.id !== versionId || typeof row.content !== "string") return invalid();
      return {
        ...version,
        content: row.content,
        github: row.github ? decodeGitHubSource(row.github) : null,
      };
    },
    signal,
  );
}

export function searchEvidence(
  projectId: string,
  q: string,
  mode: RetrievalMode,
  source: SourceFilter = "",
) {
  return apiWrite(
    projectEndpoint(projectId, "evidence/search"),
    "POST",
    (raw, headers) => ({
      mode: enumValue(headers.get("X-Evidence-Retrieval"), retrievalModes),
      hits: list(object(raw).data, (item): EvidenceHit => {
        const excerpt = object(item).excerpt;
        if (excerpt !== null && typeof excerpt !== "string") return invalid();
        return { ...decodeEvidenceReference(item, projectId), excerpt };
      }),
    }),
    { q, mode, ...(source ? { source_type: source } : {}) },
  );
}

export function saveDocument(projectId: string, title: string, content: string) {
  return apiWrite(notePath(projectId), "POST", (raw) => document(object(raw).data, projectId), {
    title,
    content,
  });
}

export function appendEvidence(
  projectId: string,
  documentId: string,
  content: string,
  expected: number,
) {
  return apiWrite(
    notePath(projectId, documentId) + "/versions",
    "POST",
    (raw) => evidenceVersion(object(raw).data, projectId, documentId),
    { content, expected_version: expected },
  );
}

export function archiveEvidence(projectId: string, documentId: string) {
  return apiWrite(notePath(projectId, documentId), "DELETE", decodeEmpty);
}

export function indexEvidence(projectId: string, documentId: string, versionId: string) {
  return apiWrite(
    notePath(projectId, documentId) + "/versions/" + id(versionId) + "/embeddings",
    "POST",
    (raw) => {
      const data = object(object(raw).data);
      if (data.document_version_id !== versionId || typeof data.created !== "boolean")
        return invalid();
      return data.created;
    },
  );
}

export function splitExcerpt(content: string, start: number, end: number) {
  const points = Array.from(content);
  if (
    !Number.isSafeInteger(start) ||
    !Number.isSafeInteger(end) ||
    start < 0 ||
    end <= start ||
    end > points.length
  )
    return null;
  return {
    before: points.slice(0, start).join(""),
    match: points.slice(start, end).join(""),
    after: points.slice(end).join(""),
  };
}

export function evidenceParams(reference: EvidenceReference) {
  const params = new URLSearchParams({
    document: reference.documentId,
    version: reference.versionId,
  });
  if (reference.github) params.set("source", "github_issue");
  if (reference.start !== null && reference.end !== null) {
    params.set("start", String(reference.start));
    params.set("end", String(reference.end));
  }
  return params;
}
