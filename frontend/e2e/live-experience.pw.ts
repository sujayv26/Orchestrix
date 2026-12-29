import { expect, test, type Page } from "@playwright/test";
import { apiWrite, live } from "./live-support";
import { seedReview } from "./review-support";

test.skip(!live, "Requires disposable FastAPI and PostgreSQL.");
async function project(page: Page, workspace: string, name: string) {
  const base = "/workspaces/" + workspace;
  const created = await apiWrite(page.request, base + "/projects", "POST", {
    name,
    status: "active",
  });
  expect(created.status()).toBe(201);
  const api = "/projects/" + (await created.json()).data.id;
  let version = 1;
  async function add(path: string, data: object) {
    const response = await apiWrite(page.request, api + path, "POST", data, {
      "X-Expected-Project-Version": String(version),
    });
    expect(response.status()).toBe(201);
    const entry = await response.json();
    version = entry.meta.project_version;
    return entry.data.id as string;
  }
  return {
    url: base + api + "/dependencies",
    task: (title: string, fields = {}) => add("/tasks", { title, ...fields }),
    link: (source: string, target: string) =>
      add("/dependencies", { prerequisite_task_id: source, dependent_task_id: target }),
  };
}
const sizes = [
  [1440, 900],
  [834, 1194],
  [390, 844],
] as const;
async function capture(page: Page, label: string, width: number) {
  await page.evaluate(async () => {
    await document.fonts.ready;
    await new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve)));
  });
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(
    width,
  );
  if (test.info().project.name === "chromium")
    await page.screenshot({
      path: "test-results/373/" + label + "-" + width + ".png",
      fullPage: true,
      animations: "disabled",
    });
}
test("separates components, navigates both directions and counts a shared dependent once", async ({
  page,
}) => {
  test.setTimeout(120000);
  const seed = await seedReview(page);
  const p = await project(page, seed.workspaceId, "Relay · Validation");
  await page.goto(p.url);
  await expect(page.getByText("No active tasks")).toBeVisible();
  const scope = await p.task("Release scope", { status: "completed" });
  const auth = await p.task("Authentication", {
    status: "in_progress",
    description:
      "Verify the signing fixture and attach a signed smoke test before checkout validation.",
    priority: "high",
    duration_minutes: 240,
    assigned_to: seed.contributorId,
  });
  const checkout = await p.task("Checkout"),
    tests = await p.task("Session tests"),
    gate = await p.task("Quality gate");
  const brand = await p.task("Brand review", { status: "blocked" }),
    notes = await p.task("Release notes");
  await p.task("Team retro");
  for (const [a, b] of [
    [scope, auth],
    [auth, checkout],
    [auth, tests],
    [checkout, gate],
    [tests, gate],
    [brand, notes],
  ] as const)
    await p.link(a, b);
  await page.getByRole("button", { name: "Switch to dark theme" }).click();
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto(p.url);
  const graph = page.getByRole("region", { name: "Directed task graph" });
  await expect(graph.locator(".react-flow__edge-path[marker-end]")).toHaveCount(6);
  await expect(graph.locator(".react-flow__minimap")).toBeVisible();
  await expect(graph.locator(".graph-band")).toHaveCount(3);
  for (const [width, height] of sizes) {
    await page.setViewportSize({ width, height });
    await capture(page, "graph", width);
  }
  await page.setViewportSize({ width: 1440, height: 900 });
  await capture(page, "reset", 1440);
  const handle = graph
    .locator(".react-flow__node")
    .filter({ hasText: "Authentication" })
    .locator(".node-grip");
  await expect(handle).toBeInViewport();
  const start = (await handle.boundingBox())!;
  await page.mouse.move(start.x + 14, start.y + 14);
  await page.mouse.down();
  await page.mouse.move(start.x + 48, start.y + 33, { steps: 8 });
  await page.mouse.up();
  await expect.poll(async () => (await handle.boundingBox())!.x).toBeGreaterThan(start.x + 18);
  await page.getByRole("button", { name: "Reset graph" }).click();
  await graph.getByRole("button", { name: /Authentication/ }).click();
  const impact = page.getByRole("region", { name: "Task impact" });
  await expect(impact.getByText("3 potentially affected")).toBeVisible();
  await expect(impact.getByText("Avery Chen")).toBeVisible();
  await expect(impact.getByText("240 min")).toBeVisible();
  await expect(impact.getByText(/Verify the signing fixture/)).toBeVisible();
  await expect(impact.getByRole("button", { name: "Release scope", exact: true })).toBeVisible();
  for (const [width, height] of sizes) {
    await page.setViewportSize({ width, height });
    await capture(page, "impact", width);
    await expect(impact.getByText("3 potentially affected")).toBeInViewport();
  }
  await page.setViewportSize({ width: 1440, height: 900 });

  await expect(impact.getByRole("button", { name: /Quality gate.*2 hops/ })).toHaveCount(1);
  await expect(graph.locator(".dependency-edge-upstream")).toHaveCount(1);
  await expect(graph.locator(".dependency-edge-highlight")).toHaveCount(4);
  await impact.getByRole("button", { name: /Quality gate.*2 hops/ }).click();
  await expect(graph.locator(".dependency-edge-highlight")).toHaveCount(2);
  await page.getByRole("button", { name: "List", exact: true }).click();
  await expect(page.locator(".graph-list [aria-pressed=true]")).toHaveText("Authentication");
  await page.getByLabel("Filter tasks", { exact: true }).selectOption("independent");
  await expect(page.locator(".graph-list li")).toHaveCount(1);
  await page.locator(".graph-list button").click();
  await expect(page.getByText("No downstream tasks are reachable from this task.")).toBeVisible();
  await page.getByRole("button", { name: "Reset graph" }).click();
  await page.getByRole("button", { name: "Graph", exact: true }).click();
  const search = page.getByRole("searchbox", { name: "Search graph tasks" });
  await search.fill("authentication");
  await search.press("Enter");
  await expect(impact.getByText("3 potentially affected")).toBeVisible();
  await impact.getByRole("button", { name: "Release scope", exact: true }).click();
  await expect(impact.getByRole("heading", { name: "Release scope" })).toBeVisible();
  await impact.getByRole("button", { name: "Close inspector" }).click();
  await expect(impact).toHaveCount(0);
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(seed.url + "/dependencies");
  await page
    .locator(".graph-list")
    .getByRole("button", { name: "Authentication", exact: true })
    .click();
  await expect(impact.getByText("2 potentially affected")).toBeInViewport();
  await impact.getByRole("button", { name: "Find evidence by task title" }).click();
  await expect(impact.getByRole("link", { name: /Release validation checklist/ })).toHaveAttribute(
    "href",
    /version=/,
  );
  await page.keyboard.press("Escape");
  await expect(impact).toHaveCount(0);
  await page.goto(seed.url + "/dependencies?task=" + auth);
  await expect(page.getByText("Impact is unavailable for this task.")).toBeVisible();
  await expect(page.getByText("Verify the signing fixture", { exact: false })).toHaveCount(0);
});
test("keeps twelve-stage and longer chains readable at every width", async ({ page }) => {
  test.setTimeout(150000);
  const seed = await seedReview(page);
  const chain = await project(page, seed.workspaceId, "Long chain");
  let first = "",
    previous = "";
  for (let i = 1; i <= 36; i++) {
    const id = await chain.task("Stage " + i + " · Verify the release candidate and its manifest");
    if (previous) await chain.link(previous, id);
    else first = id;
    previous = id;
    if (i !== 12 && i !== 36) continue;
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.goto(chain.url + "?task=" + first);
    await expect(page.locator(".dependency-edge-highlight")).toHaveCount(i - 1);
    for (const [width, height] of sizes) {
      await page.setViewportSize({ width, height });
      const node = page.locator(".dependency-node[aria-pressed=true]");
      await expect(node).toBeVisible();
      await capture(page, "chain" + i, width);
      const title = await node.evaluate(
        (n) =>
          (parseFloat(getComputedStyle(n.querySelector("strong")!).fontSize) *
            n.getBoundingClientRect().width) /
          (n as HTMLElement).offsetWidth,
      );
      console.log(i, width, "effective px", title);
      expect(title).toBeGreaterThanOrEqual(14);
      await page.locator(".react-flow__controls-fitview").click();
      await expect(node).toBeInViewport();
      const fitted = await node.evaluate(
        (n) =>
          (parseFloat(getComputedStyle(n.querySelector("strong")!).fontSize) *
            n.getBoundingClientRect().width) /
          (n as HTMLElement).offsetWidth,
      );
      console.log(i, width, "fit px", fitted);
      expect(fitted).toBeGreaterThanOrEqual(14);
      await expect(page.locator(".react-flow__edge.animated")).toHaveCount(0);
    }
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.getByRole("combobox", { name: "Inspect task" }).selectOption(id);
    await expect(page.locator(".dependency-node[aria-pressed=true]")).toBeInViewport();
    await expect(page.locator(".dependency-edge-upstream")).toHaveCount(i - 1);
  }
});
