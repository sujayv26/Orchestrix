import type { Dependency, GraphTask, ProjectGraph, TaskImpact } from "./dependency-api";

export function compactCanvas(graph: ProjectGraph) {
  return graph.nodes.length > 160 || graph.edges.length > 480;
}

export function canvasGraph(graph: ProjectGraph, selected: string, impact?: TaskImpact) {
  if (!compactCanvas(graph)) return graph;
  const shown = new Set([selected]);
  for (const task of impact?.affected.slice(0, 12) ?? []) {
    for (const step of task.path.slice(0, 60)) {
      if (shown.size >= 60) break;
      shown.add(step.id);
    }
  }
  const adjacent = graph.edges.filter(
    ({ source, target }) => source === selected || target === selected,
  );
  for (const edge of adjacent) {
    if (shown.size >= 60) break;
    shown.add(edge.source);
    shown.add(edge.target);
  }
  return {
    ...graph,
    nodes: graph.nodes.filter(({ id }) => shown.has(id)),
    edges: graph.edges
      .filter(({ source, target }) => shown.has(source) && shown.has(target))
      .slice(0, 240),
  };
}

// Rank connected tasks for display only. Reachability and explanation paths come from FastAPI.
export function placeGraph(nodes: GraphTask[], edges: Dependency[], vertical: boolean) {
  const outgoing = new Map(nodes.map(({ id }) => [id, [] as string[]]));
  const incoming = new Map(nodes.map(({ id }) => [id, 0]));
  const connected = new Set<string>();
  for (const { source, target } of edges) {
    outgoing.get(source)?.push(target);
    incoming.set(target, (incoming.get(target) ?? 0) + 1);
    connected.add(source);
    connected.add(target);
  }
  const queue = nodes
    .filter(({ id }) => incoming.get(id) === 0 && connected.has(id))
    .map(({ id }) => id);
  const levels = new Map<string, number>();
  for (let index = 0; index < queue.length; index++) {
    const source = queue[index]!;
    for (const target of outgoing.get(source) ?? []) {
      levels.set(target, Math.max(levels.get(target) ?? 0, (levels.get(source) ?? 0) + 1));
      const remaining = (incoming.get(target) ?? 1) - 1;
      incoming.set(target, remaining);
      if (remaining === 0) queue.push(target);
    }
  }
  const rows = new Map<number, number>();
  for (const { id } of nodes) {
    if (!connected.has(id)) continue;
    const level = levels.get(id) ?? 0;
    rows.set(level, (rows.get(level) ?? 0) + 1);
  }
  const columns = new Map<number, number>();
  const independentLane = Math.max(0, ...rows.values()) + Number(rows.size > 0);
  const verticalEnd = Math.max(-1, ...rows.keys()) + Number(rows.size > 0) + 1;
  let independent = 0;
  return new Map(
    nodes.map(({ id }) => {
      const level = levels.get(id) ?? 0;
      const row = columns.get(level) ?? 0;
      if (connected.has(id)) columns.set(level, row + 1);
      const across = connected.has(id) ? row : vertical ? 0 : independentLane + (independent % 2);
      const rank = connected.has(id)
        ? level
        : vertical
          ? verticalEnd + independent++
          : Math.floor(independent++ / 2);
      return [
        id,
        vertical ? { x: across * 206, y: rank * 116 } : { x: rank * 232, y: across * 100 },
      ];
    }),
  );
}

export function highlightedEdges(impact?: TaskImpact, selectedPath?: string) {
  const edges = new Set<string>();
  for (const task of impact?.affected ?? []) {
    if (selectedPath && task.id !== selectedPath) continue;
    for (let index = 1; index < task.path.length; index++) {
      edges.add(edgePair(task.path[index - 1]!.id, task.path[index]!.id));
    }
  }
  return edges;
}

export function edgePair(source: string, target: string) {
  return `${source}/${target}`;
}
