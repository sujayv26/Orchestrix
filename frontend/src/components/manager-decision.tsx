import { useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, ShieldCheck } from "lucide-react";
import { useRef, useState, type FormEvent } from "react";
import { Link } from "react-router";
import { ApiError } from "@/lib/api";
import { refreshProjectData, type ProjectScope } from "@/lib/project-queries";
import {
  approveProposal,
  closeProposalReview,
  operationKinds,
  operationLabels,
  type ProposalReview,
} from "@/lib/proposal-api";
import { projectPath } from "@/lib/routes";
import { useAction } from "@/lib/use-action";
import { Button } from "./ui/controls";
import { Dialog } from "./ui/dialog";
import { ActionFeedback } from "./ui/state";

type ReviewAction = "approve" | "reject" | "request-changes";

const decisionLabel: Record<ReviewAction, string> = {
  approve: "Approve and apply",
  reject: "Reject proposal",
  "request-changes": "Request changes",
};

const recovery = {
  STALE_PROPOSAL:
    "The official plan changed during this review. Refresh the revision into a new draft.",
  VERSION_CONFLICT:
    "The reviewed version could not be confirmed. Read the current comparison before deciding again.",
  PROPOSAL_EVIDENCE_CHANGED:
    "Required evidence changed after submission. Refresh into a new draft and review the updated sources.",
  REQUIRED_EVIDENCE_UNAVAILABLE:
    "A required pinned source is unavailable. Review the evidence and create a corrected revision if available.",
  INVALID_PROPOSAL_OPERATIONS:
    "The project can no longer apply these operations. Review the latest validation results.",
  NO_MEANINGFUL_PROPOSAL_CHANGES: "The server found no official changes to apply.",
  PROPOSAL_ALREADY_REVIEWED:
    "A decision has already been recorded. Open the current review to see the outcome.",
};

export function ManagerDecision({
  scope,
  review,
}: {
  scope: ProjectScope;
  review: ProposalReview;
}) {
  const { proposal } = review;
  const allowed = scope.role === "manager" && scope.project.status !== "archived";
  const eligible =
    allowed &&
    proposal.state === "in_review" &&
    review.historical &&
    !!review.comparison &&
    review.projectVersion === proposal.baseVersion;
  const client = useQueryClient();
  const action = useAction(scope.actorId, scope.project.workspaceId);
  const [selection, setSelection] = useState<ReviewAction | null>(null);
  const [reason, setReason] = useState("");
  const [confirmed, setConfirmed] = useState(false);
  const [failure, setFailure] = useState("");
  const [receipt, setReceipt] = useState<{
    summary: string;
    applied?: number;
    auditId?: string;
  } | null>(null);
  const [attempt, setAttempt] = useState<{
    kind: ReviewAction;
    version: number;
    reason: string;
  } | null>(null);
  const opener = useRef<HTMLButtonElement>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  const selecting = useRef(false);

  function open(kind: ReviewAction, button: HTMLButtonElement) {
    opener.current = button;
    selecting.current = false;
    setSelection(kind);
    setReason("");
    setConfirmed(false);
    setFailure("");
  }

  function send(data: NonNullable<typeof attempt>) {
    if (!allowed || selecting.current) return;
    selecting.current = true;
    setAttempt(data);
    setFailure("");
    void action.run(async () => {
      try {
        if (data.kind === "approve") {
          const result = await approveProposal(proposal.id, data.version);
          setReceipt({
            summary:
              "Proposal applied. Official plan v" + result.previous + " → v" + result.applied + ".",
            applied: result.applied,
            auditId: result.auditId,
          });
        } else {
          await closeProposalReview(scope.project.id, proposal.id, data.kind, data.reason);
          setReceipt({
            summary:
              data.kind === "reject"
                ? "Proposal rejected."
                : "Changes requested. The author can create a linked revision.",
          });
        }
        setAttempt(null);
        setSelection(null);
        await refreshProjectData(client, scope);
      } catch (error) {
        if (error instanceof ApiError && error.status !== undefined && error.status < 500) {
          setAttempt(null);
          if (error.code && Object.hasOwn(recovery, error.code)) {
            setFailure(recovery[error.code as keyof typeof recovery]);
            setSelection(null);
            await refreshProjectData(client, scope);
          }
        }
        throw error;
      } finally {
        selecting.current = false;
      }
    });
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selection || !eligible || attempt) return;
    if (selection === "approve" ? !confirmed : !reason.trim()) return;
    send({ kind: selection, version: proposal.baseVersion, reason: reason.trim() });
  }

  if (!allowed || (!eligible && !attempt && !receipt && !failure && !selection)) return null;

  const { workspaceId, id: projectId } = scope.project;
  const updated = proposal.operations.find(
    (op) =>
      op.operation === "update_task" &&
      !proposal.operations.some(
        (other) => other.operation === "archive_task" && other.task_id === op.task_id,
      ),
  );
  const taskQuery = updated?.operation === "update_task" ? "?task=" + updated.task_id : "";
  const audit =
    projectPath(scope.project.workspaceId, scope.project.id, "audit") +
    "?proposal=" +
    encodeURIComponent(proposal.id) +
    (receipt?.auditId ? "&action=proposal.applied&event=" + receipt.auditId : "");

  return (
    <section className="review-manager" aria-labelledby="review-manager-title">
      <div className="workflow-heading">
        <h3 id="review-manager-title" tabIndex={-1} ref={heading}>
          Manager decision
        </h3>
        <ShieldCheck size={18} aria-hidden="true" />
      </div>
      {receipt ? (
        <div className="review-receipt">
          <CheckCircle2 size={21} aria-hidden="true" />
          <p role="status">{receipt.summary}</p>
          {receipt.applied && (
            <>
              <Link to={projectPath(workspaceId, projectId, "tasks") + taskQuery}>
                {taskQuery ? "View updated task" : "View official tasks"}
              </Link>
              <Link to={projectPath(workspaceId, projectId, "dependencies") + taskQuery}>
                View updated graph
              </Link>
            </>
          )}
          <Link to={audit}>View recorded activity</Link>
        </div>
      ) : eligible && !failure && !attempt ? (
        <>
          <p className="workflow-muted">
            Apply the reviewed changes to official plan{" "}
            <span className="review-version">v{proposal.baseVersion}</span>.
          </p>
          <div className="task-actions">
            {(["approve", "request-changes", "reject"] as const).map((kind) => (
              <Button
                key={kind}
                variant={kind === "approve" ? "primary" : "secondary"}
                disabled={action.pending}
                onClick={(event) => open(kind, event.currentTarget)}
              >
                {decisionLabel[kind]}
              </Button>
            ))}
          </div>
        </>
      ) : null}
      {failure && (
        <div className="workflow-stack">
          <ActionFeedback error={failure} />
          {eligible && (
            <Button variant="secondary" onClick={() => setFailure("")}>
              Continue with current review
            </Button>
          )}
        </div>
      )}
      {attempt && !selection && !action.pending && (
        <div className="workflow-stack">
          <ActionFeedback error="The connection ended before the decision was confirmed." />
          <Button variant="secondary" onClick={() => send(attempt)}>
            Retry decision confirmation
          </Button>
        </div>
      )}
      <Dialog
        open={!!selection}
        onOpenChange={(open) => {
          if (!open && !selecting.current) setSelection(null);
        }}
        onCloseAutoFocus={(event) => {
          event.preventDefault();
          (opener.current?.isConnected ? opener.current : heading.current)?.focus();
        }}
        title={selection ? decisionLabel[selection] : "Manager decision"}
        description={"Reviewed project version v" + (attempt?.version ?? proposal.baseVersion)}
      >
        {selection && (
          <form className="workflow-stack review-decision-form" onSubmit={submit}>
            <p>
              <strong>{proposal.title}</strong>
            </p>
            {selection === "approve" ? (
              <>
                <p>
                  Approval applies all listed changes together and records your decision in project
                  history.
                </p>
                <ul className="review-operation-counts">
                  {operationKinds.map((kind) => {
                    const count = proposal.operations.filter(
                      ({ operation }) => operation === kind,
                    ).length;
                    return (
                      count > 0 && (
                        <li key={kind}>
                          {operationLabels[kind]} <span className="review-version">×{count}</span>
                        </li>
                      )
                    );
                  })}
                </ul>
                <label className="review-check">
                  <input
                    type="checkbox"
                    checked={confirmed}
                    disabled={action.pending || !!attempt}
                    onChange={(event) => setConfirmed(event.target.checked)}
                    required
                  />
                  Apply these reviewed operations to the official project plan
                </label>
              </>
            ) : (
              <label>
                Reason
                <textarea
                  className="input"
                  value={reason}
                  maxLength={5000}
                  required
                  disabled={action.pending || !!attempt}
                  onChange={(event) => setReason(event.target.value)}
                />
              </label>
            )}
            {action.pending && <p role="status">Waiting for the server to confirm the decision…</p>}
            <ActionFeedback error={action.error} />
            {attempt && !action.pending ? (
              <Button onClick={() => send(attempt)}>Retry decision confirmation</Button>
            ) : (
              <Button
                type="submit"
                disabled={
                  action.pending ||
                  !eligible ||
                  (selection === "approve" ? !confirmed : !reason.trim())
                }
              >
                {selection === "approve"
                  ? "Confirm approval"
                  : selection === "reject"
                    ? "Confirm rejection"
                    : "Confirm request"}
              </Button>
            )}
          </form>
        )}
      </Dialog>
    </section>
  );
}
