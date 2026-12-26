import { useQuery } from "@tanstack/react-query";
import { ArrowRight, CircleAlert } from "lucide-react";
import type { ReactNode } from "react";
import { Link } from "react-router";
import { statusLabels, taskStatuses, type TaskCounts } from "@/lib/project-api";
import {
  canWriteTasks,
  dashboardOptions,
  pendingProposalsOptions,
  recentActivityOptions,
  taskListOptions,
  type ProjectScope,
} from "@/lib/project-queries";
import { projectPath, proposalPath } from "@/lib/routes";
import { ProjectStatusBadge, ProjectTime, TaskStatusBadge } from "./project-status";
import { Button } from "./ui/controls";
import { LoadingState, Status } from "./ui/state";

export function ProjectDashboard({ scope }: { scope: ProjectScope }) {
  const { project, role } = scope;
  const tasksPath = projectPath(project.workspaceId, project.id, "tasks");
  const dashboard = useQuery(dashboardOptions(scope));
  const latest = useQuery(taskListOptions(scope, undefined, null, 5));
  const pending = useQuery(pendingProposalsOptions(scope));
  const activity = useQuery(recentActivityOptions(scope));

  return (
    <div className="project-flow">
      <section className="surface workflow-panel" aria-labelledby="execution-title">
        <div className="workflow-heading">
          <h2 id="execution-title">Task progress</h2>
          <ProjectStatusBadge status={project.status} />
        </div>
        <div className="project-metadata">
          <span>
            Plan{" "}
            <strong className="font-mono">
              {project.version === null ? "version unavailable" : "v" + project.version}
            </strong>
          </span>
          <span>
            Project updated <ProjectTime value={project.updatedAt} />
          </span>
        </div>
        <ReadPanel query={dashboard} label="task progress">
          {(counts) => <StatusDistribution counts={counts} tasksPath={tasksPath} />}
        </ReadPanel>
      </section>

      {canWriteTasks(role) && (
        <section
          className="surface workflow-panel proposal-preview"
          aria-labelledby="awaiting-title"
        >
          <div className="workflow-heading">
            <h2 id="awaiting-title">Awaiting review</h2>
            <Button asChild variant="secondary">
              <Link to={proposalPath(project.workspaceId, project.id)}>
                Open proposal queue <ArrowRight size={14} aria-hidden="true" />
              </Link>
            </Button>
          </div>
          <ReadPanel query={pending} label="pending proposals">
            {(proposals) =>
              proposals.items.length ? (
                <>
                  <ul className="project-read-list">
                    {proposals.items.map((proposal) => (
                      <li key={proposal.id}>
                        <Link
                          className="task-title-link"
                          to={proposalPath(project.workspaceId, project.id, proposal.id)}
                        >
                          {proposal.title}
                        </Link>
                        <ProjectTime value={proposal.updatedAt} />
                      </li>
                    ))}
                  </ul>
                  {proposals.next && (
                    <p className="workflow-muted">
                      More proposals are available in the review queue.
                    </p>
                  )}
                </>
              ) : (
                <p className="workflow-muted">No proposals are awaiting review.</p>
              )
            }
          </ReadPanel>
        </section>
      )}

      <section className="surface directory" aria-labelledby="work-list-title">
        <div className="directory-heading">
          <div>
            <h2 id="work-list-title">Work list</h2>
            <p className="workflow-muted">Recently added tasks</p>
          </div>
          <Button asChild variant="secondary">
            <Link to={tasksPath}>
              View tasks <ArrowRight size={15} aria-hidden="true" />
            </Link>
          </Button>
        </div>
        <div className="work-list-content">
          <ReadPanel query={latest} label="recent tasks">
            {(tasks) =>
              tasks.items.length ? (
                <ul className="project-read-list">
                  {tasks.items.map((task) => (
                    <li key={task.id}>
                      <Link className="task-title-link" to={tasksPath + "?task=" + task.id}>
                        {task.title}
                      </Link>
                      <TaskStatusBadge status={task.status} />
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="workflow-muted">No tasks have been added to this project.</p>
              )
            }
          </ReadPanel>
        </div>
      </section>

      {role === "manager" && (
        <section className="surface workflow-panel" aria-labelledby="activity-title">
          <div className="workflow-heading">
            <h2 id="activity-title">Recent activity</h2>
            <Button asChild variant="secondary">
              <Link to={projectPath(project.workspaceId, project.id, "audit")}>
                Open audit history <ArrowRight size={14} aria-hidden="true" />
              </Link>
            </Button>
          </div>
          <ReadPanel query={activity} label="recent activity">
            {(events) =>
              events.items.length ? (
                <ul className="project-read-list">
                  {events.items.map((event) => (
                    <li key={event.id}>
                      <span>
                        {activityLabel(event.action)}
                        {event.title && <span className="activity-title"> · {event.title}</span>}
                      </span>
                      <ProjectTime value={event.createdAt} time />
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="workflow-muted">No project activity has been recorded.</p>
              )
            }
          </ReadPanel>
        </section>
      )}
    </div>
  );
}

const activityLabels: Record<string, string> = {
  "project.created": "Project created",
  "project.updated": "Project updated",
  "task.created": "Task added",
  "task.updated": "Task updated",
  "task.archived": "Task archived",
  "task.assignment_cleared": "Task assignment cleared",
  "proposal.created": "Proposal created",
  "proposal.validated": "Proposal validated",
  "proposal.submitted": "Proposal submitted",
  "proposal.applied": "Proposal applied",
  "proposal.changes_requested": "Proposal changes requested",
};

function activityLabel(action: string) {
  const label = action.replaceAll(/[._]/g, " ");
  return activityLabels[action] ?? label.charAt(0).toUpperCase() + label.slice(1);
}

function StatusDistribution({ counts, tasksPath }: { counts: TaskCounts; tasksPath: string }) {
  const total = counts.total_active_tasks;
  return (
    <div className="status-distribution">
      <div className="workflow-heading">
        <p className="task-total">
          <strong>{total}</strong> unarchived {total === 1 ? "task" : "tasks"}
        </p>
        {counts.blocked > 0 && <Status tone="attention">{counts.blocked} blocked</Status>}
      </div>
      {total > 0 && (
        <div className="distribution-bar" aria-hidden="true">
          {taskStatuses
            .filter((status) => counts[status] > 0)
            .map((status) => (
              <span
                className={"distribution-" + status}
                key={status}
                style={{ flexGrow: counts[status] }}
              />
            ))}
        </div>
      )}
      <ul className="distribution-legend">
        {taskStatuses.map((status) => (
          <li key={status}>
            <Link
              to={tasksPath + "?status=" + status}
              aria-label={`${statusLabels[status]} tasks (${counts[status]})`}
            >
              <TaskStatusBadge status={status} />
              <strong className="font-mono">{counts[status]}</strong>
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}

function ReadPanel<T>({
  query,
  label,
  children,
}: {
  query: { isPending: boolean; isError: boolean; data: T | undefined; refetch: () => unknown };
  label: string;
  children: (data: T) => ReactNode;
}) {
  if (query.isPending) return <LoadingState label={`Loading ${label}…`} />;
  if (query.isError || query.data === undefined) {
    return (
      <div className="workflow-heading">
        <p role="alert" className="inline-error">
          <CircleAlert size={16} aria-hidden="true" /> Could not load {label}.
        </p>
        <Button variant="secondary" onClick={() => void query.refetch()}>
          Try again
        </Button>
      </div>
    );
  }
  return children(query.data);
}
