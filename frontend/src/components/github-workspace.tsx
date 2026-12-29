import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowUpRight, CircleDot, Download, GitBranch, ShieldCheck } from "lucide-react";
import { useState } from "react";
import { actionError } from "@/lib/api";
import {
  type Binding,
  getBinding,
  getIssue,
  getIssues,
  runImport,
  setBinding,
} from "@/lib/github-api";
import { projectKey, type ProjectScope } from "@/lib/project-queries";
import { useAction } from "@/lib/use-action";
import { ProjectTime } from "./project-status";
import { Button } from "./ui/controls";
import { Dialog } from "./ui/dialog";
import { ActionFeedback, LoadingState, StateCard, Status } from "./ui/state";
import "./github.css";

function sourceKey(scope: ProjectScope) {
  return [...projectKey(scope), "github"];
}

function Failure({ error, retry }: { error: unknown; retry: () => void }) {
  return (
    <div className="workflow-stack">
      <ActionFeedback error={actionError(error)} />
      <div>
        <Button variant="secondary" onClick={retry}>
          Retry
        </Button>
      </div>
    </div>
  );
}

export default function GitHubWorkspace({ scope }: { scope: ProjectScope }) {
  const status = useQuery({
    queryKey: sourceKey(scope),
    queryFn: ({ signal }) => getBinding(scope.project.id, signal),
    gcTime: 0,
  });
  if (status.isPending) return <LoadingState label="Checking repository access…" />;
  if (status.isError) return <Failure error={status.error} retry={() => void status.refetch()} />;
  if (!status.data)
    return (
      <StateCard
        icon={GitBranch}
        title="GitHub import unavailable"
        description="No repository is enabled for your account in this project. Ask your workspace administrator to confirm access."
      >
        <Button
          variant="secondary"
          disabled={status.isFetching}
          onClick={() => void status.refetch()}
        >
          Check again
        </Button>
      </StateCard>
    );
  return (
    <Repository
      key={status.data.connection ?? status.data.repositoryId}
      scope={scope}
      binding={status.data}
    />
  );
}

type Props = { scope: ProjectScope; binding: Binding };
type Receipt = Awaited<ReturnType<typeof runImport>>;

function Repository({ scope, binding }: Props) {
  const client = useQueryClient();
  const { project } = scope;
  const action = useAction(scope.actorId, project.workspaceId);
  const [operation, setOperation] = useState("");
  const [receipt, setReceipt] = useState<Receipt>();
  const [confirm, setConfirm] = useState(false);
  const [retry, setRetry] = useState<{ page: number; id: string } | null>(null);
  const connected = binding.connection !== null;
  const key = sourceKey(scope);
  function change(kind: "verify" | "connect" | "disconnect") {
    setOperation(
      kind === "verify"
        ? "Verifying access…"
        : kind === "connect"
          ? "Connecting…"
          : "Disconnecting…",
    );
    setConfirm(false);
    void action.run(
      async () => {
        const next = await setBinding(project.id, binding, kind);
        await client.cancelQueries({ queryKey: key });
        client.setQueryData(key, next);
        if (kind === "verify") void client.invalidateQueries({ queryKey: [...key, "issues"] });
      },
      kind === "verify" ? "Repository and issue access verified." : "",
    );
  }
  function start(page: number) {
    const connection = binding.connection;
    if (!connection) return;
    setOperation("Importing issues…");
    setReceipt(undefined);
    const attempt = retry?.page === page ? retry : { page, id: crypto.randomUUID() };
    setRetry(attempt);
    void action.run(async () => {
      const result = await runImport(project.id, connection, page, attempt.id);
      setRetry(null);
      setReceipt(result);
      await client.invalidateQueries({ queryKey: [...key, "issues"] });
    });
  }
  return (
    <div className="project-flow github-flow">
      <section className="surface workflow-panel" aria-label="Repository connection">
        <div className="github-line">
          <div className="github-identity">
            <span className="github-symbol">
              <GitBranch aria-hidden="true" size={21} />
            </span>
            <div>
              <p className="section-label">
                {binding.simulated
                  ? "Synthetic repository · Offline demo"
                  : "Authorized repository"}
              </p>
              <h2>{binding.repository}</h2>
            </div>
          </div>
          <Status tone={connected ? "active" : "neutral"}>
            {connected ? "Connected" : "Not connected"}
          </Status>
        </div>
        <p className="workflow-muted">
          Read-only access. Imports save issue snapshots here. They never change GitHub or the
          official plan.
        </p>
        <div className="github-actions">
          {!connected && binding.canConfigure && (
            <Button disabled={action.pending} onClick={() => change("connect")}>
              Connect repository
            </Button>
          )}
          {connected && binding.canImport && (
            <Button disabled={action.pending} onClick={() => start(1)}>
              <Download size={16} aria-hidden="true" />
              Import issues
            </Button>
          )}
          {binding.canImport && (
            <Button variant="secondary" disabled={action.pending} onClick={() => change("verify")}>
              <ShieldCheck size={16} aria-hidden="true" />
              Verify access
            </Button>
          )}
          <Button
            variant="ghost"
            disabled={action.pending}
            onClick={() => {
              setOperation("Refreshing…");
              void action.run(() => client.invalidateQueries({ queryKey: key }));
            }}
          >
            Refresh
          </Button>
          {connected && binding.canConfigure && (
            <Dialog
              open={confirm}
              onOpenChange={setConfirm}
              trigger={
                <Button disabled={action.pending} variant="ghost">
                  Disconnect
                </Button>
              }
              title="Disconnect repository?"
              description="This hides imported snapshots for everyone in this project. Reconnecting the same repository restores access."
            >
              <Button onClick={() => change("disconnect")}>Confirm disconnect</Button>
            </Dialog>
          )}
        </div>
        {!connected && !binding.canConfigure && (
          <p className="workflow-muted">A workspace administrator can connect this repository.</p>
        )}
        {connected && binding.canImport && (
          <p className="workflow-muted">
            Up to 50 entries per batch, newest first. Existing snapshots and pull requests are
            skipped.
          </p>
        )}
        {action.pending && <p role="status">{operation}</p>}
        <ActionFeedback error={action.error} success={action.success} />
        {action.error && retry && (
          <div>
            <Button variant="secondary" onClick={() => start(retry.page)}>
              Retry import
            </Button>
          </div>
        )}
        {receipt && (
          <div className="github-line github-receipt">
            <p role="status">
              {receipt.imported} imported · {receipt.skipped} skipped · {receipt.scanned} scanned{" "}
              <span className="workflow-muted">
                {" "}
                on <ProjectTime time value={receipt.when} />
              </span>
            </p>
            {receipt.next !== null && (
              <Button
                variant="secondary"
                disabled={action.pending}
                onClick={() => start(receipt.next!)}
              >
                Import next batch
              </Button>
            )}
          </div>
        )}
      </section>
      {connected && <IssueList scope={scope} binding={binding} blocked={Boolean(action.error)} />}
    </div>
  );
}

function IssueList({ scope, binding, blocked }: Props & { blocked: boolean }) {
  const [state, setState] = useState("");
  const [cursor, setCursor] = useState<string | null>(null);
  const issues = useQuery({
    queryKey: [...sourceKey(scope), "issues", binding.connection, state, cursor],
    queryFn: ({ signal }) => getIssues(scope.project.id, state, cursor, signal),
    gcTime: 0,
  });
  return (
    <section className="surface workflow-panel" aria-labelledby="github-list">
      <div className="github-line">
        <h2 id="github-list">Imported issues</h2>
        <label className="github-filter">
          State
          <select
            className="input"
            value={state}
            onChange={(event) => {
              setCursor(null);
              setState(event.target.value);
            }}
          >
            <option value="">All states</option>
            <option value="open">Open</option>
            <option value="closed">Closed</option>
          </select>
        </label>
      </div>
      {blocked ? (
        <p className="workflow-muted">Resolve the connection error above to view issues.</p>
      ) : issues.isPending ? (
        <LoadingState label="Loading imported issues…" />
      ) : issues.isError ? (
        <Failure error={issues.error} retry={() => void issues.refetch()} />
      ) : !issues.data.items.length ? (
        <p className="workflow-muted">
          {state ? "No imported issues match this state." : "No issues imported yet."}
        </p>
      ) : (
        <ul className="github-list">
          {issues.data.items.map((row) => (
            <li key={row.id}>
              <Dialog
                placement="right"
                title={"Issue #" + row.number}
                description={binding.repository}
                trigger={
                  <button type="button" className="github-row">
                    <CircleDot size={17} aria-hidden="true" />
                    <span>
                      <strong dir="auto">{row.title}</strong>
                      <small>
                        #{row.number} · Imported <ProjectTime value={row.imported} />
                      </small>
                    </span>
                    <Status tone={row.state === "open" ? "active" : "neutral"}>
                      {row.state === "open" ? "Open" : "Closed"}
                    </Status>
                  </button>
                }
              >
                <IssueDetail scope={scope} binding={binding} issueId={row.id} />
              </Dialog>
            </li>
          ))}
        </ul>
      )}
      <div className="github-actions">
        {cursor && (
          <Button variant="ghost" onClick={() => setCursor(null)}>
            First page
          </Button>
        )}
        {!blocked && issues.isSuccess && issues.data.next && (
          <Button variant="secondary" onClick={() => setCursor(issues.data.next)}>
            Next page
          </Button>
        )}
      </div>
    </section>
  );
}

function IssueDetail({ scope, binding, issueId }: Props & { issueId: string }) {
  const query = useQuery({
    queryKey: [...sourceKey(scope), "issues", binding.connection, issueId],
    queryFn: ({ signal }) => getIssue(scope.project.id, binding, issueId, signal),
    gcTime: 0,
  });
  if (query.isPending) return <LoadingState label="Checking source access…" />;
  if (query.isError) return <Failure error={query.error} retry={() => void query.refetch()} />;
  const issue = query.data;
  return (
    <div className="workflow-stack github-detail">
      <h3 dir="auto">{issue.title}</h3>
      <dl>
        <dt>State at import</dt>
        <dd>{issue.state}</dd>
        <dt>Labels</dt>
        <dd>{issue.labels.join(", ") || "None"}</dd>
        <dt>Assignees</dt>
        <dd>{issue.assignees.map((login) => "@" + login).join(", ") || "Unassigned"}</dd>
        <dt>Created</dt>
        <dd>
          <ProjectTime time value={issue.created} />
        </dd>
        <dt>Updated</dt>
        <dd>
          <ProjectTime time value={issue.updated} />
        </dd>
        <dt>Imported</dt>
        <dd>
          <ProjectTime time value={issue.imported} />
        </dd>
      </dl>
      <h4>Issue description</h4>
      <p className="github-body" dir="auto">
        {issue.body || "No description provided."}
      </p>
      <div>
        <Button asChild variant="secondary">
          <a href={issue.source} target="_blank" rel="noopener noreferrer">
            Open on GitHub <ArrowUpRight size={16} aria-hidden="true" />
          </a>
        </Button>
      </div>
    </div>
  );
}
