import { expect, it, vi } from "vitest";
import { planInput, readPlanningSource, readPlanningDraft } from "./planning-api";

const project = "c12bb8ca-e936-4ca6-b450-690811d89667";
const source = "44ca05e3-286d-4a51-a437-41271e9e90fc";

it("retains the server's saved-source reference on provider failure and passes the idempotency key", async () => {
  const fetcher = vi
    .fn()
    .mockResolvedValueOnce(Response.json({ csrf_token: "fixture-csrf" }))
    .mockResolvedValueOnce(
      Response.json(
        {
          error: { code: "AI_PROVIDER_UNAVAILABLE", details: { source_version_id: source } },
        },
        { status: 503 },
      ),
    );
  vi.stubGlobal("fetch", fetcher);
  const body = { project_id: project, brief: "  Create tasks: Gateway smoke test.  " };
  await expect(
    planInput(project, "project_brief", body, "same-plan-request", false),
  ).rejects.toMatchObject({
    status: 503,
    code: "AI_PROVIDER_UNAVAILABLE",
    details: { source_version_id: source },
  });
  expect(fetcher.mock.calls[1]).toMatchObject([
    "/api/v1/plans",
    {
      method: "POST",
      body: JSON.stringify(body),
      headers: { "Idempotency-Key": "same-plan-request", "X-CSRF-Token": "fixture-csrf" },
    },
  ]);
});

it("keeps GitHub citations when reopening an editable draft", async () => {
  const proposal = "c5f124b7-f7b9-47b0-a73a-cff206d09303";
  const url = "https://github.com/example/orbit/issues/42";
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue(
      Response.json({
        data: {
          id: proposal,
          project_id: project,
          base_version: 1,
          state: "draft",
          title: "Verify OAuth",
          summary: "Review",
          operations: [],
          unavailable_required_sources: 0,
          validation_issues: [],
          sources: [
            { source_type: "blocker_report" },
            {
              source_type: "github_issue",
              document_version_id: source,
              document_id: "d0eba576-f404-477b-b724-2a7b49e7b8bf",
              document_title: "GitHub #42",
              version: 2,
              excerpt_start: 5,
              excerpt_end: 12,
              github: {
                repository: "example/orbit",
                number: "42",
                title: "Callback",
                state: "open",
                updated_at: "2026-01-02T00:00:00Z",
                source_url: url,
              },
            },
          ],
        },
      }),
    ),
  );
  const draft = await readPlanningDraft(project, proposal, new AbortController().signal);
  expect(draft.evidence).toMatchObject([
    { versionId: source, version: 2, start: 5, end: 12, github: { url } },
  ]);
});

it("rejects a saved source response that does not belong to the selected project", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue(
      Response.json({
        data: {
          project_id: "2abca6bf-c910-4be6-a706-4cb9ae544ee9",
          source_version_id: source,
          kind: "project_brief",
          content: "Source from a different project",
        },
      }),
    ),
  );
  await expect(
    readPlanningSource(project, source, new AbortController().signal),
  ).rejects.toMatchObject({ kind: "contract" });
});
