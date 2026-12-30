import { mkdir } from "node:fs/promises";
import { expect, test } from "@playwright/test";
import { apiWrite, live, register, signInViaForm } from "./live-support";

test.skip(!live, "Requires an explicitly enabled disposable FastAPI and PostgreSQL stack.");

test("generates a grounded brief, validates a draft, and clarifies an ambiguous blocker without official writes", async ({
  page,
}) => {
  test.setTimeout(90_000);
  const manager = await register(page, "Morgan Reyes");
  await page.goto("/");
  await signInViaForm(page, manager);
  await expect(page.getByRole("button", { name: "New workspace" })).toBeVisible();
  const workspace = await apiWrite(page.request, "/workspaces", "POST", {
    name: "Release Engineering",
  });
  expect(workspace.status()).toBe(201);
  const workspaceId = (await workspace.json()).id as string;
  const project = await apiWrite(page.request, `/workspaces/${workspaceId}/projects`, "POST", {
    name: "Relay Release",
    status: "active",
  });
  expect(project.status()).toBe(201);
  const projectId = (await project.json()).data.id as string;
  const projectApi = `/projects/${projectId}`;
  const url = `/workspaces/${workspaceId}${projectApi}/planning`;
  let version = 1;
  const headers = () => ({ "X-Expected-Project-Version": String(version) });
  const ids: string[] = [];
  for (const title of [
    "Authentication",
    "Authentication",
    "Checkout",
    "Quality Assurance",
    "Marketing",
  ]) {
    const response = await apiWrite(
      page.request,
      projectApi + "/tasks",
      "POST",
      { title },
      headers(),
    );
    expect(response.status()).toBe(201);
    const result = await response.json();
    ids.push(result.data.id);
    version = result.meta.project_version;
  }
  for (const [prerequisite, dependent] of [
    [ids[0], ids[2]],
    [ids[2], ids[3]],
  ]) {
    const response = await apiWrite(
      page.request,
      projectApi + "/dependencies",
      "POST",
      {
        prerequisite_task_id: prerequisite,
        dependent_task_id: dependent,
      },
      headers(),
    );
    expect(response.status()).toBe(201);
    version = (await response.json()).meta.project_version;
  }
  const note = await apiWrite(page.request, projectApi + "/documents", "POST", {
    title: "Gateway validation checklist",
    content: "🧪 Gateway validation requires a signed fixture and a passing gateway smoke test.",
  });
  expect(note.status()).toBe(201);
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto(url);
  await expect(page.getByText("Offline mock planner")).toBeVisible();
  const input = "  Create tasks: Gateway validation and Release sign-off.  ";
  await page.getByLabel("Project brief", { exact: true }).fill(input);
  await page.getByText("Evidence selection", { exact: true }).click();
  await page.getByRole("checkbox", { name: /Gateway validation checklist/ }).check();
  await page.getByRole("button", { name: "Generate draft" }).click();
  await expect(page.getByRole("heading", { name: "Proposed changes" })).toBeVisible();
  await expect(page.getByRole("list", { name: "Project brief execution" })).toContainText(
    "Result checked",
  );
  await expect(page.getByLabel("Saved original text")).toHaveText(input);
  await expect(page.getByRole("link", { name: /Gateway validation checklist.*v1/ })).toBeVisible();
  await expect(page.getByText("Release sign-off", { exact: true })).toBeVisible();
  await page.getByRole("link", { name: "Draft ready · inspect proposed changes" }).click();
  await expect(page.getByRole("button", { name: "Edit draft", exact: true })).toBeVisible();
  const validation = page.waitForResponse(
    (response) => response.request().method() === "POST" && response.url().endsWith("/validate"),
  );
  await page.getByRole("button", { name: "Validate draft" }).click();
  expect((await validation).status()).toBe(200);
  await expect(page.getByText("This draft passed deterministic validation.")).toBeVisible();
  const proposed = new URL(page.url()).searchParams.get("proposal");
  expect(proposed).toBeTruthy();
  await expect(page.getByRole("link", { name: "Open in proposal review" })).toHaveAttribute(
    "href",
    "/workspaces/" + workspaceId + projectApi + "/proposals?proposal=" + proposed,
  );
  expect((await (await page.request.get("/api/v1" + projectApi)).json()).data.version).toBe(
    version,
  );
  expect(
    (await (await page.request.get("/api/v1" + projectApi + "/tasks")).json()).data,
  ).toHaveLength(5);

  const output = "test-results/milestone-3.6-d/planning";
  await mkdir(output, { recursive: true });
  for (const [name, width, height] of [
    ["desktop-paper", 1440, 900],
    ["tablet-graphite", 834, 1194],
    ["mobile-paper", 390, 844],
  ] as const) {
    await page.setViewportSize({ width, height });
    if (name === "tablet-graphite")
      await page.getByRole("button", { name: "Switch to dark theme" }).click();
    if (name === "mobile-paper")
      await page.getByRole("button", { name: "Switch to light theme" }).click();
    await page.evaluate(() => document.fonts.ready);
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(
      width,
    );
    await page.screenshot({
      path: `${output}/${name}.png`,
      fullPage: true,
      animations: "disabled",
    });
  }
  await page.setViewportSize({ width: 1280, height: 900 });
  const update = await apiWrite(
    page.request,
    projectApi + "/tasks/" + ids[4],
    "PATCH",
    { description: "Changed after draft validation" },
    headers(),
  );
  expect(update.status()).toBe(200);
  version = (await update.json()).meta.project_version;
  await page.reload();
  await expect(
    page.getByText("The committed plan changed. Open proposal review to refresh this draft."),
  ).toBeVisible();
  await expect(page.getByRole("button", { name: "Validate draft" })).toHaveCount(0);
  await expect(page.getByLabel("Saved original text")).toHaveText(input);

  await page.goto(url);
  await page.getByRole("button", { name: "Blocker report", exact: true }).click();
  await page
    .getByLabel("Blocker report", { exact: true })
    .fill("Authentication is delayed because the gateway fixture is unavailable.");
  await page.getByLabel("Reported delay (optional)").fill("2");
  await page.getByRole("combobox", { name: "Delay unit" }).selectOption("working_days");
  await page.getByRole("button", { name: "Analyze blocker" }).click();
  const execution = page.getByRole("list", { name: "Blocker analysis execution" });
  await expect(execution).toContainText("Clarification required");
  const candidates = page.getByRole("combobox", { name: "Select the affected task" });
  await expect(candidates.getByRole("option")).toHaveCount(3);
  await candidates.selectOption(ids[0]!);
  await page.getByRole("button", { name: "Retry saved input" }).click();
  await expect(page.getByRole("heading", { name: "Blocker analysis" })).toBeVisible();
  await expect(execution).toContainText("Saved input resumed");
  await expect(execution).not.toContainText("Clarification required");
  await execution.locator("summary").filter({ hasText: "Dependency analysis" }).click();
  await expect(execution.getByText("Reachable tasks · 2")).toBeVisible();
  await expect(page.getByText("Reported delay · 2 working days")).toBeVisible();
  await expect(page.getByRole("link", { name: "Inspect full dependency paths" })).toHaveAttribute(
    "href",
    `/workspaces/${workspaceId}${projectApi}/dependencies?task=${ids[0]}`,
  );
  expect((await (await page.request.get("/api/v1" + projectApi)).json()).data.version).toBe(
    version,
  );
  expect(
    (await (await page.request.get("/api/v1" + projectApi + "/tasks/" + ids[0])).json()).data
      .status,
  ).toBe("todo");
});
