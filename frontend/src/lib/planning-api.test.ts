import { expect, it, vi } from "vitest";
import { planInput, readPlanningSource } from "./planning-api";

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
