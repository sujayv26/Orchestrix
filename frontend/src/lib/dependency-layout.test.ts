import { expect, it } from "vitest";
import type { Dependency, GraphTask, ProjectGraph, TaskImpact } from "./dependency-api";
import { canvasGraph, highlightedEdges, placeGraph } from "./dependency-layout";

const nodes: GraphTask[] = ["Authentication", "Checkout", "Quality Assurance", "Marketing"].map(
  (title, index) => ({
    id: String(index),
    title,
    status: index === 0 ? "blocked" : "todo",
  }),
);
const edges: Dependency[] = [
  { id: "a", source: "0", target: "1" },
  { id: "b", source: "1", target: "2" },
];

it("ranks prerequisites before dependents and lays out disconnected tasks separately", () => {
  const leftToRight = placeGraph(nodes, edges, false);
  expect(leftToRight.get("0")!.x).toBeLessThan(leftToRight.get("1")!.x);
  expect(leftToRight.get("1")!.x).toBeLessThan(leftToRight.get("2")!.x);
  expect(leftToRight.get("3")!.y).toBeGreaterThan(leftToRight.get("2")!.y);
  const topToBottom = placeGraph(nodes, edges, true);
  expect(topToBottom.get("0")!.y).toBeLessThan(topToBottom.get("1")!.y);
});

it("highlights only relationships contained in the returned explanation paths", () => {
  const impact: TaskImpact = {
    version: 1,
    startingTask: nodes[0]!,
    downstream: 2,
    potential: 2,
    assumptions: [],
    affected: [
      { ...nodes[1]!, risk: "potential", distance: 1, path: nodes.slice(0, 2) },
      { ...nodes[2]!, risk: "potential", distance: 2, path: nodes.slice(0, 3) },
    ],
  };
  expect([...highlightedEdges(impact)]).toEqual(["0/1", "1/2"]);
  expect([...highlightedEdges(impact, "1")]).toEqual(["0/1"]);
});

it("bounds the visual neighborhood without discarding the full graph data", () => {
  const graph: ProjectGraph = {
    version: 2,
    nodes: Array.from({ length: 2000 }, (_, index) => ({
      id: String(index),
      title: "Task " + index,
      status: "todo",
    })),
    edges: Array.from({ length: 1500 }, (_, index) => ({
      id: String(index),
      source: "0",
      target: String(index + 1),
    })),
  };
  const subset = canvasGraph(graph, "0");
  expect(subset.nodes).toHaveLength(60);
  expect(subset.edges).toHaveLength(59);
  expect(graph.nodes).toHaveLength(2000);
});
