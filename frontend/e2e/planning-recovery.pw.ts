import { expect, test } from "@playwright/test";

test("replays an uncertain request, recovers its saved input and creates a manual draft after provider failure", async ({
  page,
}) => {
  const workspace = "c12bb8ca-e936-4ca6-b450-690811d89667";
  const project = "2abca6bf-c910-4be6-a706-4cb9ae544ee9";
  const actor = "76b43066-0cd4-46a1-ad61-5a73120b8744";
  const source = "44ca05e3-286d-4a51-a437-41271e9e90fc";
  const proposal = "31c1089e-bf4c-4210-9ec7-194ee4d12f25";
  const brief = "  Create tasks: Verify gateway.  ";
  let firstKey: string | undefined;
  let initialRequests = 0;
  let manualBody: Record<string, unknown> | undefined;
  let officialWrites = 0;
  const draft = () => ({
    data: {
      id: proposal,
      project_id: project,
      title: manualBody?.title,
      summary: manualBody?.summary,
      state: "draft",
      base_version: 9,
      operations: manualBody?.operations,
      unavailable_required_sources: 0,
      sources: [],
      validation_issues: [],
    },
  });

  await page.route("**/api/v1/**", async (route) => {
    const request = route.request();
    const path = new URL(request.url()).pathname.slice("/api/v1".length);
    if (path === "/auth/me")
      return route.fulfill({ json: { id: actor, full_name: "Planning contributor" } });
    if (path === "/auth/csrf") return route.fulfill({ json: { csrf_token: "fixture-csrf" } });
    if (path === `/workspaces/${workspace}`)
      return route.fulfill({
        json: {
          id: workspace,
          name: "Release Engineering",
          description: null,
          role: "contributor",
          is_workspace_admin: false,
        },
      });
    if (path === `/projects/${project}`)
      return route.fulfill({
        json: {
          data: {
            id: project,
            workspace_id: workspace,
            name: "Relay Release",
            description: null,
            status: "active",
            version: 9,
            updated_at: "2026-12-25T12:00:00Z",
          },
        },
      });
    if (path.endsWith("/evidence/capabilities"))
      return route.fulfill({
        json: { data: { modes: ["keyword", "semantic", "hybrid"], indexing: true } },
      });
    if (path === `/projects/${project}/planning-sources/${source}`)
      return route.fulfill({
        json: {
          data: {
            project_id: project,
            source_version_id: source,
            kind: "project_brief",
            content: brief,
          },
        },
      });
    if (request.method() === "GET" && (path.endsWith("/documents") || path.endsWith("/tasks")))
      return route.fulfill({
        json: { data: [], meta: { next_cursor: null } },
      });
    if (path === "/plans") {
      const key = request.headers()["idempotency-key"];
      expect(request.headers()["x-csrf-token"]).toBe("fixture-csrf");
      expect(request.postDataJSON()).toMatchObject({ brief, evidence_mode: "hybrid" });
      if (++initialRequests === 1) {
        firstKey = key;
        return route.abort();
      }
      expect(key).toBe(firstKey);
      return route.fulfill({
        status: 503,
        json: {
          error: { code: "AI_PROVIDER_UNAVAILABLE", details: { source_version_id: source } },
        },
      });
    }
    if (path === "/plans/retry") {
      expect(request.headers()["idempotency-key"]).not.toBe(firstKey);
      expect(request.postDataJSON()).toMatchObject({
        source_version_id: source,
        evidence_mode: "hybrid",
      });
      return route.fulfill({
        status: 409,
        json: {
          error: {
            code: "VERSION_CONFLICT",
            details: { source_version_id: source, current_project_version: 9 },
          },
        },
      });
    }
    if (path === `/projects/${project}/proposals` && request.method() === "POST") {
      manualBody = request.postDataJSON();
      return route.fulfill({ status: 201, json: draft() });
    }
    if (path === "/plans/" + proposal) return route.fulfill({ json: draft() });
    if (request.method() !== "GET") officialWrites++;
    return route.fulfill({ status: 404 });
  });

  await page.goto(`/workspaces/${workspace}/projects/${project}/planning`);
  await page.getByLabel("Project brief", { exact: true }).fill(brief);
  await page.getByRole("combobox", { name: "Retrieval mode" }).selectOption("hybrid");
  const generate = page.getByRole("button", { name: "Generate draft" });
  await generate.click();
  await expect(page.getByRole("alert")).toContainText("The connection was interrupted.");
  await generate.click();
  await expect(page.getByRole("alert")).toContainText("The planner is unavailable.");
  await expect(page.getByRole("region", { name: "Saved original text" })).toHaveText(brief);
  await page.getByRole("button", { name: "Retry saved input" }).click();
  await expect(page.getByRole("alert")).toContainText("conflicts with the current state");
  await page.getByRole("button", { name: "Manual draft", exact: true }).click();
  const manual = page.getByRole("dialog", { name: "Manual draft" });
  await manual.getByLabel("Draft title").fill("Verify gateway manually");
  await manual
    .getByLabel("Summary")
    .fill("Use the original request to propose the smallest change.");
  await manual.getByLabel("New task title").fill("Verify gateway");
  await manual.getByRole("button", { name: "Save manual draft" }).click();
  await expect(page.getByRole("heading", { name: "Proposed changes" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Open in proposal review" })).toHaveAttribute(
    "href",
    "/workspaces/" + workspace + "/projects/" + project + "/proposals?proposal=" + proposal,
  );
  expect(manualBody?.sources).toEqual([{ document_version_id: source }]);
  expect(initialRequests).toBe(2);
  expect(officialWrites).toBe(0);
});
