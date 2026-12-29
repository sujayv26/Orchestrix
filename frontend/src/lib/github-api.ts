import {
  apiRead,
  apiWrite,
  description,
  enumValue,
  id,
  invalid,
  list,
  name,
  object,
  timestamp,
} from "./api";
import { count, decodePage, projectEndpoint } from "./project-api";

function endpoint(projectId: string) {
  return projectEndpoint(projectId, "integrations/github");
}

function decimal(value: unknown) {
  return typeof value === "string" && /^[1-9]\d{0,18}$/.test(value) ? value : invalid();
}

export function decodeBinding(value: unknown) {
  const data = object(object(value).data);
  if (data.available === false) return null;
  if (
    data.available !== true ||
    typeof data.can_import !== "boolean" ||
    typeof data.can_configure !== "boolean"
  )
    return invalid();
  const repository = name(data.repository);
  if (
    !/^[a-zA-Z0-9][a-zA-Z0-9-]{0,38}\/[a-zA-Z0-9_.-]{1,100}$/.test(repository) ||
    [".", ".."].includes(repository.split("/")[1] ?? "")
  )
    return invalid();
  return {
    repository,
    simulated: data.simulated === true,
    repositoryId: decimal(data.repository_id),
    connection: data.connection_id === null ? null : id(data.connection_id),
    canImport: data.can_import,
    canConfigure: data.can_configure,
  };
}
export type Binding = NonNullable<ReturnType<typeof decodeBinding>>;

export function getBinding(projectId: string, signal: AbortSignal) {
  return apiRead(endpoint(projectId), decodeBinding, signal);
}

export function setBinding(
  projectId: string,
  binding: Binding,
  action: "verify" | "connect" | "disconnect",
) {
  const remove = action === "disconnect";
  const suffix = remove
    ? "/connection/" + id(binding.connection)
    : action === "verify"
      ? "/verify"
      : "/connection";
  return apiWrite(
    endpoint(projectId) + suffix,
    remove ? "DELETE" : action === "verify" ? "POST" : "PUT",
    (value) => {
      const result = decodeBinding(value);
      if (
        !result ||
        result.repositoryId !== binding.repositoryId ||
        result.repository !== binding.repository ||
        (remove && result.connection) ||
        (action === "connect" && !result.connection)
      )
        return invalid();
      return result;
    },
    remove ? undefined : { repository_id: binding.repositoryId },
  );
}

export function runImport(projectId: string, connection: string, page: number, requestId: string) {
  return apiWrite(
    endpoint(projectId) + "/imports",
    "POST",
    (value) => {
      const data = object(object(value).data);
      const scanned = count(data.scanned),
        imported = count(data.imported),
        skipped = count(data.skipped);
      const next = data.next_page === null ? null : count(data.next_page);
      if (
        data.connection_id !== connection ||
        data.request_id !== requestId ||
        data.page !== page ||
        scanned > 50 ||
        imported + skipped !== scanned ||
        (next !== null && (next <= page || next > 1000))
      )
        return invalid();
      return { scanned, imported, skipped, next, when: timestamp(data.imported_at) };
    },
    { connection_id: id(connection), request_id: id(requestId), page },
  );
}

function summary(raw: unknown) {
  const row = object(raw);
  return {
    id: id(row.id),
    number: decimal(row.number),
    title: name(row.title),
    state: enumValue(row.state, ["open", "closed"] as const),
    imported: timestamp(row.imported_at),
  };
}

export function getIssues(
  projectId: string,
  state: string,
  cursor: string | null,
  signal: AbortSignal,
) {
  const params = new URLSearchParams({ limit: "15" });
  if (state) params.set("state", state);
  if (cursor) params.set("cursor", cursor);
  return apiRead(
    endpoint(projectId) + "/issues?" + params,
    (value) => decodePage(value, summary),
    signal,
  );
}

export function decodeDetail(raw: unknown, binding: Binding, issueId: string) {
  const row = object(object(raw).data);
  const item = summary(row);
  const source = "https://github.com/" + binding.repository + "/issues/" + item.number;
  if (
    item.id !== issueId ||
    row.repository_id !== binding.repositoryId ||
    row.repository !== binding.repository ||
    row.source_url !== source
  )
    return invalid();
  return {
    ...item,
    source,
    body: description(row.body),
    labels: list(row.labels, name),
    assignees: list(row.assignees, name),
    updated: timestamp(row.updated_at),
    created: timestamp(row.created_at),
  };
}

export function getIssue(
  projectId: string,
  binding: Binding,
  issueId: string,
  signal: AbortSignal,
) {
  return apiRead(
    endpoint(projectId) + "/issues/" + id(issueId),
    (value) => decodeDetail(value, binding, issueId),
    signal,
  );
}
