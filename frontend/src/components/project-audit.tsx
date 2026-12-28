import { useInfiniteQuery } from "@tanstack/react-query";
import { ArrowRight, CircleAlert, ListFilter } from "lucide-react";
import { useRef, useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router";
import { ApiError, isResourceId } from "@/lib/api";
import {
  auditActions,
  auditDate,
  readAudit,
  type AuditEvent,
  type AuditFilters,
} from "@/lib/audit-api";
import { assigneesOptions, projectKey, type ProjectScope } from "@/lib/project-queries";
import { humanLabel, operationLabels } from "@/lib/proposal-api";
import { projectPath, proposalPath } from "@/lib/routes";
import { ValueComparison } from "./proposal-comparison";
import { ProjectTime } from "./project-status";
import { Button, Input } from "./ui/controls";
import { ActionFeedback, LoadingState, StateCard } from "./ui/state";

function actionName(value: string) {
  return value === "proposal.applied" ? "Proposal applied" : humanLabel(value);
}

export default function ProjectAudit({ scope }: { scope: ProjectScope }) {
  if (scope.role !== "manager")
    return (
      <StateCard
        icon={CircleAlert}
        title="Audit history is restricted"
        description="Project audit history is available to project managers."
      />
    );
  return <AuthorizedAudit scope={scope} />;
}

function AuthorizedAudit({ scope }: { scope: ProjectScope }) {
  const [params, setParams] = useSearchParams();
  const action = auditActions.find((item) => item === params.get("action")) ?? "";
  const actor = params.get("actor");
  const proposal = params.get("proposal");
  const from = params.get("from") ?? "";
  const to = params.get("to") ?? "";
  const filters: AuditFilters = {
    action,
    actor_id: isResourceId(actor) ? actor.toLowerCase() : "",
    proposal_id: isResourceId(proposal) ? proposal.toLowerCase() : "",
    from: auditDate(from),
    to: auditDate(to, true),
  };
  const { workspaceId, id: projectId } = scope.project;
  const activity = useRef<HTMLHeadingElement>(null);
  const assignees = useInfiniteQuery({
    ...assigneesOptions(scope),
    enabled: scope.project.status !== "archived",
  });
  const actors = new Map(
    (assignees.isSuccess ? assignees.data.pages : [])
      .flatMap((page) => page.items)
      .map(({ id, fullName }) => [id, fullName]),
  );
  actors.set(scope.actorId, actors.get(scope.actorId) ?? "You");
  const entries = useInfiniteQuery({
    queryKey: [...projectKey(scope), "audit", scope.role, filters],
    queryFn: ({ pageParam, signal }) =>
      readAudit(workspaceId, projectId, filters, pageParam, signal),
    initialPageParam: null as string | null,
    getNextPageParam: (last) => last.next ?? undefined,
    refetchOnMount: "always",
  });

  function applyFilters(next: URLSearchParams) {
    activity.current?.focus();
    setParams(next);
  }

  function selectFilter(kind: "actor" | "proposal", id: string) {
    const next = new URLSearchParams(params);
    next.set(kind, id);
    applyFilters(next);
  }

  const denied =
    entries.error instanceof ApiError && [403, 404].includes(entries.error.status ?? 0);
  if (denied)
    return (
      <StateCard
        icon={CircleAlert}
        title="Audit history is unavailable"
        description="Your current project role cannot open this history."
      />
    );
  const rows = entries.data?.pages.flatMap((page) => page.items) ?? [];
  return (
    <div className="project-flow audit-flow">
      <section className="surface workflow-panel" aria-labelledby="audit-filters-title">
        <div className="workflow-heading">
          <h2 id="audit-filters-title">Filter activity</h2>
          <ListFilter size={18} aria-hidden="true" />
        </div>
        <AuditFilterForm
          key={params.toString()}
          initial={params}
          actors={actors}
          onApply={applyFilters}
          loadActors={
            assignees.hasNextPage && !assignees.isFetchingNextPage
              ? () => void assignees.fetchNextPage()
              : undefined
          }
        />
      </section>
      <section className="surface workflow-panel" aria-labelledby="audit-ledger-title">
        <div className="workflow-heading">
          <h2 id="audit-ledger-title" ref={activity} tabIndex={-1}>
            Project activity
          </h2>
        </div>
        {entries.isPending ? (
          <LoadingState label="Loading audit history…" />
        ) : entries.isError && !entries.isFetchNextPageError ? (
          <div className="workflow-stack">
            <ActionFeedback error="Project audit history could not be loaded." />
            <Button variant="secondary" onClick={() => void entries.refetch()}>
              Retry activity
            </Button>
          </div>
        ) : rows.length ? (
          <ol className="audit-ledger">
            {rows.map((entry) => (
              <AuditRow
                entry={entry}
                highlighted={params.get("event") === entry.id}
                actorName={actors.get(entry.actorId)}
                key={entry.id}
                workspaceId={workspaceId}
                projectId={projectId}
                filter={selectFilter}
              />
            ))}
          </ol>
        ) : (
          <p className="workflow-muted">No audit events match these filters.</p>
        )}
        {entries.hasNextPage && (
          <Button
            variant="secondary"
            disabled={entries.isFetchingNextPage}
            onClick={() => void entries.fetchNextPage()}
          >
            {entries.isFetchNextPageError ? "Retry next page" : "Load more activity"}
          </Button>
        )}
      </section>
    </div>
  );
}

function AuditFilterForm({
  initial,
  actors,
  onApply,
  loadActors,
}: {
  initial: URLSearchParams;
  actors: ReadonlyMap<string, string>;
  onApply: (filters: URLSearchParams) => void;
  loadActors?: () => void;
}) {
  const [error, setError] = useState("");
  const [actor, setActor] = useState(initial.get("actor") ?? "");
  const names = [...actors].sort(([, first], [, second]) => first.localeCompare(second));
  const nameCounts = new Map<string, number>();
  for (const [, name] of names) nameCounts.set(name, (nameCounts.get(name) ?? 0) + 1);
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const fields = Object.fromEntries(
      ["action", "proposal", "from", "to"].map((key) => [key, String(data.get(key) ?? "").trim()]),
    );
    fields.actor = actor === "custom" ? String(data.get("actor-id") ?? "").trim() : actor;
    if (
      (fields.actor && !isResourceId(fields.actor)) ||
      (fields.proposal && !isResourceId(fields.proposal))
    ) {
      setError("Enter a valid actor or proposal ID.");
      return;
    }
    if (
      (fields.from && !auditDate(fields.from)) ||
      (fields.to && !auditDate(fields.to)) ||
      (fields.from && fields.to && fields.from > fields.to)
    ) {
      setError("Choose a valid UTC date range with the start on or before the end.");
      return;
    }
    setError("");
    onApply(new URLSearchParams(Object.entries(fields).filter(([, value]) => Boolean(value))));
  }

  return (
    <form className="workflow-stack" onSubmit={submit} onReset={() => setActor("")}>
      <div className="audit-filter-fields">
        <label>
          Action
          <select className="input" name="action" defaultValue={initial.get("action") ?? ""}>
            <option value="">All actions</option>
            {auditActions.map((item) => (
              <option key={item} value={item}>
                {actionName(item)}
              </option>
            ))}
          </select>
        </label>
        <label>
          Actor
          <select
            className="input"
            value={actor}
            onChange={(event) => setActor(event.target.value)}
          >
            <option value="">All actors</option>
            {actor !== "" && actor !== "custom" && !actors.has(actor) && (
              <option value={actor}>Actor ID · {actor.slice(0, 8)}</option>
            )}
            {names.map(([id, name]) => (
              <option key={id} value={id}>
                {nameCounts.get(name) === 1 ? name : name + " · " + id.slice(0, 8)}
              </option>
            ))}
            <option value="custom">Enter actor ID</option>
          </select>
        </label>
        {actor === "custom" && (
          <label>
            Actor ID
            <Input name="actor-id" maxLength={36} required />
          </label>
        )}
        <label>
          Proposal ID
          <Input name="proposal" defaultValue={initial.get("proposal") ?? ""} maxLength={36} />
        </label>
        <label>
          From date (UTC)
          <Input name="from" type="date" defaultValue={initial.get("from") ?? ""} />
        </label>
        <label>
          To date (UTC)
          <Input name="to" type="date" defaultValue={initial.get("to") ?? ""} />
        </label>
      </div>
      {actor === "custom" && (
        <p className="workflow-muted">Find historical actor IDs in the corresponding event.</p>
      )}
      <ActionFeedback error={error} />
      <div className="task-actions">
        <Button type="submit">Apply filters</Button>
        <Button
          variant="secondary"
          type="reset"
          onClick={() => {
            setError("");
            if (initial.size) onApply(new URLSearchParams());
          }}
        >
          Clear filters
        </Button>
        {loadActors && (
          <Button type="button" variant="ghost" onClick={loadActors}>
            Load more actor names
          </Button>
        )}
      </div>
    </form>
  );
}

function AuditRow({
  entry,
  actorName,
  highlighted,
  workspaceId,
  projectId,
  filter,
}: {
  entry: AuditEvent;
  actorName?: string;
  highlighted: boolean;
  workspaceId: string;
  projectId: string;
  filter: (kind: "actor" | "proposal", id: string) => void;
}) {
  const entityTitle =
    entry.after?.title ?? entry.before?.title ?? entry.after?.name ?? entry.before?.name;
  const tasks = projectPath(workspaceId, projectId, "tasks");
  return (
    <li className="audit-row" data-highlighted={highlighted}>
      <details open={highlighted || undefined}>
        <summary>
          <span className="audit-row-title">
            <strong>{actionName(entry.action)}</strong>
            {typeof entityTitle === "string" && <span className="audit-target">{entityTitle}</span>}
            {entry.action === "proposal.applied" && entry.operations.length > 0 && (
              <span className="audit-target">
                {entry.operations.length} {entry.operations.length === 1 ? "change" : "changes"}{" "}
                applied
              </span>
            )}
            <span className="audit-row-byline">
              <span>{actorName ?? "Actor " + entry.actorId.slice(0, 8)}</span>
              <ProjectTime value={entry.createdAt} time />
            </span>
          </span>
          <span className="review-version">
            {entry.beforeVersion !== null && entry.afterVersion !== null
              ? "v" + entry.beforeVersion + " → v" + entry.afterVersion
              : "Project version unavailable"}
          </span>
        </summary>
        <div className="workflow-stack audit-row-detail">
          <dl className="audit-metadata">
            <div>
              <dt>Actor ID</dt>
              <dd>{entry.actorId}</dd>
            </div>
            <div>
              <dt>Entity</dt>
              <dd>{entry.entityId}</dd>
            </div>
            {entry.proposalId && (
              <div>
                <dt>Proposal</dt>
                <dd>{entry.proposalId}</dd>
              </div>
            )}
            {entry.decisionId && (
              <div>
                <dt>Decision</dt>
                <dd>{entry.decisionId}</dd>
              </div>
            )}
          </dl>
          {entry.reason && <p className="review-verbatim">{entry.reason}</p>}
          {(entry.before || entry.after) && (
            <ValueComparison before={entry.before} after={entry.after} afterLabel="After" />
          )}
          {entry.operations.map((operation) => (
            <section className="workflow-stack" key={operation.index}>
              <h3>
                Operation {operation.index + 1} · {operationLabels[operation.kind]}
              </h3>
              {operation.kind === "update_task" || operation.kind === "create_task" ? (
                <Link className="text-action" to={tasks + "?task=" + operation.entityId}>
                  View current task
                </Link>
              ) : (
                <p className="review-version">{operation.entityId}</p>
              )}
              <ValueComparison
                before={operation.before}
                after={operation.after}
                afterLabel="After"
              />
            </section>
          ))}
          <div className="task-actions">
            {entry.action.startsWith("task.") && entry.action !== "task.archived" && (
              <Link className="text-action" to={tasks + "?task=" + entry.entityId}>
                View current task
              </Link>
            )}
            <Button variant="secondary" onClick={() => filter("actor", entry.actorId)}>
              Filter by actor
            </Button>
            {entry.proposalId && (
              <>
                <Button variant="secondary" onClick={() => filter("proposal", entry.proposalId!)}>
                  Filter by proposal
                </Button>
                <Button asChild variant="secondary">
                  <Link to={proposalPath(workspaceId, projectId, entry.proposalId)}>
                    Open proposal <ArrowRight size={15} aria-hidden="true" />
                  </Link>
                </Button>
              </>
            )}
          </div>
        </div>
      </details>
    </li>
  );
}
