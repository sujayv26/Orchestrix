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
  planVersion,
} from "./api";
import { count, decodePage, projectEndpoint, taskStatuses, type TaskStatus } from "./project-api";

export interface GraphTask {
  id: string;
  title: string;
  status: TaskStatus;
}

export interface Dependency {
  id: string;
  source: string;
  target: string;
}

export interface ProjectGraph {
  nodes: GraphTask[];
  edges: Dependency[];
  version: number | null;
}

export interface AffectedTask extends GraphTask {
  risk: "potential" | "structural_only";
  distance: number;
  path: { id: string; title: string }[];
}

export interface TaskImpact {
  version: number | null;
  startingTask: GraphTask;
  downstream: number;
  potential: number;
  affected: AffectedTask[];
  assumptions: string[];
}

function taskLabel(raw: unknown) {
  const task = object(raw);
  return { id: id(task.id), title: name(task.title) };
}

function graphTask(raw: unknown): GraphTask {
  return { ...taskLabel(raw), status: enumValue(object(raw).status, taskStatuses) };
}

function relationship(raw: unknown, projectId: string): Dependency {
  const edge = object(raw);
  if (edge.project_id !== projectId) return invalid();
  return {
    id: id(edge.id),
    source: id(edge.prerequisite_task_id),
    target: id(edge.dependent_task_id),
  };
}

export function readGraph(projectId: string, signal: AbortSignal) {
  return apiRead(
    projectEndpoint(projectId, "graph?include_archived=true"),
    (raw): ProjectGraph => {
      const envelope = object(raw);
      const graph = object(envelope.data);
      if (
        !Array.isArray(graph.nodes) ||
        graph.nodes.length > 2000 ||
        !Array.isArray(graph.edges) ||
        graph.edges.length > 10000
      )
        return invalid();
      const nodes = list(graph.nodes, graphTask);
      const taskIds = new Set(nodes.map((task) => task.id));
      const edges = list(graph.edges, (item) => {
        const edge = object(item);
        const source = id(edge.source);
        const target = id(edge.target);
        if (!taskIds.has(source) || !taskIds.has(target) || source === target) return invalid();
        return { id: id(edge.id), source, target };
      });
      return { nodes, edges, version: planVersion(object(envelope.meta).project_version) };
    },
    signal,
  );
}

export function readDependencies(projectId: string, cursor: string | null, signal: AbortSignal) {
  const params = new URLSearchParams({ limit: "15", include_archived: "true" });
  if (cursor) params.set("cursor", cursor);
  return apiRead(
    projectEndpoint(projectId, "dependencies?") + params,
    (raw) => ({
      ...decodePage(raw, (edge) => relationship(edge, projectId)),
      version: planVersion(object(object(raw).meta).project_version),
    }),
    signal,
  );
}

export function readTaskImpact(projectId: string, taskId: string, signal: AbortSignal) {
  return apiRead(
    projectEndpoint(projectId, "tasks/" + id(taskId) + "/impact"),
    (raw): TaskImpact => {
      const envelope = object(raw);
      const impact = decodeTaskImpact(envelope.data, projectId);
      if (
        impact.startingTask.id !== taskId ||
        impact.version !== planVersion(object(envelope.meta).project_version)
      )
        return invalid();
      return impact;
    },
    signal,
  );
}

export function decodeTaskImpact(raw: unknown, projectId: string): TaskImpact {
  const data = object(raw);
  const startingTask = graphTask(data.starting_task);
  const version = planVersion(data.project_version);
  if (data.project_id !== projectId || object(data.schedule_assessment).status !== "not_assessed")
    return invalid();
  const taskId = startingTask.id;
  let labels = 0;
  const affected = list(data.affected_tasks, (item): AffectedTask => {
    const task = object(item);
    const label = graphTask(item);
    const distance = count(task.dependency_distance);
    if (!Array.isArray(task.dependency_path) || (labels += task.dependency_path.length) > 100000)
      return invalid();
    const path = list(task.dependency_path, taskLabel);
    if (
      distance < 1 ||
      path.length !== distance + 1 ||
      path[0]?.id !== taskId ||
      path.at(-1)?.id !== label.id
    )
      return invalid();
    return {
      ...label,
      distance,
      path,
      risk: enumValue(task.risk, ["potential", "structural_only"] as const),
    };
  });
  const downstream = count(data.downstream_count);
  const potential = count(data.potentially_at_risk_count);
  if (
    downstream !== affected.length ||
    potential !== affected.filter((task) => task.risk === "potential").length ||
    new Set([taskId, ...affected.map((task) => task.id)]).size !== downstream + 1
  )
    return invalid();
  return {
    version,
    startingTask,
    downstream,
    potential,
    affected,
    assumptions: list(data.assumptions, name),
  };
}

export function createDependency(
  projectId: string,
  source: string,
  target: string,
  version: number,
) {
  return apiWrite(
    projectEndpoint(projectId, "dependencies"),
    "POST",
    (raw) => relationship(object(raw).data, projectId),
    { prerequisite_task_id: id(source), dependent_task_id: id(target) },
    { "X-Expected-Project-Version": String(version) },
  );
}

export function removeDependency(projectId: string, dependencyId: string, version: number) {
  return apiWrite(
    projectEndpoint(projectId, "dependencies/" + id(dependencyId)),
    "DELETE",
    decodeEmpty,
    undefined,
    { "X-Expected-Project-Version": String(version) },
  );
}
