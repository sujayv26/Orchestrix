import { useInfiniteQuery } from "@tanstack/react-query";
import { ArrowRight, CircleAlert, ListFilter } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router";
import { ApiError, isResourceId } from "@/lib/api";
import {
  auditActions,
  auditDate,
  readAudit,
  type AuditEvent,
  type AuditFilters,
} from "@/lib/audit-api";
import { projectKey, type ProjectScope } from "@/lib/project-queries";
import { humanLabel, operationLabels } from "@/lib/proposal-api";
import { proposalPath } from "@/lib/routes";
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
  const entries = useInfiniteQuery({
    queryKey: [...projectKey(scope), "audit", scope.role, filters],
    queryFn: ({ pageParam, signal }) =>
      readAudit(workspaceId, projectId, filters, pageParam, signal),
    initialPageParam: null as string | null,
    getNextPageParam: (last) => last.next ?? undefined,
    refetchOnMount: "always",
  });

  function selectFilter(kind: "actor" | "proposal", id: string) {
    const next = new URLSearchParams(params);
    next.set(kind, id);
    setParams(next);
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
        <AuditFilterForm key={params.toString()} initial={params} onApply={setParams} />
      </section>
      <section className="surface workflow-panel" aria-labelledby="audit-ledger-title">
        <div className="workflow-heading">
          <h2 id="audit-ledger-title">Project activity</h2>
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
  onApply,
}: {
  initial: URLSearchParams;
  onApply: (filters: URLSearchParams) => void;
}) {
  const [error, setError] = useState("");
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const fields = Object.fromEntries(
      ["action", "actor", "proposal", "from", "to"].map((key) => [
        key,
        String(data.get(key) ?? "").trim(),
      ]),
    );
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
    <form className="workflow-stack" onSubmit={submit}>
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
          Actor ID
          <Input name="actor" defaultValue={initial.get("actor") ?? ""} maxLength={36} />
        </label>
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
      </div>
    </form>
  );
}

function AuditRow({
  entry,
  workspaceId,
  projectId,
  filter,
}: {
  entry: AuditEvent;
  workspaceId: string;
  projectId: string;
  filter: (kind: "actor" | "proposal", id: string) => void;
}) {
  return (
    <li className="audit-row">
      <details>
        <summary>
          <span className="audit-row-title">
            <strong>{actionName(entry.action)}</strong>
            <ProjectTime value={entry.createdAt} time />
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
              <dt>Actor</dt>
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
              <p className="review-version">{operation.entityId}</p>
              <ValueComparison
                before={operation.before}
                after={operation.after}
                afterLabel="After"
              />
            </section>
          ))}
          <div className="task-actions">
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
