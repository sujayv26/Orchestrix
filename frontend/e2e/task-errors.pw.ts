import { expect, test } from "@playwright/test";

test("recovers from read and write failures while preserving the task form", async ({ page }) => {
  const workspace = "c12bb8ca-e936-4ca6-b450-690811d89667";
  const project = "2abca6bf-c910-4be6-a706-4cb9ae544ee9";
  const actor = "76b43066-0cd4-46a1-ad61-5a73120b8744";
  const workspaceUrl = `/workspaces/${workspace}`;
  const projectApi = `/projects/${project}`;
  const projectUrl = workspaceUrl + projectApi;
  let failReads = true;
  let writes = 0;
  let version = 1;
  const tasks: object[] = [];

  await page.route("**/api/v1/**", async (route) => {
    const request = route.request();
    const path = new URL(request.url()).pathname.slice("/api/v1".length);
    if (path === "/auth/me")
      return route.fulfill({ json: { id: actor, full_name: "Avery Wilson" } });
    if (path === "/auth/csrf") return route.fulfill({ json: { csrf_token: "fixture-csrf" } });
    if (path === workspaceUrl)
      return route.fulfill({
        json: {
          id: workspace,
          name: "Release Engineering",
          description: null,
          role: "contributor",
          is_workspace_admin: false,
        },
      });
    if (path === projectApi)
      return route.fulfill({
        json: {
          data: {
            id: project,
            workspace_id: workspace,
            name: "Relay Release",
            description: null,
            status: "active",
            updated_at: "2026-12-25T12:00:00Z",
            version,
          },
        },
      });
    if (path === projectApi + "/eligible-assignees") return route.fulfill({ json: [] });
    if (path !== projectApi + "/tasks") return route.fulfill({ status: 404 });
    if (request.method() === "GET") {
      if (failReads) return route.abort();
      return route.fulfill({ json: { data: tasks, meta: { next_cursor: null } } });
    }
    expect(request.headers()["x-expected-project-version"]).toBe("1");
    expect(request.headers()["x-csrf-token"]).toBe("fixture-csrf");
    if (++writes === 1)
      return route.fulfill({ status: 422, json: { error: { code: "VALIDATION_ERROR" } } });
    if (writes === 2) return route.abort();
    const task = {
      ...request.postDataJSON(),
      id: actor,
      workspace_id: workspace,
      project_id: project,
      created_at: "2026-12-25T12:00:00Z",
      updated_at: "2026-12-25T12:00:00Z",
      completed_at: null,
    };
    tasks.push(task);
    return route.fulfill({
      status: 201,
      json: { data: task, meta: { project_version: ++version } },
    });
  });

  await page.goto(projectUrl + "/tasks");
  await expect(page.getByRole("alert")).toHaveText("Could not load tasks.");
  failReads = false;
  await page.getByRole("button", { name: "Try again" }).click();
  await expect(page.getByRole("heading", { name: "No tasks yet" })).toBeVisible();
  await page.getByRole("button", { name: "New task" }).click();
  const form = page.getByRole("dialog", { name: "New task" });
  await form.getByLabel("Title").fill("Preserve this draft");
  await form.getByRole("button", { name: "Create task" }).click();
  await expect(form.getByRole("alert")).toContainText("The server rejected the values.");
  await expect(form.getByLabel("Title")).toHaveValue("Preserve this draft");
  await form.getByRole("button", { name: "Create task" }).click();
  await expect(form.getByRole("alert")).toContainText("The server could not confirm");
  await expect(form.getByRole("button", { name: "Create task" })).toBeDisabled();
  await form.getByRole("button", { name: "Refresh latest version" }).click();
  await expect(form.getByText(/Latest version loaded/)).toBeVisible();
  await expect(form.getByLabel("Title")).toHaveValue("Preserve this draft");
  await form.getByRole("button", { name: "Create task" }).click();
  await expect(page.getByText("Task created.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Preserve this draft" })).toBeVisible();
});
