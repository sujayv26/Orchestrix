import { useInfiniteQuery, useQuery } from "@tanstack/react-query";
import { Link } from "react-router";
import { priorityLabels, type Task } from "@/lib/project-api";
import { useState } from "react";
import {
  assigneesOptions,
  canWriteTasks,
  projectKey,
  type ProjectScope,
} from "@/lib/project-queries";

import { projectPath } from "@/lib/routes";
import { Button } from "./ui/controls";
import { ProjectTime } from "./project-status";

export function ImpactDetails({ scope, task }: { scope: ProjectScope; task: Task }) {
  const canResolve =
    !!task.assigned_to && canWriteTasks(scope.role) && scope.project.status !== "archived";
  const people = useInfiniteQuery({ ...assigneesOptions(scope), enabled: canResolve });
  const person =
    canResolve && people.isSuccess
      ? people.data.pages.flatMap((p) => p.items).find((p) => p.id === task.assigned_to)
      : undefined;
  return (
    <>
      {task.description && task.description.length > 180 ? (
        <details>
          <summary>Task description</summary>
          <p className="task-description">{task.description}</p>
        </details>
      ) : (
        <p className="workflow-muted task-description">
          {task.description || "No description provided."}
        </p>
      )}
      <dl className="impact-facts">
        <div>
          <dt>Assignee</dt>
          <dd>
            {!task.assigned_to
              ? "Unassigned"
              : (person?.fullName ??
                (canResolve && people.isFetching
                  ? "Checking name…"
                  : "Assigned · name unavailable"))}
            {canResolve && !person && people.hasNextPage && (
              <Button
                variant="ghost"
                disabled={people.isFetching}
                onClick={() => void people.fetchNextPage()}
              >
                Check more names
              </Button>
            )}
          </dd>
        </div>
        <div>
          <dt>Priority</dt>
          <dd>{priorityLabels[task.priority]}</dd>
        </div>
        <div>
          <dt>Start</dt>
          <dd>{task.start_at ? <ProjectTime value={task.start_at} time /> : "Unscheduled"}</dd>
        </div>
        <div>
          <dt>Due date</dt>
          <dd>{task.due_at ? <ProjectTime value={task.due_at} time /> : "Unscheduled"}</dd>
        </div>
        <div>
          <dt>Estimate</dt>
          <dd>{task.duration_minutes === null ? "Unavailable" : task.duration_minutes + " min"}</dd>
        </div>
        <div>
          <dt>{task.completed_at ? "Completed" : "Updated"}</dt>
          <dd>
            <ProjectTime value={task.completed_at ?? task.updated_at} time />
          </dd>
        </div>
      </dl>
    </>
  );
}

export function TaskContext({
  scope,
  task,
  version,
}: {
  scope: ProjectScope;
  task: Task;
  version: number;
}) {
  const { project } = scope;
  const evidence = useQuery({
    queryKey: [...projectKey(scope), "task-evidence", scope.role, task.id, version],
    queryFn: async () => {
      const { evidenceParams, searchEvidence } = await import("@/lib/evidence-api");
      const result = await searchEvidence(project.id, task.title, "keyword");
      return result.hits.slice(0, 3).map((hit) => ({ ...hit, params: evidenceParams(hit) }));
    },
    enabled: false,
    gcTime: 0,
  });
  return (
    <div className="workflow-stack task-context">
      <Button
        variant="secondary"
        aria-disabled={evidence.isFetching}
        onClick={() => {
          if (!evidence.isFetching) void evidence.refetch();
        }}
      >
        {evidence.isFetching ? "Searching evidence…" : "Find evidence by task title"}
      </Button>
      {evidence.isError ? (
        <p role="alert">Could not search project evidence.</p>
      ) : (
        evidence.isSuccess && (
          <>
            <p className="workflow-muted">
              {evidence.data.length
                ? "Keyword matches · verify relevance in the original."
                : "No keyword matches for this task title."}
            </p>
            {evidence.data.map((hit, index) => (
              <Link
                key={index}
                className="text-action"
                to={projectPath(project.workspaceId, project.id, "evidence") + "?" + hit.params}
              >
                {hit.title} · v{hit.version}
              </Link>
            ))}
          </>
        )
      )}
      {scope.role === "manager" && <TaskActivity scope={scope} id={task.id} />}
    </div>
  );
}
function TaskActivity({ scope, id }: { scope: ProjectScope; id: string }) {
  const { project } = scope;
  const [expanded, setExpanded] = useState(false);
  const events = useQuery({
    enabled: expanded,
    queryKey: [...projectKey(scope), "task-activity", scope.role],
    queryFn: async ({ signal }) => {
      const { readAudit } = await import("@/lib/audit-api");
      return readAudit(
        project.workspaceId,
        project.id,
        { action: "", actor_id: "", proposal_id: "", from: "", to: "" },
        null,
        signal,
      );
    },
  });
  const related = events.isSuccess
    ? events.data.items
        .filter((e) => e.entityId === id || e.operations.some((op) => op.entityId === id))
        .slice(0, 3)
    : [];
  return (
    <details onToggle={(event) => setExpanded(event.currentTarget.open)}>
      <summary>Recent task activity</summary>
      {events.isError ? (
        <p>Activity unavailable.</p>
      ) : events.isPending ? (
        <p role="status">Loading activity…</p>
      ) : related.length ? (
        <ul>
          {related.map((e) => (
            <li key={e.id}>
              {e.action.replaceAll(/[._]/g, " ")} · <ProjectTime value={e.createdAt} time />
            </li>
          ))}
        </ul>
      ) : (
        <p>No task matches among the latest 20 project events.</p>
      )}
      <Link className="text-action" to={projectPath(project.workspaceId, project.id, "audit")}>
        Open project audit
      </Link>
    </details>
  );
}
