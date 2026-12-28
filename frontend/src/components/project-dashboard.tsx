import { useQuery } from "@tanstack/react-query";
import { ArrowRight, CircleAlert } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Link } from "react-router";
import { readTaskImpact } from "@/lib/dependency-api";
import { defaultTaskFilters, taskStatuses, type TaskCounts } from "@/lib/project-api";
import {
  canWriteTasks,
  dashboardOptions,
  projectKey,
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
  const [term, setTerm] = useState("");
  const [search, setSearch] = useState("");
  const latest = useQuery(taskListOptions(scope, { ...defaultTaskFilters, q: search }, null, 8));
  const blockers = useQuery(
    taskListOptions(scope, { ...defaultTaskFilters, status: "blocked" }, null, 3),
  );
  const pending = useQuery(pendingProposalsOptions(scope));
  const activity = useQuery(recentActivityOptions(scope));

  return (
    <div className="engineering-dashboard">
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

        <section className="surface directory" aria-labelledby="work-list-title">
          <div className="directory-heading">
            <div>
              <h2 id="work-list-title">Work list</h2>
              <p className="workflow-muted">{search ? "Search results" : "Recently added tasks"}</p>
            </div>
            <Button asChild variant="secondary">
              <Link to={tasksPath}>
                View tasks <ArrowRight size={15} aria-hidden="true" />
              </Link>
            </Button>
          </div>
          <div className="work-list-content">
            <form
              role="search"
              className="dashboard-search"
              onSubmit={(event) => {
                event.preventDefault();
                setSearch(term.trim());
              }}
            >
              <input
                className="input"
                type="search"
                aria-label="Find a task"
                placeholder="Find a task"
                value={term}
                maxLength={100}
                onChange={(e) => {
                  setTerm(e.target.value);
                  if (!e.target.value) setSearch("");
                }}
              />
              <Button type="submit" variant="secondary">
                Search
              </Button>
            </form>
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
                  <p className="workflow-muted">
                    {search ? "No matching tasks." : "No tasks have been added to this project."}
                  </p>
                )
              }
            </ReadPanel>
          </div>
        </section>
      </div>
      <div className="project-flow">
        {canWriteTasks(role) && (
          <section
            className="surface workflow-panel proposal-preview"
            aria-labelledby="awaiting-title"
          >
            <div className="section-label">
              {role === "manager" ? "Needs your decision" : "Manager review"}
            </div>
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
                    <p>
                      {proposals.items.length}
                      {proposals.next ? "+" : ""}{" "}
                      {proposals.items.length === 1 ? "proposal" : "proposals"} in review
                    </p>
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
        <section className="surface workflow-panel" aria-labelledby="blocker-title">
          <div className="workflow-heading">
            <h2 id="blocker-title">
              Blockers{" "}
              {dashboard.isSuccess && (
                <span className="blocked-total">{dashboard.data.blocked}</span>
              )}
            </h2>
            <Link className="text-action" to={tasksPath + "?status=blocked"}>
              View blocked tasks
            </Link>
          </div>
          <ReadPanel query={blockers} label="blockers">
            {(page) =>
              page.items.length ? (
                <>
                  <ul className="project-read-list">
                    {page.items.map((task) => (
                      <li key={task.id}>
                        <div>
                          <Link
                            aria-label={"Open blocked task " + task.title}
                            className="task-title-link"
                            to={tasksPath + "?task=" + task.id}
                          >
                            {task.title}
                          </Link>
                          <BlockerImpact scope={scope} id={task.id} />
                        </div>
                        <Link
                          className="text-action"
                          aria-label={"Inspect impact of " + task.title}
                          to={
                            projectPath(project.workspaceId, project.id, "dependencies") +
                            "?task=" +
                            task.id
                          }
                        >
                          Inspect <ArrowRight size={14} aria-hidden="true" />
                        </Link>
                      </li>
                    ))}
                  </ul>
                  <p className="workflow-muted">
                    {page.next && "Showing three recent blockers. "}Potential impact is not a
                    confirmed delay.
                  </p>
                </>
              ) : (
                <p className="workflow-muted">No tasks marked blocked.</p>
              )
            }
          </ReadPanel>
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
                        <Link
                          className="task-title-link"
                          to={
                            projectPath(project.workspaceId, project.id, "audit") +
                            "?event=" +
                            event.id
                          }
                        >
                          {activityLabel(event.action)}
                          {event.title && <span className="activity-title"> · {event.title}</span>}
                        </Link>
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
    </div>
  );
}

function BlockerImpact({ scope, id }: { scope: ProjectScope; id: string }) {
  const query = useQuery({
    queryKey: [...projectKey(scope), "impact", id],
    queryFn: ({ signal }) => readTaskImpact(scope.project.id, id, signal),
    enabled: scope.project.status !== "archived",
  });
  return (
    <p className="workflow-muted">
      {query.isFetching
        ? "Checking impact…"
        : query.isSuccess &&
            query.data.version !== null &&
            query.data.version === scope.project.version
          ? query.data.downstream +
            " downstream · " +
            query.data.potential +
            " potentially affected"
          : "Impact unavailable"}
    </p>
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
          <strong>{total}</strong> {total === 1 ? "task" : "tasks"}
        </p>
        {total > 0 && (
          <Status tone={counts.completed === total ? "active" : "neutral"}>
            {Math.round((100 * counts.completed) / total)}% completed
          </Status>
        )}
      </div>
      {total > 0 && (
        <div
          className="distribution-bar"
          role="img"
          aria-label={
            "Task distribution: " +
            taskStatuses.map((status) => counts[status] + " " + status.replace("_", " ")).join(", ")
          }
        >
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
            <Link to={tasksPath + "?status=" + status}>
              <TaskStatusBadge status={status} />
              <strong className="font-mono">{counts[status]}</strong>
              <span className="sr-only">{counts[status] === 1 ? "task" : "tasks"}</span>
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
