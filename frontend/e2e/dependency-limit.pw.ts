import { expect, test } from "@playwright/test";

test("offers paginated relationships when the API rejects an oversized graph", async ({ page }) => {
  const workspace = "c12bb8ca-e936-4ca6-b450-690811d89667";
  const project = "2abca6bf-c910-4be6-a706-4cb9ae544ee9";
  const source = "76b43066-0cd4-46a1-ad61-5a73120b8744";
  const target = "44ca05e3-286d-4a51-a437-41271e9e90fc";
  const edge = "31c1089e-bf4c-4210-9ec7-194ee4d12f25";
  await page.route("**/api/v1/**", async (route) => {
    const url = new URL(route.request().url());
    const path = url.pathname.slice("/api/v1".length);
    if (path === "/auth/me")
      return route.fulfill({ json: { id: source, full_name: "Graph viewer" } });
    if (path === `/workspaces/${workspace}`)
      return route.fulfill({
        json: {
          id: workspace,
          name: "Workspace",
          description: null,
          role: "viewer",
          is_workspace_admin: false,
        },
      });
    if (path === `/projects/${project}`)
      return route.fulfill({
        json: {
          data: {
            id: project,
            workspace_id: workspace,
            name: "Large project",
            status: "active",
            version: 3,
            description: null,
            updated_at: "2026-12-25T12:00:00Z",
          },
        },
      });
    if (path.endsWith("/graph"))
      return route.fulfill({ status: 409, json: { error: { code: "GRAPH_TOO_LARGE" } } });
    if (path.endsWith("/dependencies"))
      return route.fulfill({
        json: {
          data: url.searchParams.has("cursor")
            ? []
            : [
                {
                  id: edge,
                  project_id: project,
                  prerequisite_task_id: source,
                  dependent_task_id: target,
                },
              ],
          meta: {
            project_version: 3,
            next_cursor: url.searchParams.has("cursor") ? null : "fixture-next",
          },
        },
      });
    return route.fulfill({ status: 404 });
  });
  await page.goto(`/workspaces/${workspace}/projects/${project}/dependencies`);
  await expect(page.getByRole("alert")).toContainText("The project exceeds the graph limit.");
  await expect(page.getByRole("link", { name: "Task " + source.slice(0, 8) })).toBeVisible();
  await expect(page.getByRole("button", { name: /Remove dependency/ })).toHaveCount(0);
  await page.getByRole("button", { name: "Next", exact: true }).click();
  await expect(page.getByText("No stored relationships on this page.")).toBeVisible();
  await expect(page.getByRole("status")).toHaveText("Page 2");
});
