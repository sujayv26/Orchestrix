import { chromium } from "@playwright/test";

const origin = process.env.ORCHESTRIX_MEASURE_ORIGIN ?? "http://127.0.0.1:5179";
const workspace = "c12bb8ca-e936-4ca6-b450-690811d89667";
const project = "2abca6bf-c910-4be6-a706-4cb9ae544ee9";
const route = `/workspaces/${workspace}/projects/${project}/dependencies`;
const fixtureId = (number) => "c23ae435-e936-4ca6-b450-" + String(number).padStart(12, "0");
const nodes = Array.from({ length: 400 }, (_, index) => ({
  id: fixtureId(index + 1),
  title: "Fixture task " + (index + 1),
  status: "todo",
}));
const edges = nodes.slice(1).map(({ id }, index) => ({
  id: fixtureId(index + 1000),
  source: nodes[0].id,
  target: id,
}));

async function run(browser, signedIn) {
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await context.newPage();
  const api = {};
  await page.addInitScript(() => {
    window.layoutShift = 0;
    window.shifts = [];
    new PerformanceObserver((list) => {
      for (const entry of list.getEntries()) {
        if (!entry.hadRecentInput) {
          window.layoutShift += entry.value;
          window.shifts.push({
            score: entry.value,
            sources: entry.sources?.map(
              ({ node }) => node?.getAttribute?.("class") ?? node?.nodeName,
            ),
          });
        }
      }
    }).observe({ type: "layout-shift", buffered: true });
  });
  await page.route("**/api/v1/**", async (request) => {
    const path = new URL(request.request().url()).pathname.slice("/api/v1".length);
    api[path] = (api[path] ?? 0) + 1;
    if (path === "/auth/me")
      return signedIn
        ? request.fulfill({ json: { id: nodes[0].id, full_name: "Synthetic engineer" } })
        : request.fulfill({ status: 401, json: { error: { code: "AUTH_REQUIRED" } } });
    if (path === "/workspaces/" + workspace)
      return request.fulfill({
        json: {
          id: workspace,
          name: "Synthetic workspace",
          role: "viewer",
          is_workspace_admin: false,
          description: null,
        },
      });
    if (path === "/projects/" + project)
      return request.fulfill({
        json: {
          data: {
            id: project,
            workspace_id: workspace,
            name: "Synthetic engineering project",
            status: "active",
            version: 1,
            description: null,
            updated_at: "2026-12-25T12:00:00Z",
          },
        },
      });
    if (path.endsWith("/graph"))
      return request.fulfill({ json: { data: { nodes, edges }, meta: { project_version: 1 } } });
    if (path.endsWith("/impact"))
      return request.fulfill({
        json: {
          data: {
            project_id: project,
            project_version: 1,
            starting_task: nodes[0],
            schedule_assessment: { status: "not_assessed" },
            downstream_count: nodes.length - 1,
            potentially_at_risk_count: nodes.length - 1,
            assumptions: [],
            affected_tasks: nodes.slice(1).map((task) => ({
              ...task,
              risk: "potential",
              dependency_distance: 1,
              dependency_path: [nodes[0], task],
            })),
          },
          meta: { project_version: 1 },
        },
      });
    return request.fulfill({ status: 404 });
  });

  try {
    const start = performance.now();
    await page.goto(origin + (signedIn ? route : "/"));
    const select = page.getByRole("combobox", { name: "Inspect task" });
    const ready = signedIn ? select : page.getByRole("button", { name: "Sign in", exact: true });
    await ready.waitFor();
    const readyMs = Math.round(performance.now() - start);
    let graphMs = null;
    let renderedNodes = null;
    if (signedIn) {
      const selectionStart = performance.now();
      await select.selectOption(nodes[0].id);
      await page.locator(".dependency-edge-highlight").first().waitFor({ state: "attached" });
      graphMs = Math.round(performance.now() - selectionStart);
      renderedNodes = await page.locator(".react-flow__node").count();
    }
    const browserMetrics = await page.evaluate(async () => {
      await document.fonts.ready;
      await new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve)));
      const resources = performance.getEntriesByType("resource");
      return {
        shifts: window.shifts,
        chunks: resources
          .filter((r) => new URL(r.name).pathname.endsWith(".js"))
          .map((r) => [new URL(r.name).pathname.split("/").at(-1), r.encodedBodySize]),
        jsBytes: resources
          .filter(({ name }) => new URL(name).pathname.endsWith(".js"))
          .reduce((total, resource) => total + resource.encodedBodySize, 0),
        fonts: resources
          .filter(({ name }) => new URL(name).pathname.endsWith(".woff2"))
          .map(({ name }) => new URL(name).pathname.split("/").at(-1)),
        layoutShift: Number(window.layoutShift.toFixed(4)),
      };
    });
    return { readyMs, graphMs, renderedNodes, ...browserMetrics, api };
  } finally {
    await context.close();
  }
}

const browser = await chromium.launch();
try {
  const signIn = [];
  const focusedGraph = [];
  for (let sample = 0; sample < 7; sample++) {
    signIn.push(await run(browser, false));
    focusedGraph.push(await run(browser, true));
  }
  console.log(JSON.stringify({ browser: browser.version(), signIn, focusedGraph }, null, 2));
} finally {
  await browser.close();
}
