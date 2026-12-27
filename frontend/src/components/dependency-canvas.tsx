import {
  Background,
  Controls,
  Handle,
  MarkerType,
  Position,
  ReactFlow,
  type Edge,
  type Node,
  type NodeProps,
  type ReactFlowInstance,
} from "@xyflow/react";
import { memo, useEffect, useMemo, useRef, useState } from "react";
import type { GraphTask, ProjectGraph, TaskImpact } from "@/lib/dependency-api";
import { edgePair, highlightedEdges, placeGraph } from "@/lib/dependency-layout";
import { useMedia } from "@/lib/use-media";
import { TaskStatusBadge } from "./project-status";
import "@xyflow/react/dist/style.css";

type TaskNode = Node<
  {
    task: GraphTask;
    selected: boolean;
    potential: boolean;
    vertical: boolean;
    onSelect: (taskId: string) => void;
  },
  "task"
>;

function DiagramTaskNode({ data }: NodeProps<TaskNode>) {
  const { task, selected, potential, vertical, onSelect } = data;
  return (
    <>
      <Handle
        type="target"
        position={vertical ? Position.Top : Position.Left}
        isConnectable={false}
      />
      <button
        type="button"
        className="dependency-node nodrag nopan"
        aria-pressed={selected}
        title={task.title}
        onClick={() => onSelect(task.id)}
      >
        <strong>{task.title}</strong>
        <span className="dependency-node-state">
          <TaskStatusBadge status={task.status} />
          {potential && <span className="dependency-risk">Potential impact</span>}
        </span>
      </button>
      <Handle
        type="source"
        position={vertical ? Position.Bottom : Position.Right}
        isConnectable={false}
      />
    </>
  );
}

const DiagramTask = memo(
  DiagramTaskNode,
  ({ data: previous }, { data: next }) =>
    previous.task === next.task &&
    previous.selected === next.selected &&
    previous.potential === next.potential &&
    previous.vertical === next.vertical &&
    previous.onSelect === next.onSelect,
);

const nodeTypes = { task: DiagramTask };

export default function DependencyCanvas({
  graph,
  selected,
  impact,
  selectedPath,
  onSelect,
}: {
  graph: ProjectGraph;
  selected: string;
  impact?: TaskImpact;
  selectedPath?: string;
  onSelect: (taskId: string) => void;
}) {
  const vertical = useMedia("(max-width: 720px)");
  const reduced = useMedia("(prefers-reduced-motion: reduce)");
  const container = useRef<HTMLDivElement>(null);
  const [flow, setFlow] = useState<ReactFlowInstance<TaskNode, Edge>>();
  useEffect(() => {
    if (!flow || !container.current) return;
    let frame = 0;
    const observer = new ResizeObserver(([entry]) => {
      if (!entry?.contentRect.width || !entry.contentRect.height) return;
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() => void flow.fitView({ padding: 0.16, maxZoom: 1.1 }));
    });
    observer.observe(container.current);
    return () => {
      observer.disconnect();
      cancelAnimationFrame(frame);
    };
  }, [flow]);
  const positions = useMemo(
    () => placeGraph(graph.nodes, graph.edges, vertical),
    [graph.nodes, graph.edges, vertical],
  );
  const nodes = useMemo(() => {
    const potential = new Set(
      impact?.affected.filter((task) => task.risk === "potential").map((task) => task.id),
    );
    return graph.nodes.map((task): TaskNode => ({
      id: task.id,
      type: "task",
      position: positions.get(task.id) ?? { x: 0, y: 0 },
      width: 178,
      height: 76,
      data: {
        task,
        selected: selected === task.id,
        potential: potential.has(task.id),
        vertical,
        onSelect,
      },
    }));
  }, [graph.nodes, impact, onSelect, positions, selected, vertical]);
  const edges = useMemo(() => {
    const active = highlightedEdges(impact, selectedPath);
    return graph.edges.map((edge): Edge => {
      const highlighted = active.has(edgePair(edge.source, edge.target));
      const color = highlighted ? "var(--evidence)" : "var(--control-border)";
      return {
        ...edge,
        type: "smoothstep",
        animated: highlighted && Boolean(selectedPath) && !reduced,
        className: highlighted ? "dependency-edge-highlight" : "dependency-edge",
        style: { stroke: color, strokeWidth: highlighted ? 2.5 : 1.4 },
        markerEnd: { type: MarkerType.ArrowClosed, color, width: 16, height: 16 },
        zIndex: highlighted ? 1 : 0,
      };
    });
  }, [graph.edges, impact, reduced, selectedPath]);
  return (
    <div
      className="dependency-canvas"
      role="region"
      aria-label="Directed task graph"
      aria-description="Use Inspect task or Relationships to read connections without the canvas."
      ref={container}
    >
      <ReactFlow
        key={String(vertical)}
        nodes={nodes}
        edges={edges}
        nodeTypes={nodeTypes}
        onInit={setFlow}
        fitView
        fitViewOptions={{ padding: 0.16, maxZoom: 1.1 }}
        minZoom={0.12}
        maxZoom={2}
        nodesFocusable={false}
        edgesFocusable={false}
        elementsSelectable={false}
        nodesDraggable={false}
        nodesConnectable={false}
        edgesReconnectable={false}
        onlyRenderVisibleElements={nodes.length > 80}
        zoomOnScroll={false}
        preventScrolling={false}
      >
        <Background color="var(--border)" gap={20} size={1.3} />
        <Controls showInteractive={false} position="bottom-right" />
      </ReactFlow>
    </div>
  );
}
