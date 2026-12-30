import { useMutation, useQuery } from "@tanstack/react-query";
import {
  ArrowRight,
  ArrowUpRight,
  BookOpen,
  ChartNoAxesCombined,
  RefreshCw,
  Send,
} from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";
import { actionError, ApiError } from "@/lib/api";
import { ExecutionTimeline } from "./execution";
import { originalOptions } from "@/lib/evidence-queries";
import { askProject, getReport, type Summary, type Answer } from "@/lib/intelligence-api";
import { statusLabels } from "@/lib/project-api";
import { projectKey, type ProjectScope } from "@/lib/project-queries";
import { projectPath } from "@/lib/routes";
import { GitHubProvenance, OriginalEvidenceText } from "./evidence-original";
import { ProjectTime } from "./project-status";
import { Button } from "./ui/controls";
import { Dialog } from "./ui/dialog";
import { ActionFeedback, LoadingState, Status } from "./ui/state";
import "./intelligence.css";

type Scope = { scope: ProjectScope };
type Citation = Summary["evidence"][number];
function destination({ project }: ProjectScope, section: string) {
  return projectPath(project.workspaceId, project.id, section);
}
function Inspect({ scope, source }: { source: Citation } & Scope) {
  const query = useQuery(originalOptions(scope, source.documentId, source.versionId));
  if (query.isFetching) return <LoadingState label="Checking source access…" />;
  const data = query.data;
  if (
    query.error ||
    !data ||
    data.number !== source.version ||
    Array.from(data.content)
      .slice(source.start ?? 0, source.end ?? 0)
      .join("") !== source.excerpt
  )
    return (
      <ActionFeedback error="This citation is unavailable. Refresh the report to check access." />
    );
  return (
    <div className="workflow-stack evidence-inspector">
      <Status tone="active">Pinned v{source.version}</Status>
      {data.github && <GitHubProvenance source={data.github} />}
      <OriginalEvidenceText content={data.content} start={source.start} end={source.end} />
    </div>
  );
}
function Sources({ scope, items }: Scope & { items: Citation[] }) {
  return (
    <div className="intel-sources">
      {items.map((source) => {
        const title = source.github
          ? source.github.repository + " #" + source.github.number
          : source.title;
        return (
          <Dialog
            key={source.versionId}
            title="Inspect citation"
            description={title}
            placement="right"
            className="evidence-drawer"
            trigger={
              <button type="button" className="intel-source">
                <BookOpen size={16} aria-hidden="true" />
                <span>
                  {title} · v{source.version}
                </span>
                <ArrowUpRight size={16} aria-hidden="true" />
              </button>
            }
          >
            <Inspect scope={scope} source={source} />
          </Dialog>
        );
      })}
    </div>
  );
}

function Paths({
  scope,
  items,
  total,
}: Scope & { items: Summary["impacts"]; total: number | null }) {
  if (!items.length) return null;
  return (
    <div className="intel-paths">
      {items.map(({ path, task, risk }) => (
        <div key={task.id} className="intel-path">
          <ol aria-label={"Path to " + task.title}>
            {path.map((node, index) => (
              <li key={node.id}>
                {index > 0 && <ArrowRight size={14} aria-hidden="true" />}
                <Link to={destination(scope, "tasks") + "?task=" + node.id}>{node.title}</Link>
              </li>
            ))}
          </ol>
          <span className="workflow-muted">
            {risk === "potential" ? "Potential impact" : "Structural only"}
          </span>
        </div>
      ))}
      {total !== null && items.length < total && (
        <p>
          Showing {items.length} of {total} downstream tasks.
        </p>
      )}
      <p className="workflow-muted">
        Schedule not assessed. No delay is inferred from dependencies.
      </p>
    </div>
  );
}
function Activity({ items }: { items: NonNullable<Summary["activity"]> }) {
  return (
    <div className="intel-activity">
      {items.length === 0 && <p>No recorded project events this week.</p>}
      {items.map((row) => (
        <div key={row.action}>
          <span>{row.action.replace(/^github\./, "GitHub ").replaceAll(/[._]/g, " ")}</span>
          <ProjectTime value={row.latest} />
          <strong>{row.count}</strong>
        </div>
      ))}
    </div>
  );
}
function ResponsePanel({ scope, answer }: Scope & { answer: Answer }) {
  const task = answer.tasks[0];
  return (
    <section className="intel-answer workflow-stack" aria-label="Project answer">
      <div className="intel-line">
        <h3>
          {
            {
              answered: "Project answer",
              clarify: "Clarification needed",
              restricted: "Access limited",
              insufficient: "Insufficient evidence",
            }[answer.outcome]
          }
        </h3>
        <span className="workflow-muted">
          Plan v{answer.version} · <ProjectTime time value={answer.asOf} />
        </span>
      </div>
      <p className="workflow-muted">{answer.question}</p>
      <p>{answer.explanation}</p>
      {answer.tasks.map((item) => (
        <Link
          key={item.id}
          className="text-action"
          to={destination(scope, "tasks") + "?task=" + item.id}
        >
          {item.title} · {statusLabels[item.status]}
        </Link>
      ))}
      <Paths scope={scope} items={answer.impacts} total={answer.downstream} />
      {task && (
        <Link className="text-action" to={destination(scope, "dependencies") + "?task=" + task.id}>
          Explore dependencies for {task.title}
        </Link>
      )}
      {answer.activity && <Activity items={answer.activity} />}
      {answer.kind === "reviews" && answer.outcome === "answered" && (
        <Link className="text-action" to={destination(scope, "proposals")}>
          Open proposals
        </Link>
      )}
      {answer.evidence.length > 0 ? (
        <>
          <h4>Related evidence</h4>
          <Sources scope={scope} items={answer.evidence} />
        </>
      ) : (
        task && (
          <p className="workflow-muted">
            Official records only. No matching evidence was retrieved.
          </p>
        )
      )}
    </section>
  );
}
function Questions({ scope, report }: Scope & { report: Summary }) {
  const [question, setQuestion] = useState("");
  const query = useMutation({
    mutationFn: (value: string) => askProject(scope.project.id, value),
    retry: false,
    gcTime: 0,
  });
  const first = report.blockers[0];
  const suggestions = [
    "Which tasks are blocked?",
    ...(first ? ["What happens if " + first.title + " remains blocked?"] : []),
    ...(report.issues ? ["Which GitHub issues support this assessment?"] : []),
    ...(report.reviews !== null ? ["What proposals require review?"] : []),
    ...(report.activity ? ["What changed this week?"] : []),
  ].filter((item) => item.length <= 256);
  return (
    <section className="surface workflow-panel intel-ask">
      <div className="intel-line">
        <h2>
          <label htmlFor="project-question">Ask about this project</label>
        </h2>
        <Status>Offline mock</Status>
      </div>
      <form
        onSubmit={(event) => {
          event.preventDefault();
          if (question.trim() && !query.isPending) query.mutate(question.trim());
        }}
      >
        <textarea
          className="input"
          rows={1}
          onKeyDown={(event) => {
            if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
              event.preventDefault();
              event.currentTarget.form?.requestSubmit();
            }
          }}
          id="project-question"
          autoComplete="off"
          placeholder="Which tasks are blocked?"
          value={question}
          maxLength={256}
          onChange={(e) => setQuestion(e.target.value)}
          disabled={query.isPending}
        />
        <Button type="submit" disabled={!question.trim() || query.isPending}>
          Ask <Send size={15} aria-hidden="true" />
        </Button>
      </form>
      <div className="intel-prompts">
        {suggestions.map((item) => (
          <button
            type="button"
            key={item}
            disabled={query.isPending}
            onClick={() => {
              setQuestion(item);
              query.mutate(item);
            }}
          >
            {item}
          </button>
        ))}
      </div>
      <p className="workflow-muted">
        Offline interpretation · Answers use official records and keyword matches. Use exact task
        titles.
      </p>
      <div className="intel-result">
        <div aria-live="polite">
          {query.isPending ? (
            <LoadingState label="Checking project records…" />
          ) : query.error ? (
            <>
              <ActionFeedback error={actionError(query.error)} />
              <Button variant="secondary" onClick={() => query.mutate(query.variables)}>
                Retry question
              </Button>
            </>
          ) : (
            query.data && (
              <>
                {query.data.version !== report.version && (
                  <Status tone="attention">Plan version changed. Refresh the report.</Status>
                )}
                <ResponsePanel scope={scope} answer={query.data} />
              </>
            )
          )}
        </div>
        <ExecutionTimeline
          run={query.error instanceof ApiError ? query.error.workflow : query.data?.workflow}
        />
      </div>
    </section>
  );
}
function Overview({ scope, report }: Scope & { report: Summary }) {
  const total = report.distribution.reduce((n, item) => n + item.total, 0);
  return (
    <div className="intel-grid">
      <section className="surface workflow-panel">
        <div className="intel-line">
          <h2>Task status</h2>
          <strong>{total} tasks</strong>
        </div>
        {total > 0 ? (
          <div aria-hidden="true" className="intel-meter">
            {report.distribution.map((item) => (
              <span data-stage={item.status} key={item.status} style={{ flex: item.total }} />
            ))}
          </div>
        ) : (
          <p>No active tasks yet.</p>
        )}
        <dl className="intel-counts">
          {report.distribution.map((item) => (
            <div key={item.status}>
              <dt>
                <i data-stage={item.status} />
                {statusLabels[item.status]}
              </dt>
              <dd>{item.total}</dd>
            </div>
          ))}
        </dl>
        {report.reviews !== null && (
          <Link className="text-action" to={destination(scope, "proposals")}>
            {report.reviews} proposals in review
          </Link>
        )}
      </section>
      <section className="surface workflow-panel">
        <div className="intel-line">
          <h2>Blocker impact</h2>
          <ChartNoAxesCombined size={20} aria-hidden="true" />
        </div>
        {report.blockers.length === 0 ? (
          <p>No tasks are marked blocked.</p>
        ) : (
          <>
            <p>
              <strong>{report.downstream}</strong> unique downstream ·{" "}
              <strong>{report.potential}</strong> potentially affected
            </p>
            <div className="intel-prompts">
              {report.blockers.map((task) => (
                <Link key={task.id} to={destination(scope, "dependencies") + "?task=" + task.id}>
                  {task.title}
                  <ArrowUpRight size={15} aria-hidden="true" />
                </Link>
              ))}
            </div>
            {report.blockers.length === 20 && (
              <span className="workflow-muted">Showing up to 20 blockers.</span>
            )}
            <Paths scope={scope} items={report.impacts} total={report.downstream} />
          </>
        )}
        <Link className="text-action" to={destination(scope, "dependencies")}>
          Open dependency explorer
        </Link>
      </section>
      <section className="surface workflow-panel">
        <h2>Evidence sources</h2>
        <Link className="text-action" to={destination(scope, "evidence")}>
          Project notes · {report.notes}
        </Link>
        {report.issues && (
          <div className="workflow-stack">
            <Link className="text-action" to={destination(scope, "github")}>
              GitHub issues · {report.issues.open} open · {report.issues.closed} closed
            </Link>
            <p className="workflow-muted">
              {report.issues.sync ? (
                <>
                  Last sync <ProjectTime time value={report.issues.sync} />
                  {report.issues.more ? " · More pages available" : ""}
                </>
              ) : (
                "No successful sync yet"
              )}
            </p>
          </div>
        )}
        {report.evidence.length > 0 ? (
          <>
            <h3>Blocker matches</h3>
            <Sources scope={scope} items={report.evidence} />
          </>
        ) : (
          <p className="workflow-muted">No matching blocker citations.</p>
        )}
      </section>
      {report.activity && (
        <section className="surface workflow-panel">
          <div className="intel-line">
            <h2>Weekly activity</h2>
            <Status>Manager</Status>
          </div>
          <p className="workflow-muted">
            Events since <ProjectTime time value={report.weekStart} /> · Latest date and count
          </p>
          <Activity items={report.activity} />
          <Link className="text-action" to={destination(scope, "audit")}>
            View audit history
          </Link>
        </section>
      )}
    </div>
  );
}
export default function Intelligence({ scope }: Scope) {
  const query = useQuery({
    queryKey: [...projectKey(scope), "intelligence", scope.role],
    queryFn: ({ signal }) => getReport(scope.project.id, signal),
    gcTime: 0,
    staleTime: 0,
    retry: false,
    refetchOnWindowFocus: false,
  });
  if (query.isFetching) return <LoadingState label="Reading the official plan…" />;
  if (!query.data || query.error)
    return (
      <div className="workflow-stack">
        <ActionFeedback error="The project report is unavailable. Check project access and graph limits." />
        <Button variant="secondary" onClick={() => void query.refetch()}>
          Retry report
        </Button>
      </div>
    );
  const report = query.data;
  return (
    <div className="project-flow intelligence">
      <div className="intel-line">
        <div className="intel-line">
          <Status tone="active">Official plan v{report.version}</Status>
          <span className="workflow-muted">
            As of <ProjectTime time value={report.asOf} />
          </span>
        </div>
        <Button variant="secondary" onClick={() => void query.refetch()}>
          <RefreshCw size={15} aria-hidden="true" />
          Refresh report
        </Button>
      </div>
      <Questions scope={scope} report={report} />
      <Overview scope={scope} report={report} />
      <ExecutionTimeline run={report.workflow} collapsed />
    </div>
  );
}
