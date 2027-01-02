import { execution, type Execution } from "./workflow";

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
  status: ProjectStatus;
  updatedAt: string;
}

const projectStatuses = ["planned", "active", "on_hold", "completed", "archived"] as const;
export type ProjectStatus = (typeof projectStatuses)[number];

export interface Page<T> {
  items: T[];
  next: string | null;
}

export class ApiError extends Error {
  constructor(
    readonly kind: "http" | "network" | "contract",
    readonly status?: number,
    readonly code?: string,
    readonly details?: Record<string, unknown>,
    readonly workflow?: Execution,
  ) {
    super(kind === "http" ? "The API rejected the request." : "The API request did not complete.");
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
  if (response.workspace_id !== workspaceId) return invalid();
  return {
    id: id(response.id),
    workspaceId,
    name: name(response.name),
    description: description(response.description),
    version: planVersion(response.version),
    status: enumValue(response.status, projectStatuses),
    updatedAt: timestamp(response.updated_at),
  };
}

function planVersion(value: unknown) {
  if (typeof value !== "number" || !Number.isInteger(value) || value < 1) return invalid();
  // An integer outside the safe range cannot be used as an exact write precondition.
  return Number.isSafeInteger(value) ? value : null;
}

function enumValue<T extends string>(value: unknown, options: readonly T[]): T {
  const match = options.find((option) => option === value);
  return match ?? invalid();
}

function timestamp(value: unknown) {
  if (typeof value !== "string" || !Number.isFinite(Date.parse(value))) return invalid();
  return value;
}

async function read<T>(
  path: string,
  decode: (value: unknown, headers: Headers) => T,
  signal?: AbortSignal,
  init?: RequestInit,
): Promise<T> {
  let response: Response;
  try {
    response = await fetch(apiPrefix + path, {
      credentials: "same-origin",
      cache: "no-store",
      redirect: "error",
      headers: { Accept: "application/json", ...init?.headers },
      ...(signal ? { signal } : {}),
      ...init,
    });
  } catch (error) {
    if (signal?.aborted) throw error;
    throw new ApiError("network");
  }
  if (!response.ok) {
    const body = (await response.json().catch(() => null)) as {
      error?: { code?: unknown; details?: unknown };
    } | null;
    const code = body?.error?.code;
    const details = body?.error?.details;
    throw new ApiError(
      "http",
      response.status,
      typeof code === "string" ? code : undefined,
      details && typeof details === "object" && !Array.isArray(details)
        ? (details as Record<string, unknown>)
        : undefined,
      execution(response.headers),
    );
  }
  if (response.status === 204) return decode(undefined, response.headers);
  if (!response.headers.get("content-type")?.includes("application/json")) return invalid();

  let value: unknown;
  try {
    value = await response.json();
  } catch (error) {
    if (signal?.aborted) throw error;
    return invalid();
  }
  return decode(value, response.headers);
}

type WriteMethod = "POST" | "PATCH" | "PUT" | "DELETE";

// A CSRF read replaces the cookie. Keep each read and its write together in this tab.
let writes = Promise.resolve();

function write<T>(
  path: string,
  method: WriteMethod,
  decode: (value: unknown, headers: Headers) => T,
  body?: object,
  extraHeaders?: Record<string, string>,
): Promise<T> {
  const result = writes.then(async () => {
    const token = await read("/auth/csrf", (value) => name(object(value).csrf_token));
    return read(path, decode, undefined, {
      method,
      headers: {
        Accept: "application/json",
        "X-CSRF-Token": token,
        ...(body ? { "Content-Type": "application/json" } : {}),
        ...extraHeaders,
      },
      ...(body ? { body: JSON.stringify(body) } : {}),
    });
  });
  writes = result.then(
    () => undefined,
    () => undefined,
  );
  return result;
}

function decodeEmpty(value: unknown) {
  if (value !== undefined) return invalid();
}

export function accountOptions(signal: AbortSignal) {
  return read(
    "/auth/options",
    (value) => {
      const { register, reset, google } = object(value);
      if (typeof register !== "boolean" || typeof reset !== "boolean") return invalid();
      if (google !== undefined && typeof google !== "boolean") return invalid();
      return { register, reset, google: Boolean(google) };
    },
    signal,
  );
}

export function requestCode(email: string, purpose: "register" | "reset") {
  return write("/auth/email-code", "POST", decodeEmpty, { email, purpose });
}
export function finishAccount(email: string, code: string, password: string, fullName?: string) {
  return fullName === undefined
    ? write("/auth/reset-password", "POST", decodeEmpty, { email, code, password })
    : write("/auth/register", "POST", decodeEmpty, { email, code, password, full_name: fullName });
}

export function createProject(workspaceId: string, projectName: string, sample: boolean) {
  return write(
    "/workspaces/" + id(workspaceId) + "/projects",
    "POST",
    (value) => decodeProject(object(value).data, workspaceId),
    { name: projectName, sample },
  );
}

export function signIn(email: string, password: string) {
  return write("/auth/login", "POST", decodeSession, { email, password });
}

export function signOut() {
  return write("/auth/logout", "POST", decodeEmpty);
}

export function actionError(error: unknown) {
  if (error instanceof ApiError) {
    if (error.kind === "network")
      return "The connection was interrupted. Check the current state before trying again.";
    if (error.kind === "contract")
      return "The server returned an unexpected response. Refresh before trying again.";
    const messages: Record<string, string> = {
      BETA_FULL: "Registration is at capacity. Please try again later.",
      INVITATION_LIMIT: "Cancel an invitation before adding another.",
      WORKSPACES_LIMIT: "You have reached the workspace limit.",
      MEMBERS_LIMIT: "This workspace is at capacity.",
      TASKS_LIMIT: "This project has reached its task limit.",
      PROJECTS_LIMIT: "This workspace has reached its project limit.",
      EVIDENCE_LIMIT: "This project has reached its evidence storage limit.",
      INVALID_EMAIL_CODE:
        "The code is invalid or expired. Check the email and use the latest code.",
      REGISTRATION_DISABLED: "Registration is closed.",
      RECOVERY_DISABLED: "Recovery is unavailable here.",
      INVALID_CREDENTIALS: "The email or password is incorrect.",
      GITHUB_ACCESS_DENIED:
        "GitHub access was denied. Ask the administrator to check repository access.",
      GITHUB_NOT_GRANTED: "This repository is unavailable to your account.",
      GITHUB_CONNECTION_CHANGED:
        "The connection changed. Refresh the repository before continuing.",
      GITHUB_NOT_CONNECTED: "The repository is disconnected. Refresh to check its status.",
      GITHUB_RATE_LIMITED: "Request limit reached. Wait before trying again.",
      GITHUB_SYNC_CONFLICT: "Another sync finished first. Retry to use its saved position.",
      GITHUB_PAGE_LIMIT:
        "The provider page limit was reached. The last saved position is unchanged.",
      GITHUB_IDENTITY_CONFLICT: "Issue identifiers conflict. No changes were saved for this batch.",
      GITHUB_TIMEOUT: "GitHub did not respond in time. Try again.",
      GITHUB_UNAVAILABLE: "GitHub is unavailable. Try again later.",
      GITHUB_INVALID_RESPONSE:
        "GitHub returned invalid or oversized data. Check the source before retrying.",
      CSRF_REJECTED: "The security token changed. Try the action again.",
      LAST_WORKSPACE_ADMIN: "The workspace needs at least one active administrator.",
      ADMIN_REQUIRES_MANAGER: "Administrator access requires the manager role.",
      MEMBERSHIP_EXISTS: "This user already belongs to the workspace.",
      INELIGIBLE_ASSIGNEE:
        "This person is no longer eligible. Select another assignee or leave the task unassigned.",
      INVALID_TASK_DATES: "The due time must be at or after the start time.",
      PROJECT_ARCHIVED: "This project was archived. Its tasks can no longer be edited.",
      CIRCULAR_DEPENDENCY: "This relationship would create a circular dependency.",
      DUPLICATE_DEPENDENCY: "This relationship already exists.",
      SELF_DEPENDENCY: "A task cannot be its own prerequisite.",
      INVALID_TASK_REFERENCE: "Select two active tasks in this project.",
      SEMANTIC_RETRIEVAL_UNAVAILABLE:
        "Semantic indexing is unavailable. Keyword search is still available.",
      DOCUMENT_PAYLOAD_TOO_LARGE: "The note is too large to save.",
      AI_PROVIDER_UNAVAILABLE:
        "The planner is unavailable. Retry your saved input or continue with a manual draft.",
      INVALID_AI_OUTPUT: "The generated output did not pass validation.",
      PLANNING_CONTEXT_TOO_LARGE: "The project context exceeds the planner’s limit.",
      PLANNING_ALREADY_COMPLETED: "This saved input already has a completed planning result.",
      WORKFLOW_TIMEOUT: "The workflow timed out. Retry the same request to check its saved result.",
      PLANNING_RETRY_LIMIT:
        "This input reached its retry limit. Review the original and start a new request or draft manually.",
      PLANNING_EVIDENCE_CHANGED:
        "Evidence changed during planning. Review your evidence selection before retrying.",
      INVALID_SOURCE_REFERENCE: "A selected source is no longer available to this project.",
      REQUEST_IN_PROGRESS: "This request is still in progress. Check the same request again.",
    };
    if (error.code && Object.hasOwn(messages, error.code)) return messages[error.code]!;
    if (error.status === 401) return "Sign in again to continue.";
    if (error.status === 403) return "You do not have permission for this action.";
    if (error.status === 404) return "This resource or user is unavailable.";
    if (error.status === 409)
      return "The action conflicts with the current state. Refresh and review it.";
    if (error.status === 422)
      return "The server rejected the values. Review the form and try again.";
    if (error.status === 429) return "Too many attempts. Wait a moment before trying again.";
  }
  return "The action could not be confirmed. Try again when the service is available.";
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

export interface WorkspaceFields {
  name: string;
  description: string | null;
}

export function saveWorkspace(fields: WorkspaceFields, workspaceId?: string) {
  return workspaceId
    ? write(
        "/workspaces/" + id(workspaceId),
        "PATCH",
        (value) => {
          const workspace = decodeWorkspace(value);
          return workspace.id === workspaceId ? workspace : invalid();
        },
        fields,
      )
    : write("/workspaces", "POST", decodeWorkspace, fields);
}

export interface Member {
  userId: string;
  fullName: string;
  role: Role;
  isAdmin: boolean;
  isActive: boolean;
}

function decodeMember(value: unknown): Member {
  const response = object(value);
  const { role, is_workspace_admin: isAdmin, is_active: isActive } = response;
  if (
    (role !== "manager" && role !== "contributor" && role !== "viewer") ||
    typeof isAdmin !== "boolean" ||
    typeof isActive !== "boolean"
  )
    return invalid();
  return {
    userId: id(response.user_id),
    fullName: name(response.full_name),
    role,
    isAdmin,
    isActive,
  };
}

function memberPath(workspaceId: string, userId?: string) {
  return "/workspaces/" + id(workspaceId) + "/members" + (userId ? "/" + id(userId) : "");
}

export function readMembers(workspaceId: string, after: string | null, signal: AbortSignal) {
  const params = new URLSearchParams({ limit: String(pageLimit) });
  if (after) params.set("after", id(after));
  return read(
    memberPath(workspaceId) + "?" + params,
    (value): Page<Member> => {
      const items = list(value, decodeMember);
      return { items, next: items.length === pageLimit ? (items.at(-1)?.userId ?? null) : null };
    },
    signal,
  );
}

export type MembershipChange =
  | { action: "add" | "role"; userId: string; role: Role }
  | { action: "remove" | "grant" | "revoke"; userId: string };

export function changeMember(workspaceId: string, change: MembershipChange) {
  const path = memberPath(workspaceId, change.userId);
  switch (change.action) {
    case "add":
      return write(memberPath(workspaceId), "POST", decodeMember, {
        user_id: change.userId,
        role: change.role,
      });
    case "role":
      return write(path, "PATCH", decodeMember, { role: change.role });
    case "remove":
      return write(path, "DELETE", decodeEmpty);
    case "grant":
    case "revoke":
      return write(
        path + "/administrator",
        change.action === "grant" ? "PUT" : "DELETE",
        decodeEmpty,
      );
  }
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

export function readProject(
  workspaceId: string,
  projectId: string,
  signal: AbortSignal,
  includeArchived = false,
) {
  return read(
    "/projects/" + id(projectId) + (includeArchived ? "?include_archived=true" : ""),
    (value) => {
      const project = decodeProject(object(value).data, workspaceId);
      return project.id === projectId ? project : invalid();
    },
    signal,
  );
}

export {
  read as apiRead,
  write as apiWrite,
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
};
