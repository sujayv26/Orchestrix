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

const defaultWidth = 192;
export const cardHeight = 126;
const defaultStep = defaultWidth + 78;
const stepY = cardHeight + 24;
type Point = { x: number; y: number };

export function connections(graph: ProjectGraph) {
  const before = new Map(graph.nodes.map((n) => [n.id, [] as string[]]));
  const after = new Map(graph.nodes.map((n) => [n.id, [] as string[]]));
  for (const { source, target } of graph.edges) {
    before.get(target)?.push(source);
    after.get(source)?.push(target);
  }
  return { before, after };
}

// Reverse traversal only styles the authorized graph. Impact stays server-owned.
export function upstreamOf(selected: string, before: Map<string, string[]>) {
  const seen = new Set<string>();
  const queue = [selected];
  for (let i = 0; i < queue.length; i++)
    for (const id of before.get(queue[i]!) ?? []) {
      if (!seen.has(id)) {
        seen.add(id);
        queue.push(id);
      }
    }
  return seen;
}

export function layoutGraph(graph: ProjectGraph, narrow = false) {
  const cardWidth = narrow ? 164 : defaultWidth;
  const gap = narrow ? 48 : 78;
  const stepX = cardWidth + gap;
  const { before, after } = connections(graph);
  const ordered = [...graph.nodes].sort(
    (a, b) => a.title.localeCompare(b.title) || a.id.localeCompare(b.id),
  );
  const order = new Map(ordered.map((task, i) => [task.id, i]));
  const groups: string[][] = [],
    independent: string[] = [];
  const seen = new Set<string>();
  // Partition weakly connected components before ranking, so disconnected paths never share lanes.
  for (const { id } of ordered) {
    if (seen.has(id)) continue;
    const group = [id];
    seen.add(id);
    for (let i = 0; i < group.length; i++) {
      const key = group[i]!;
      for (const peer of [...before.get(key)!, ...after.get(key)!]) {
        if (!seen.has(peer)) {
          seen.add(peer);
          group.push(peer);
        }
      }
    }
    if (group.length === 1) independent.push(id);
    else groups.push(group);
  }
  groups.sort((a, b) => b.length - a.length);
  if (independent.length) groups.push(independent);
  const positions = new Map<string, Point>();
  const bands = [];
  const bypass = new Map<string, number>();
  let x = 0,
    y = 0,
    rowHeight = 0;
  const pending = new Map([...before].map(([id, ids]) => [id, ids.length]));
  for (const group of groups) {
    const rank = new Map<string, number>();
    const members = new Set(group);
    const queue = ordered.filter((n) => members.has(n.id) && !pending.get(n.id)).map((n) => n.id);
    for (let i = 0; i < queue.length; i++) {
      const source = queue[i]!;
      for (const target of after.get(source)!) {
        rank.set(target, Math.max(rank.get(target) ?? 0, (rank.get(source) ?? 0) + 1));
        pending.set(target, pending.get(target)! - 1);
        if (!pending.get(target)) queue.push(target);
      }
    }
    const columns: string[][] = [];
    queue.forEach((id, i) => {
      const level = group === independent ? i % Math.min(4, group.length) : (rank.get(id) ?? 0);
      (columns[level] ??= []).push(id);
    });
    const skips = graph.edges.filter(
      (e) => members.has(e.source) && (rank.get(e.target) ?? 0) - (rank.get(e.source) ?? 0) > 1,
    );
    const rows = Math.max(...columns.map((c) => c.length), 1);
    const width = columns.length * stepX + 48 - gap,
      height = rows * stepY + 46 + skips.length * 12;
    if (x && (x + width > 4 * stepX || (group === independent && y === 0))) {
      y += rowHeight + 20;
      x = 0;
      rowHeight = 0;
    }
    const label: string =
      group === independent ? "Independent" : "Connected group " + (bands.length + 1);
    bands.push({ x, y, width, height, label, count: group.length });
    const center = (id: string) => {
      const parents = before.get(id)!;
      return (
        parents.reduce((sum, p) => sum + (positions.get(p)?.y ?? 0), 0) / (parents.length || 1)
      );
    };
    columns.forEach((ids, col) => {
      ids.sort((a, b) => center(a) - center(b) || order.get(a)! - order.get(b)!);
      ids.forEach((id, i) =>
        positions.set(id, {
          x: x + 24 + col * stepX,
          y: y + 46 + (i + (rows - ids.length) / 2) * stepY,
        }),
      );
    });
    skips.forEach((edge, i) => bypass.set(edge.id, y + height - 18 - i * 12));
    rowHeight = Math.max(rowHeight, height);
    x += width + 20;
  }
  function offset(ids: string[], id: string) {
    ids.sort((a, b) => (positions.get(a)?.y ?? 0) - (positions.get(b)?.y ?? 0));
    return (ids.indexOf(id) - (ids.length - 1) / 2) * Math.min(32, 96 / ids.length);
  }
  const ports = new Map(
    graph.edges.map((edge) => [
      edge.id,
      {
        start: offset(after.get(edge.source)!, edge.target),
        end: offset(before.get(edge.target)!, edge.source),
        lane: bypass.get(edge.id),
      },
    ]),
  );
  return { cardWidth, positions, bands, ports, before, after, independent: new Set(independent) };
}

export function placeGraph(nodes: GraphTask[], edges: Dependency[], vertical: boolean) {
  const { positions } = layoutGraph({ nodes, edges, version: null });
  if (!vertical) return positions;
  return new Map(
    [...positions].map(([id, { x, y }]) => [
      id,
      { x: (y * defaultStep) / stepY, y: (x * stepY) / defaultStep },
    ]),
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
