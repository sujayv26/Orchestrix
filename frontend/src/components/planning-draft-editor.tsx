import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { canEditProposal, readProposalReview } from "@/lib/proposal-api";
import { projectKey, refreshProjectData, type ProjectScope } from "@/lib/project-queries";
import { ProposalEditor } from "./proposal-editor";
import { Dialog } from "./ui/dialog";
import { Button } from "./ui/controls";
import { LoadingState } from "./ui/state";

export default function DraftEditor({
  scope,
  proposalId,
}: {
  scope: ProjectScope;
  proposalId: string;
}) {
  const [open, setOpen] = useState(false);
  const client = useQueryClient();
  const review = useQuery({
    queryKey: [...projectKey(scope), "proposal-review", scope.role, proposalId],
    queryFn: ({ signal }) => readProposalReview(scope.project.id, proposalId, signal),
    enabled: open,
    staleTime: 0,
    refetchOnWindowFocus: false,
    refetchOnReconnect: false,
  });
  return (
    <Dialog
      open={open}
      onOpenChange={setOpen}
      placement="right"
      className="review-drawer"
      title="Edit draft"
      description="Saving edits requires a new validation before submission."
      trigger={<Button variant="secondary">Edit draft</Button>}
    >
      {review.isFetching || review.isPending ? (
        <LoadingState label="Checking draft access…" />
      ) : review.isError ||
        !canEditProposal(
          review.data.proposal,
          scope.actorId,
          scope.role === "manager",
          scope.project.status === "archived",
        ) ? (
        <p role="alert">
          This draft is unavailable or no longer editable. Open proposal review for the latest
          status.
        </p>
      ) : (
        <ProposalEditor
          scope={scope}
          proposal={review.data.proposal}
          mode="edit"
          onSaved={() => {
            setOpen(false);
            void refreshProjectData(client, scope);
          }}
        />
      )}
    </Dialog>
  );
}
