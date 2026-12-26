const apiPrefix = "/api/v1";
const uuidPattern = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export interface Session {
  id: string;
  fullName: string;
}

export type Role = "manager" | "contributor" | "viewer";

export interface Workspace {
  id: string;
  name: string;
  description: string | null;
  role: Role;
  isAdmin: boolean;
}

export interface Project {
  id: string;
  workspaceId: string;
  name: string;
  description: string | null;
  version: number | null;
}

export interface Page<T> {
  items: T[];
  next: string | null;
}

export class ApiError extends Error {
  constructor(
    readonly kind: "http" | "network" | "contract",
    readonly status?: number,
  ) {
    super(kind === "http" ? "The API rejected the request." : "The API read did not complete.");
    this.name = "ApiError";
  }
}

export function isResourceId(value: unknown): value is string {
  return typeof value === "string" && uuidPattern.test(value);
}

function invalid(): never {
  throw new ApiError("contract");
}

function object(value: unknown): Record<string, unknown> {
  if (typeof value !== "object" || value === null || Array.isArray(value)) return invalid();
  return value as Record<string, unknown>;
}

function name(value: unknown): string {
  if (typeof value !== "string" || !value.trim()) return invalid();
  return value;
}

function description(value: unknown): string | null {
  if (value === null || typeof value === "string") return value;
  return invalid();
}

function id(value: unknown): string {
  return isResourceId(value) ? value : invalid();
}

function list<T>(value: unknown, decode: (item: unknown) => T): T[] {
  if (!Array.isArray(value)) return invalid();
  return value.map(decode);
}

function decodeSession(value: unknown): Session {
  const response = object(value);
  return { id: id(response.id), fullName: name(response.full_name) };
}

function decodeWorkspace(value: unknown): Workspace {
  const response = object(value);
  const { role, is_workspace_admin: isAdmin } = response;
  if (
    (role !== "manager" && role !== "contributor" && role !== "viewer") ||
    typeof isAdmin !== "boolean"
  ) {
    return invalid();
  }
  return {
    id: id(response.id),
    name: name(response.name),
    description: description(response.description),
    role,
    isAdmin,
  };
}

function decodeProject(value: unknown, workspaceId: string): Project {
  const response = object(value);
  if (
    response.workspace_id !== workspaceId ||
    typeof response.version !== "number" ||
    !Number.isInteger(response.version) ||
    response.version < 1
  ) {
    return invalid();
  }
  return {
    id: id(response.id),
    workspaceId,
    name: name(response.name),
    description: description(response.description),
    // JSON integers beyond the safe range cannot be displayed as an exact plan version.
    version: Number.isSafeInteger(response.version) ? response.version : null,
  };
}

async function read<T>(
  path: string,
  decode: (value: unknown) => T,
  signal: AbortSignal,
): Promise<T> {
  let response: Response;
  try {
    response = await fetch(apiPrefix + path, {
      credentials: "same-origin",
      cache: "no-store",
      redirect: "error",
      headers: { Accept: "application/json" },
      signal,
    });
  } catch (error) {
    if (signal.aborted) throw error;
    throw new ApiError("network");
  }
  if (!response.ok) throw new ApiError("http", response.status);
  if (!response.headers.get("content-type")?.includes("application/json")) return invalid();

  let value: unknown;
  try {
    value = await response.json();
  } catch (error) {
    if (signal.aborted) throw error;
    return invalid();
  }
  return decode(value);
}

export async function readSession(signal: AbortSignal) {
  try {
    return await read("/auth/me", decodeSession, signal);
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) return null;
    throw error;
  }
}

const pageLimit = 50;

export function readWorkspaces(after: string | null, signal: AbortSignal) {
  const params = new URLSearchParams({ limit: String(pageLimit) });
  if (after) params.set("after", id(after));
  return read(
    "/workspaces?" + params,
    (value): Page<Workspace> => {
      const items = list(value, decodeWorkspace);
      return { items, next: items.length === pageLimit ? (items.at(-1)?.id ?? null) : null };
    },
    signal,
  );
}

export function readWorkspace(workspaceId: string, signal: AbortSignal) {
  return read(
    "/workspaces/" + id(workspaceId),
    (value) => {
      const workspace = decodeWorkspace(value);
      return workspace.id === workspaceId ? workspace : invalid();
    },
    signal,
  );
}

export function readProjects(workspaceId: string, cursor: string | null, signal: AbortSignal) {
  const params = new URLSearchParams({ limit: String(pageLimit) });
  if (cursor) params.set("cursor", cursor);
  return read(
    "/workspaces/" + id(workspaceId) + "/projects?" + params,
    (value): Page<Project> => {
      const response = object(value);
      const next = object(response.meta).next_cursor;
      if (next !== null && (typeof next !== "string" || !next)) return invalid();
      return { items: list(response.data, (item) => decodeProject(item, workspaceId)), next };
    },
    signal,
  );
}

export function readProject(workspaceId: string, projectId: string, signal: AbortSignal) {
  return read(
    "/projects/" + id(projectId),
    (value) => {
      const project = decodeProject(object(value).data, workspaceId);
      return project.id === projectId ? project : invalid();
    },
    signal,
  );
}
