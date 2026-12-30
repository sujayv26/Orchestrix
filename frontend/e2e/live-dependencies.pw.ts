import { mkdir } from "node:fs/promises";
import { expect, test, type Page } from "@playwright/test";
import { apiWrite, live, liveOrigin, register, signInViaForm } from "./live-support";

test.skip(!live, "Requires an explicitly enabled disposable FastAPI and PostgreSQL stack.");

const output = "test-results/milestone-3.6-d/dependencies";

async function signIn(page: Page, name: string) {
  const account = await register(page, name);
  await page.goto("/");
  await signInViaForm(page, account);
  await expect(page.getByRole("button", { name: "New workspace" })).toBeVisible();
  return (await (await page.request.get("/api/v1/auth/me")).json()).id as string;
}

test("renders live graph impact and enforces versioned dependency editing", async ({
  page,
  browser,
}) => {
  test.setTimeout(90_000);
  const viewerContext = await browser.newContext({ baseURL: liveOrigin });
  try {
    const viewer = await viewerContext.newPage();
    await signIn(page, "Morgan Reyes");
    const viewerId = await signIn(viewer, "Jamie Patel");
    const workspace = await apiWrite(page.request, "/workspaces", "POST", {
      name: "Release Engineering",
    });
    expect(workspace.status()).toBe(201);
    const workspaceId = (await workspace.json()).id as string;
    expect(
      (
        await apiWrite(page.request, `/workspaces/${workspaceId}/members`, "POST", {
          user_id: viewerId,
          role: "viewer",
        })
      ).status(),
    ).toBe(201);
    const project = await apiWrite(page.request, `/workspaces/${workspaceId}/projects`, "POST", {
      name: "Relay Release",
      status: "active",
    });
    expect(project.status()).toBe(201);
    const projectId = (await project.json()).data.id as string;
    const api = `/projects/${projectId}`;
    const url = `/workspaces/${workspaceId}${api}/dependencies`;
    let version = 1;
    const headers = () => ({ "X-Expected-Project-Version": String(version) });
    const ids: Record<string, string> = {};
    for (const title of ["Authentication", "Checkout", "Quality Assurance", "Marketing"]) {
      const response = await apiWrite(
        page.request,
        api + "/tasks",
        "POST",
        {
          title,
          status: title === "Authentication" ? "blocked" : "todo",
        },
        headers(),
      );
      expect(response.status()).toBe(201);
      const payload = await response.json();
      ids[title] = payload.data.id;
      version = payload.meta.project_version;
    }
    for (const [from, to] of [
      ["Authentication", "Checkout"],
      ["Checkout", "Quality Assurance"],
    ] as const) {
      const response = await apiWrite(
        page.request,
        api + "/dependencies",
        "POST",
        { prerequisite_task_id: ids[from], dependent_task_id: ids[to] },
        headers(),
      );
      expect(response.status()).toBe(201);
      version = (await response.json()).meta.project_version;
    }
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto(url);
    const graph = page.getByRole("region", { name: "Directed task graph" });
    await expect(graph.locator(".react-flow__edge")).toHaveCount(2);
    const auth = graph.getByRole("button", { name: /Authentication/ });
    await auth.focus();
    await page.keyboard.press("Enter");
    await expect(graph.locator(".dependency-edge-highlight")).toHaveCount(2);
    const inspector = page.getByRole("region", { name: "Task impact" });
    await expect(inspector.getByText("2 potentially affected")).toBeVisible();
    await expect(inspector.getByText("Schedule not assessed.")).toBeVisible();
    await expect(inspector.getByText("Marketing")).toHaveCount(0);
    await inspector.getByRole("button", { name: /Quality Assurance.*2 hops/ }).click();
    const path = inspector.getByRole("list", { name: "Explanation path to Quality Assurance" });
    await expect(path.getByRole("listitem")).toHaveText([
      "Authentication",
      "Checkout",
      "Quality Assurance",
    ]);
    await expect(graph.locator(".react-flow__controls button")).toHaveCount(3);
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
      await expect(graph).toBeVisible();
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
    await page.emulateMedia({ reducedMotion: "reduce" });
    await expect(graph.locator(".react-flow__edge.animated")).toHaveCount(0);
    await viewer.goto(`/app${api}/dependencies?task=${ids.Authentication}`);
    await expect(viewer).toHaveURL(url + "?task=" + ids.Authentication);
    await expect(viewer.getByText("2 potentially affected")).toBeVisible();
    await expect(viewer.getByRole("button", { name: "Add dependency" })).toHaveCount(0);
    expect(
      (
        await apiWrite(
          viewer.request,
          api + "/dependencies",
          "POST",
          { prerequisite_task_id: ids.Authentication, dependent_task_id: ids.Marketing },
          headers(),
        )
      ).status(),
    ).toBe(403);

    await page.getByRole("button", { name: "Add dependency" }).click();
    const dialog = page.getByRole("dialog", { name: "Add dependency" });
    await dialog
      .getByRole("combobox", { name: "Prerequisite task" })
      .selectOption(ids["Quality Assurance"]!);
    await dialog
      .getByRole("combobox", { name: "Dependent task" })
      .selectOption(ids.Authentication!);
    await dialog.getByRole("button", { name: "Save dependency" }).click();
    await expect(dialog.getByRole("alert")).toHaveText(
      "This relationship would create a circular dependency.",
    );
    await dialog.getByRole("combobox", { name: "Dependent task" }).selectOption(ids.Marketing!);
    const edit = await apiWrite(
      page.request,
      api + "/tasks/" + ids.Marketing,
      "PATCH",
      { description: "Concurrent plan edit" },
      headers(),
    );
    expect(edit.status()).toBe(200);
    version = (await edit.json()).meta.project_version;
    await dialog.getByRole("button", { name: "Save dependency" }).click();
    await expect(dialog.getByRole("alert")).toContainText("The project changed.");
    await dialog.getByRole("button", { name: "Refresh latest version" }).click();
    await expect(dialog.getByRole("combobox", { name: "Dependent task" })).toHaveValue(
      ids.Marketing!,
    );
    await dialog.getByRole("button", { name: "Save dependency" }).click();
    await expect(dialog.getByText("Dependency added.")).toBeVisible();
    await dialog.getByRole("button", { name: "Done" }).click();
    await page.getByRole("button", { name: "Relationships", exact: true }).click();
    const link = page
      .locator(".relationship-list li")
      .filter({ hasText: /Quality Assurance.*Marketing/ });
    await expect(link).toHaveCount(1);
    await link.getByRole("button", { name: /Remove dependency/ }).click();
    await page.getByRole("button", { name: "Confirm removal" }).click();
    await expect(page.getByText("Dependency removed.")).toBeVisible();
    await expect(link).toHaveCount(0);
    const latest = await page.request.get("/api/v1" + api);
    version = (await latest.json()).data.version;
    expect((await apiWrite(page.request, api, "DELETE", undefined, headers())).status()).toBe(204);
    await page.goto(url);
    await expect(page.getByText("Archived project · read-only dependency snapshot")).toBeVisible();
    await expect(page.getByRole("button", { name: "Add dependency" })).toHaveCount(0);
  } finally {
    await viewerContext.close();
  }
});
