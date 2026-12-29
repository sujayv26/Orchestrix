import {
  Background,
  BaseEdge,
  Controls,
  Handle,
  MarkerType,
  MiniMap,
  Position,
  ReactFlow,
  ViewportPortal,
  type Edge,
  type EdgeProps,
  type Node,
  type NodeProps,
  type ReactFlowInstance,
  type XYPosition,
} from "@xyflow/react";
import { Flag, GitBranch, GitMerge, GripHorizontal, Link2Off, ListChecks } from "lucide-react";
import { memo, useEffect, useMemo, useRef, useState } from "react";
import type { GraphTask, ProjectGraph, TaskImpact } from "@/lib/dependency-api";
import {
  cardHeight,
  edgePair,
  highlightedEdges,
  layoutGraph,
  upstreamOf,
} from "@/lib/dependency-layout";
import { useMedia } from "@/lib/use-media";
import { TaskStatusBadge } from "./project-status";
import "@xyflow/react/dist/style.css";
import "./graph.css";

const readableZoom = 0.88;
const icons = {
  Independent: Link2Off,
  Prerequisite: Flag,
  Branch: GitBranch,
  Merge: GitMerge,
  Task: ListChecks,
};
type TaskNode = Node<
  {
    task: GraphTask;
    kind: keyof typeof icons;
    relation: string;
    selected: boolean;
    potential: boolean;
    onSelect: (id: string) => void;
  },
  "task"
>;
const DiagramTask = memo(function DiagramTask({ data }: NodeProps<TaskNode>) {
  const { task, kind, relation, selected, potential, onSelect } = data;
  const Icon = icons[kind];
  return (
    <>
      <Handle type="target" position={Position.Left} isConnectable={false} />
      <button
        type="button"
        className="dependency-node nodrag nopan"
        data-relation={relation}
        data-status={task.status}
        aria-pressed={selected}
        title={task.title}
        onClick={() => onSelect(task.id)}
      >
        <span className="node-kind">
          <Icon size={17} aria-hidden="true" />
          <span className="sr-only">{kind}</span>
        </span>
        <strong>{task.title}</strong>
        <span className="dependency-node-state">
          <TaskStatusBadge status={task.status} />
          <span className="dependency-risk">
            {potential ? "Potential" : relation || (kind === "Independent" ? "Independent" : "")}
          </span>
        </span>
      </button>
      <span className="node-grip" title="Drag to reposition" aria-hidden="true">
        <GripHorizontal size={18} />
      </span>
      <Handle type="source" position={Position.Right} isConnectable={false} />
    </>
  );
});
type Curve = Edge<{ start: number; end: number; lane?: number }, "curve">;
function Direction({
  id,
  data,
  sourceX: x,
  sourceY,
  targetX: r,
  targetY,
  style,
  markerEnd,
}: EdgeProps<Curve>) {
  const y = sourceY + (data?.start ?? 0),
    t = targetY + (data?.end ?? 0);
  const bend = Math.max(20, (r - x) * 0.54),
    lane = data?.lane;
  // Bypass intermediate columns instead of drawing through a task.
  const path =
    lane === undefined
      ? `M ${x} ${y} C ${x + bend} ${y} ${r - bend} ${t} ${r - 4} ${t}`
      : `M ${x} ${y} Q ${x + 32} ${y} ${x + 32} ${y + 26} V ${lane - 14} q 0 14 14 14 H ${r - 46} q 14 0 14 -14 V ${t + 26} Q ${r - 32} ${t} ${r - 4} ${t}`;
  return <BaseEdge id={id} path={path} style={style} markerEnd={markerEnd} />;
}
const nodeTypes = { task: DiagramTask },
  edgeTypes = { curve: Direction };
export default function DependencyCanvas({
  graph,
  selected,
  impact,
  selectedPath,
  onSelect,
  matches,
  independent,
}: {
  graph: ProjectGraph;
  selected: string;
  impact?: TaskImpact;
  selectedPath?: string;
  onSelect: (id: string) => void;
  matches?: Set<string>;
  independent: Set<string>;
}) {
  const reduced = useMedia("(prefers-reduced-motion: reduce)");
  const container = useRef<HTMLDivElement>(null);
  const framed = useRef(false);
  const [flow, setFlow] = useState<ReactFlowInstance<TaskNode, Curve>>();
  const [moves, setMoves] = useState(new Map<string, XYPosition>());
  const tablet = useMedia("(min-width: 700px) and (max-width: 1000px)");
  const narrowDesktop = useMedia("(min-width: 1081px) and (max-width: 1600px)");
  const narrow = tablet || (narrowDesktop && !!selected);
  const layout = useMemo(() => layoutGraph(graph, narrow), [graph, narrow]);
  const upstream = useMemo(() => upstreamOf(selected, layout.before), [layout, selected]);
  const active = useMemo(
    () => highlightedEdges(selectedPath ? impact : undefined, selectedPath),
    [impact, selectedPath],
  );
  const downstream = useMemo(() => new Set(impact?.affected.map((n) => n.id)), [impact]);
  const focus = matches && !matches.has(selected) ? matches.values().next().value : selected;
  useEffect(() => {
    if (!flow || !container.current) return;
    let frame = 0;
    const observer = new ResizeObserver(([entry]) => {
      if (!entry?.contentRect.width || !entry.contentRect.height) return;
      const { width, height } = entry.contentRect;
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() => {
        const right = Math.max(...layout.bands.map((b) => b.x + b.width)),
          bottom = Math.max(...layout.bands.map((b) => b.y + b.height));
        const initial = Math.min(1, (width - 32) / right, (height - 84) / bottom);
        const zoom = Math.max(readableZoom, framed.current ? flow.getZoom() : initial);
        framed.current = true;
        const point = focus ? flow.getNode(focus)?.position : undefined;
        const left =
          right * zoom + 32 <= width
            ? (width - right * zoom) / 2
            : point
              ? Math.min(8, width / 2 - (point.x + layout.cardWidth / 2) * zoom)
              : 16;
        const top =
          bottom * zoom + 84 <= height
            ? (height - bottom * zoom - 58) / 2
            : point
              ? Math.min(14, (height - 62) / 2 - (point.y + cardHeight / 2) * zoom)
              : 14;
        void flow.setViewport({ x: left, y: top, zoom });
      });
    });
    observer.observe(container.current);
    return () => {
      observer.disconnect();
      cancelAnimationFrame(frame);
    };
  }, [flow, layout, focus]);
  const nodes = useMemo(() => {
    const potential = new Set(
      impact?.affected.filter((n) => n.risk === "potential").map((n) => n.id),
    );
    return graph.nodes.map((task): TaskNode => {
      const id = task.id,
        before = layout.before.get(id)!,
        after = layout.after.get(id)!;
      const kind = independent.has(id)
        ? "Independent"
        : before.length > 1
          ? "Merge"
          : after.length > 1
            ? "Branch"
            : !before.length && after.length
              ? "Prerequisite"
              : "Task";
      return {
        id,
        type: "task",
        width: layout.cardWidth,
        height: cardHeight,
        position: moves.get(id) ?? layout.positions.get(id)!,
        dragHandle: ".node-grip",
        className: matches && !matches.has(id) ? "nonmatch" : "",
        data: {
          task,
          kind,
          relation: upstream.has(id) ? "Upstream" : downstream.has(id) ? "Downstream" : "",
          selected: selected === id,
          potential: potential.has(id),
          onSelect,
        },
      };
    });
  }, [
    graph,
    impact,
    layout,
    selected,
    upstream,
    downstream,
    independent,
    moves,
    matches,
    onSelect,
  ]);
  const edges = useMemo(
    () =>
      graph.edges.map((edge): Curve => {
        const up =
          upstream.has(edge.source) && (edge.target === selected || upstream.has(edge.target));
        const down = selectedPath
          ? active.has(edgePair(edge.source, edge.target))
          : (selected === edge.source || downstream.has(edge.source)) &&
            downstream.has(edge.target);
        const color = up ? "var(--evidence)" : down ? "var(--primary)" : "var(--wire)";
        return {
          ...edge,
          type: "curve",
          data: layout.ports.get(edge.id),
          animated: !!(down || up) && !reduced,
          className: down
            ? "dependency-edge-highlight"
            : up
              ? "dependency-edge-upstream"
              : "dependency-edge",
          style: {
            stroke: color,
            strokeWidth: down || up ? 2.6 : 2,
            strokeDasharray: up ? "10 5" : down ? "5 4" : "2 5",
            strokeLinecap: "round",
          },
          markerEnd: { type: MarkerType.ArrowClosed, color, width: 13, height: 13 },
          zIndex: down || up ? 1 : 0,
        };
      }),
    [graph, upstream, downstream, selected, selectedPath, active, reduced, layout],
  );
  return (
    <div
      className={narrow ? "dependency-canvas compact-cards" : "dependency-canvas"}
      role="region"
      aria-label="Directed task graph"
      aria-description="Tab to tasks, then press Enter. Drag a handle for a temporary layout. Use List for a text view."
      ref={container}
      onFocus={(event) => {
        const button = event.target.closest(".dependency-node");
        if (!button || !flow || !button.matches(":focus-visible")) return;
        const card = button.getBoundingClientRect(),
          canvas = event.currentTarget.getBoundingClientRect();
        if (
          card.left < canvas.left ||
          card.top < canvas.top ||
          card.right > canvas.right ||
          card.bottom > canvas.bottom - 72
        ) {
          const node = flow.getNode(
            button.closest<HTMLElement>(".react-flow__node")?.dataset.id ?? "",
          );
          if (node)
            void flow.setCenter(
              node.position.x + layout.cardWidth / 2,
              node.position.y + cardHeight / 2,
              {
                zoom: Math.max(readableZoom, flow.getZoom()),
              },
            );
        }
      }}
    >
      <ReactFlow<TaskNode, Curve>
        nodes={nodes}
        edges={edges}
        nodeTypes={nodeTypes}
        edgeTypes={edgeTypes}
        onInit={setFlow}
        onNodesChange={(changes) => {
          const positions = changes.getByType("position");
          if (positions.length)
            setMoves((previous) => {
              const next = new Map(previous);
              for (const change of positions)
                if (change.position) next.set(change.id, change.position);
              return next;
            });
        }}
        minZoom={0.06}
        maxZoom={2}
        nodesFocusable={false}
        edgesFocusable={false}
        elementsSelectable={false}
        nodesConnectable={false}
        edgesReconnectable={false}
        deleteKeyCode={null}
        zoomOnScroll={false}
        preventScrolling={false}
      >
        <Background color="var(--grid-dot)" gap={16} size={1} />
        {!moves.size && (
          <ViewportPortal>
            {layout.bands.map((b) => (
              <div
                className="graph-band section-label"
                key={b.label}
                style={{ left: b.x, top: b.y, width: b.width, height: b.height }}
              >
                {b.label === "Independent" && !independent.size ? "Focused tasks" : b.label} ·{" "}
                {b.count}
              </div>
            ))}
          </ViewportPortal>
        )}
        <Controls
          showInteractive={false}
          orientation="horizontal"
          position="bottom-left"
          fitViewOptions={{
            padding: 0.12,
            minZoom: readableZoom,
            maxZoom: 1,
            nodes: focus ? [{ id: focus }] : undefined,
          }}
        />
        <MiniMap<TaskNode>
          pannable
          zoomable
          nodeColor={(n) =>
            n.data.selected
              ? "var(--primary)"
              : n.data.task.status === "blocked"
                ? "var(--attention)"
                : "var(--control-border)"
          }
          maskColor="var(--overlay)"
          bgColor="var(--surface)"
          style={{ width: 128, height: 72 }}
        />
      </ReactFlow>
    </div>
  );
}
