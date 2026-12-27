import { describe, expect, it, vi } from "vitest";
import { ApiError } from "./api";
import { approveProposal, canEditProposal, decodeReview, type Proposal } from "./proposal-api";

const proposalId = "04cf7d8d-7457-461d-8bbc-aa73cdd86bb1";
const projectId = "db6c94ee-9251-4f50-b2c1-163bf258a169";
const actor = "0fa82cf4-99a0-488a-a1d1-5579a9c76b15";
const updated = "2026-12-26T11:00:00Z";
const review = {
  proposal: {
    id: proposalId,
    project_id: projectId,
    title: "Review gateway",
    summary: "Update validation.",
    proposal_type: "task_update",
    state: "in_review",
    created_by: actor,
    author_name: "Avery",
    predecessor_proposal_id: null,
    base_version: 7,
    applied_version: null,
    updated_at: updated,
    entered_review_at: updated,
    unavailable_required_sources: 1,
    operations: [{ operation: "update_task", task_id: actor, changes: { description: null } }],
    sources: [],
    validation_issues: [],
  },
  diff: {
    proposal_id: proposalId,
    state: "in_review",
    historical: true,
    base_version: 7,
    project_version: 7,
    comparison: { differences: [], assumptions: [], impact: null },
    validation_issues: [],
  },
  review_decision: null,
};

describe("authorized proposal snapshots", () => {
  it("preserves frozen state, unavailable source count and explicit field clears", () => {
    const decoded = decodeReview({ data: review }, projectId, proposalId);
    expect(decoded.historical).toBe(true);
    expect(decoded.proposal.unavailable).toBe(1);
    expect(decoded.proposal.operations[0]).toMatchObject({ changes: { description: null } });
    expect(canEditProposal(decoded.proposal, actor, true, false)).toBe(false);
  });

  it("rejects snapshots from other projects and inconsistent revisions", () => {
    expect(() => decodeReview({ data: review }, actor, proposalId)).toThrow(ApiError);
    expect(() =>
      decodeReview(
        { data: { ...review, diff: { ...review.diff, base_version: 8 } } },
        projectId,
        proposalId,
      ),
    ).toThrow(ApiError);
  });

  it("permits draft corrections by authors or managers only on active projects", () => {
    const proposal: Proposal = {
      ...decodeReview({ data: review }, projectId, proposalId).proposal,
      state: "invalid",
      submittedAt: null,
    };
    expect(canEditProposal(proposal, actor, false, false)).toBe(true);
    expect(canEditProposal(proposal, projectId, false, false)).toBe(false);
    expect(canEditProposal(proposal, projectId, true, false)).toBe(true);
    expect(canEditProposal(proposal, actor, true, true)).toBe(false);
  });
});

it("uses the reviewed version and accepts only a consistent approval receipt", async () => {
  const decision = {
    id: actor,
    proposal_id: proposalId,
    decided_by: actor,
    decision: "approved",
    reason: null,
    reviewed_project_version: 7,
    created_at: updated,
  };
  const approval = {
    data: {
      proposal_id: proposalId,
      state: "applied",
      previous_version: 7,
      project_version: 8,
      audit_event_id: projectId,
      review_decision: decision,
    },
  };
  const csrf = () => Response.json({ csrf_token: "fixture-csrf" });
  const fetcher = vi
    .fn()
    .mockResolvedValueOnce(csrf())
    .mockResolvedValueOnce(Response.json(approval, { headers: { "X-Project-Version": "8" } }))
    .mockResolvedValueOnce(csrf())
    .mockResolvedValueOnce(Response.json(approval, { headers: { "X-Project-Version": "9" } }));
  vi.stubGlobal("fetch", fetcher);
  await expect(approveProposal(proposalId, 7)).resolves.toMatchObject({
    previous: 7,
    applied: 8,
    auditId: projectId,
  });
  expect(fetcher.mock.calls[1]?.[1]).toMatchObject({
    method: "POST",
    headers: {
      "X-Expected-Project-Version": "7",
      "X-CSRF-Token": "fixture-csrf",
    },
  });
  expect(fetcher.mock.calls[1]?.[1]?.headers).not.toHaveProperty("Idempotency-Key");
  await expect(approveProposal(proposalId, 7)).rejects.toMatchObject({ kind: "contract" });
});
