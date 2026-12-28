import { useInfiniteQuery, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, ArrowRight, CircleAlert, FileText, Plus, Search } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router";
import { ApiError, isResourceId } from "@/lib/api";
import { readGraph } from "@/lib/dependency-api";
import {
  canWriteTasks,
  projectKey,
  refreshProjectData,
  type ProjectScope,
} from "@/lib/project-queries";
import {
  canEditProposal,
  humanLabel,
  proposalStates,
  readProposalReview,
  readProposals,
  stateLabels,
  transitionProposal,
  type ProposalReview,
  type ProposalState,
} from "@/lib/proposal-api";
import { proposalPath } from "@/lib/routes";
import { useAction } from "@/lib/use-action";
import { OriginalProposalInput, PinnedEvidence, ProposalComparison } from "./proposal-comparison";
import { ProposalEditor } from "./proposal-editor";
import { ManagerDecision } from "./manager-decision";
import { ProjectTime } from "./project-status";
import { Button, Input } from "./ui/controls";
import { Dialog } from "./ui/dialog";
import { ActionFeedback, LoadingState, StateCard, Status } from "./ui/state";

export function ProposalStatus({ state }: { state: ProposalState }) {
  const tone =
    state === "applied" || state === "validated"
      ? "active"
      : state === "stale" || state === "invalid" || state === "changes_requested"
        ? "attention"
        : state === "in_review"
          ? "pending"
          : "neutral";
  return <Status tone={tone}>{stateLabels[state]}</Status>;
}

export default function ProposalStudio({ scope }: { scope: ProjectScope }) {
  if (!canWriteTasks(scope.role))
    return (
      <StateCard
        icon={CircleAlert}
        title="Proposal access is restricted"
        description="This project role can inspect the committed plan."
      />
    );
  return <AuthorizedStudio key={scope.role} scope={scope} />;
}

function AuthorizedStudio({ scope }: { scope: ProjectScope }) {
  const [params, setParams] = useSearchParams();
  const cursorState = params.get("state");
  const state = proposalStates.find((item) => item === cursorState) ?? "";
  const selected = params.get("proposal");
  const proposalId = isResourceId(selected) ? selected.toLowerCase() : null;
  const [search, setSearch] = useState("");
  const [compose, setCompose] = useState(false);
  const client = useQueryClient();
  const archived = scope.project.status === "archived";
  const projectId = scope.project.id;
  const queue = useInfiniteQuery({
    queryKey: [...projectKey(scope), "proposal-queue", scope.role, state],
    queryFn: ({ signal, pageParam }) => readProposals(projectId, state, pageParam, signal),
    initialPageParam: null as string | null,
    getNextPageParam: (last) => last.next ?? undefined,
  });
  const rows = queue.data?.pages.flatMap((page) => page.items) ?? [];
  const match = search.trim().toLowerCase();
  const visible = rows.filter((item) =>
    [item.title, item.author ?? item.authorId, item.summary, item.id].some((field) =>
      field.toLowerCase().includes(match),
    ),
  );

  function select(proposal: string | null) {
    const next = new URLSearchParams(params);
    if (proposal) next.set("proposal", proposal);
    else next.delete("proposal");
    setParams(next);
  }

  return (
    <div className={"review-layout" + (selected ? " review-selected" : " review-browse")}>
      <section className="surface workflow-panel review-queue" aria-labelledby="queue-heading">
        <div className="workflow-heading">
          <h2 id="queue-heading">Review queue</h2>
          {!archived && (
            <Dialog
              open={compose}
              onOpenChange={setCompose}
              placement="right"
              className="review-drawer"
              title="New proposal draft"
              description="Propose project changes for human review."
              trigger={
                <Button size={selected ? "icon" : "default"} aria-label="New proposal">
                  {!selected && "New proposal"}
                  <Plus size={19} aria-hidden="true" />
                </Button>
              }
            >
              <ProposalEditor
                scope={scope}
                mode="create"
                onSaved={(item) => {
                  setCompose(false);
                  select(item.id);
                  void refreshProjectData(client, scope);
                }}
              />
            </Dialog>
          )}
        </div>
        <label className="review-select">
          Lifecycle state
          <select
            className="input"
            value={state}
            onChange={(event) => {
              const next = new URLSearchParams(params);
              if (event.target.value) next.set("state", event.target.value);
              else next.delete("state");
              setParams(next);
            }}
          >
            <option value="">All states</option>
            {proposalStates.map((item) => (
              <option key={item} value={item}>
                {stateLabels[item]}
              </option>
            ))}
          </select>
        </label>
        <label className="review-select">
          Search loaded proposals
          <span className="review-search">
            <Search size={15} aria-hidden="true" />
            <Input
              type="search"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
            />
          </span>
        </label>
        {match && queue.isSuccess && (
          <p className="workflow-muted review-search-scope" role="status">
            {visible.length} of {rows.length} loaded proposals match.
            {queue.hasNextPage && " Load more proposals to include the next page."}
          </p>
        )}
        {queue.isPending ? (
          <LoadingState label="Loading proposals…" />
        ) : queue.isError && !queue.isFetchNextPageError ? (
          <div className="workflow-stack">
            <ActionFeedback error="The proposal queue is unavailable." />
            <Button variant="secondary" onClick={() => void queue.refetch()}>
              Retry proposals
            </Button>
          </div>
        ) : visible.length ? (
          <ul className="review-queue-list">
            {visible.map((item) => {
              const target = new URLSearchParams(params);
              target.set("proposal", item.id);
              return (
                <li key={item.id}>
                  <Link
                    to={"?" + target}
                    aria-current={item.id === proposalId ? "page" : undefined}
                  >
                    <div className="workflow-heading">
                      <strong>{item.title}</strong>
                      <ArrowRight size={15} aria-hidden="true" />
                    </div>
                    <span className="review-author">{item.author || item.authorId}</span>
                    <div className="review-row-meta">
                      <ProposalStatus state={item.state} />
                      <span className="review-version">v{item.baseVersion}</span>
                    </div>
                  </Link>
                </li>
              );
            })}
          </ul>
        ) : (
          <p className="workflow-muted">
            {match ? "No loaded proposals match this search." : "No proposals in this view."}
          </p>
        )}
        {queue.hasNextPage && (
          <Button
            variant="secondary"
            disabled={queue.isFetchingNextPage}
            onClick={() => void queue.fetchNextPage()}
          >
            {queue.isFetchNextPageError ? "Retry next page" : "Load more proposals"}
          </Button>
        )}
      </section>
      {selected ? (
        <div className="review-content">
          <Button variant="ghost" onClick={() => select(null)}>
            <ArrowLeft size={16} aria-hidden="true" /> Review queue
          </Button>
          {proposalId ? (
            <ProposalDetail
              key={proposalId}
              scope={scope}
              proposalId={proposalId}
              onSelect={select}
            />
          ) : (
            <StateCard
              icon={FileText}
              title="Proposal unavailable"
              description="Choose a proposal from the review queue."
            />
          )}
        </div>
      ) : null}
    </div>
  );
}

function proposalReviewKey(scope: ProjectScope, proposalId: string) {
  return [...projectKey(scope), "proposal-review", scope.role, proposalId] as const;
}

function ProposalDetail({
  scope,
  proposalId,
  onSelect,
}: {
  scope: ProjectScope;
  proposalId: string;
  onSelect: (id: string) => void;
}) {
  const query = useQuery({
    queryKey: proposalReviewKey(scope, proposalId),
    queryFn: ({ signal }) => readProposalReview(scope.project.id, proposalId, signal),
    refetchOnMount: "always",
  });
  if (query.isPending) return <LoadingState label="Loading proposal comparison…" />;
  if (query.isError) {
    const denied = query.error instanceof ApiError && [403, 404].includes(query.error.status ?? 0);
    return (
      <StateCard
        icon={CircleAlert}
        title="Proposal unavailable"
        tone="error"
        description={
          denied
            ? "This project role cannot open the selected proposal or it has been removed."
            : "The comparison could not be loaded."
        }
      >
        {!denied && (
          <Button variant="secondary" onClick={() => void query.refetch()}>
            Retry comparison
          </Button>
        )}
      </StateCard>
    );
  }
  return <ReviewDetails key={proposalId} scope={scope} review={query.data} onSelect={onSelect} />;
}

function ReviewDetails({
  scope,
  review,
  onSelect,
}: {
  scope: ProjectScope;
  review: ProposalReview;
  onSelect: (id: string) => void;
}) {
  const { proposal, decision, projectVersion } = review;
  const canManage = scope.role === "manager" || proposal.authorId === scope.actorId;
  const archived = scope.project.status === "archived";
  const editable = canEditProposal(proposal, scope.actorId, scope.role === "manager", archived);
  const mode = editable ? "edit" : proposal.state === "changes_requested" ? "revision" : "fork";
  const successor =
    canManage &&
    !archived &&
    (proposal.state === "changes_requested" ||
      (proposal.state === "invalid" && Boolean(proposal.submittedAt)));
  const refresh = canManage && !archived && proposal.state === "stale";
  const [editor, setEditor] = useState(false);
  const [notice, setNotice] = useState("");
  const heading = useRef<HTMLHeadingElement>(null);
  const receipt = useRef<Partial<Record<"submit" | "refresh", string>>>({});
  const client = useQueryClient();
  const action = useAction(scope.actorId, scope.project.workspaceId);
  const graph = useQuery({
    queryKey: [...projectKey(scope), "proposal-task-labels"],
    queryFn: ({ signal }) => readGraph(scope.project.id, signal),
    enabled:
      !review.historical &&
      !!review.comparison?.differences.some(
        ({ operation }) => operation === "add_dependency" || operation === "remove_dependency",
      ),
  });
  const titleMap = new Map(graph.data?.nodes.map(({ id, title }) => [id, title]) ?? []);
  const original = proposal.sources.find(
    ({ type }) => type === "project_brief" || type === "blocker_report",
  );

  useEffect(() => {
    heading.current?.focus({ preventScroll: true });
  }, []);

  function run(transition: "validate" | "submit" | "refresh") {
    if (transition !== "validate") receipt.current[transition] ??= crypto.randomUUID();
    setNotice("");
    void action.run(async () => {
      try {
        const result = await transitionProposal(
          scope.project.id,
          proposal.id,
          transition,
          transition === "validate" ? undefined : receipt.current[transition],
        );
        if (transition === "refresh") onSelect(result.id);
        else if (result.state === "invalid")
          setNotice("Validation found issues. Review the results below.");
        else
          setNotice(
            transition === "validate"
              ? "Draft passed deterministic validation."
              : "Submitted for human review.",
          );
        await refreshProjectData(client, scope);
      } catch (failure) {
        if (failure instanceof ApiError && failure.status === 409)
          await refreshProjectData(client, scope);
        throw failure;
      }
    });
  }

  return (
    <>
      <header className="surface workflow-panel review-summary">
        <div className="workflow-heading">
          <div>
            <h2 ref={heading} tabIndex={-1}>
              {proposal.title}
            </h2>
          </div>
          <ProposalStatus state={proposal.state} />
        </div>
        <ProposalProgress review={review} />
        <p className="review-verbatim">{proposal.summary}</p>
        <div className="review-meta">
          <span>
            Author <strong>{proposal.author || proposal.authorId}</strong>
          </span>
          <span>
            Base plan <strong className="review-version">v{proposal.baseVersion}</strong>
          </span>
          <span>
            Official plan <strong className="review-version">v{projectVersion}</strong>
          </span>
          {proposal.submittedAt && (
            <span>
              Submitted <ProjectTime value={proposal.submittedAt} />
            </span>
          )}
          {proposal.predecessor && (
            <Link
              to={proposalPath(scope.project.workspaceId, scope.project.id, proposal.predecessor)}
            >
              Open predecessor
            </Link>
          )}
        </div>
      </header>
      <div className="review-detail-grid">
        <OriginalProposalInput scope={scope} source={original} />
        <ProposalComparison review={review} taskNames={titleMap} />
        <PinnedEvidence
          scope={scope}
          sources={proposal.sources}
          unavailable={proposal.unavailable}
        />
        <section className="surface workflow-panel review-lifecycle">
          <h3>Validation and review</h3>
          <ValidationResults review={review} />
          {decision && (
            <div className="review-history">
              <h4>Recorded decision</h4>
              <p>
                <strong>{humanLabel(decision.kind)}</strong> · Reviewed{" "}
                <span className="review-version">v{decision.version}</span> ·{" "}
                <ProjectTime value={decision.createdAt} time />
              </p>
              {decision.reason && <p className="review-verbatim">{decision.reason}</p>}
              {proposal.appliedVersion !== null && (
                <p className="review-version">
                  Official plan v{decision.version} → v{proposal.appliedVersion}
                </p>
              )}
              <p className="workflow-muted">
                Reviewer <span className="review-version">{decision.actorId}</span>
              </p>
            </div>
          )}
          <div className="task-actions">
            {(editable || successor) && (
              <Dialog
                open={editor}
                onOpenChange={setEditor}
                placement="right"
                className="review-drawer"
                title={editable ? "Edit proposal" : "Create linked revision"}
                description="Changes are saved to a draft for review."
                trigger={
                  <Button variant="secondary" disabled={action.pending}>
                    {editable ? "Edit proposal" : "Create linked revision"}
                  </Button>
                }
              >
                <ProposalEditor
                  scope={scope}
                  proposal={proposal}
                  mode={mode}
                  onSaved={(saved) => {
                    setEditor(false);
                    if (saved.id !== proposal.id) onSelect(saved.id);
                    else setNotice("Draft changes saved.");
                    void refreshProjectData(client, scope);
                  }}
                />
              </Dialog>
            )}
            {editable && (
              <Button variant="secondary" disabled={action.pending} onClick={() => run("validate")}>
                Validate proposal
              </Button>
            )}
            {editable && proposal.state === "validated" && (
              <Button disabled={action.pending} onClick={() => run("submit")}>
                Submit for review
              </Button>
            )}
            {refresh && (
              <Button disabled={action.pending} onClick={() => run("refresh")}>
                Refresh into a new draft
              </Button>
            )}
          </div>
          {action.pending && <p role="status">Waiting for the server…</p>}
          <ActionFeedback success={notice} error={action.error} />
          <ManagerDecision scope={scope} review={review} />
        </section>
      </div>
    </>
  );
}

function ProposalProgress({ review }: { review: ProposalReview }) {
  const { state, submittedAt } = review.proposal;
  const steps: ProposalState[] = ["draft"];
  if (submittedAt || state === "in_review") steps.push("validated", "in_review");
  if (!steps.includes(state)) steps.push(state);
  return (
    <ol className="proposal-progress" aria-label="Proposal lifecycle">
      {steps.map((step) => (
        <li key={step} aria-current={step === state ? "step" : undefined}>
          {stateLabels[step]}
        </li>
      ))}
    </ol>
  );
}
function ValidationResults({ review }: { review: ProposalReview }) {
  if (review.issues.length)
    return (
      <ul className="review-issues">
        {review.issues.map((issue, index) => (
          <li key={index}>
            {humanLabel(issue.code)}
            {issue.operation === null ? "" : " · Operation " + (issue.operation + 1)}
          </li>
        ))}
      </ul>
    );
  if (review.proposal.state === "stale")
    return (
      <p className="workflow-muted">
        This revision is stale. Refresh it into a new draft for validation.
      </p>
    );
  if (review.proposal.submittedAt || review.proposal.state === "validated")
    return <p className="workflow-muted">This revision passed deterministic validation.</p>;
  return (
    <p className="workflow-muted">
      Validate this draft against the current project before submission.
    </p>
  );
}
