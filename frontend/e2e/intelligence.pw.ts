import AxeBuilder from "@axe-core/playwright";
import { test, expect, type Page } from "@playwright/test";
import { mkdir } from "node:fs/promises";
import { apiWrite, live, signInViaForm } from "./live-support";
import { seedReview } from "./review-support";

test.skip(!live, "Requires disposable PostgreSQL and FastAPI");

async function syntheticProject(page: Page, password: string) {
  await page.goto("/");
  await signInViaForm(page, { email: "manager@orchestrix.invalid", password });
  await page
    .getByRole("link", { name: /Workspace Alpha/ })
    .first()
    .click();
  await page
    .getByRole("link", { name: /Sample E-commerce/ })
    .first()
    .click();
  await page.getByRole("link", { name: "GitHub", exact: true }).click();
  await expect(page.getByText(/Synthetic repository/)).toBeVisible();
  const verify = page.getByRole("button", { name: "Verify access" });
  if (await page.getByRole("button", { name: "Connect repository" }).isVisible()) {
    await verify.click();
    await page.getByRole("button", { name: "Connect repository" }).click();
  }
  const sync = page.getByRole("button", { name: "Sync issues" });
  await sync.click();
  await expect(page.getByText("Last successful sync")).toBeVisible();
  const url = new URL(page.url()).pathname.replace(/\/github$/, "");
  return { url, api: url.slice(url.indexOf("/projects/")) };
}

test("answers use the committed graph and exact authorized evidence", async ({ page }, info) => {
  test.setTimeout(120000);
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.setViewportSize({ width: 1440, height: 960 });
  const password = process.env.ORCHESTRIX_E2E_DEMO_PASSWORD;
  const project = password ? await syntheticProject(page, password) : await seedReview(page);
  const graph = async () => (await page.request.get("/api/v1" + project.api + "/graph")).json();
  const initial = await graph();
  const root = initial.data.nodes.find(
    (item: { title: string }) => item.title === "Authentication",
  );
  if (root.status !== "blocked") {
    const patch = await apiWrite(
      page.request,
      project.api + "/tasks/" + root.id,
      "PATCH",
      { status: "blocked" },
      { "X-Expected-Project-Version": String(initial.meta.project_version) },
    );
    expect(patch.status()).toBe(200);
  }
  const before = await graph();
  const url = project.url + "/intelligence";
  if (!password) {
    await page.route(
      "**/api/v1" + project.api + "/reports",
      (route) => route.fulfill({ status: 503, json: { error: { code: "UNAVAILABLE" } } }),
      { times: 1 },
    );
  }
  await page.goto(url);
  if (!password) await page.getByRole("button", { name: "Retry report" }).click();
  const button = (name: string) => page.getByRole("button", { name, exact: true });
  const ask = async (text: string) => {
    await page.getByLabel("Ask about this project").fill(text);
    await button("Ask").click();
    await expect(answer.getByText(text, { exact: true })).toBeVisible();
  };
  const answer = page.getByRole("region", { name: "Project answer" });
  await expect(
    page.getByText("Official plan v" + before.meta.project_version, { exact: true }),
  ).toBeVisible();
  await expect(page.getByText(/unique downstream/)).toContainText("2 unique downstream");
  const capture = async (name: string, fullPage = true) => {
    await page.evaluate(() => document.fonts.ready);
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(
      page.viewportSize()!.width,
    );
    if (info.project.name !== "chromium") return;
    const folder = "test-results/" + (password ? "intelligence-demo" : "intelligence");
    await mkdir(folder, { recursive: true });
    await page.screenshot({ path: folder + "/" + name + ".png", fullPage, animations: "disabled" });
    const { violations } = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"])
      .analyze();
    expect(violations.map((v) => [v.id, v.nodes.map((n) => n.target)])).toEqual([]);
  };
  await capture("report");
  await expect(page.getByText("Project report execution", { exact: true })).toBeVisible();
  const question = "What happens if Authentication remains blocked?";
  await ask("What depends on it?");
  await expect(answer).toContainText("Clarification needed");
  const execution = page.getByRole("list", { name: "Project question execution" });
  await expect(execution).toContainText("Clarification required");
  const received = page.waitForResponse(
    (response) => response.url().endsWith("/questions") && response.request().method() === "POST",
  );
  await ask(question);
  const trace = JSON.parse((await received).headers()["x-orchestrix-workflow"]!);
  await expect(execution.getByRole("listitem")).toHaveCount(trace.events.length);
  await expect(execution.locator(".execution-note strong")).toHaveText(
    trace.events.map((event: { tool: string }) => event.tool + " · Completed"),
  );
  await expect(page.getByText("Run " + trace.correlation_id)).toBeVisible();
  const impact = execution.locator("summary").filter({ hasText: "Selected task paths" });
  await impact.focus();
  await page.keyboard.press("Enter");
  await expect(execution.getByText("Reachable tasks · 2").last()).toBeVisible();
  await expect(answer.getByRole("list", { name: "Path to Quality Assurance" })).toHaveText(
    "AuthenticationCheckoutQuality Assurance",
  );
  await expect(answer).not.toContainText("Marketing");
  await expect(answer).toContainText("Schedule not assessed");
  const source = answer.getByRole("button", {
    name: password ? /#42/ : /Release validation checklist/,
  });
  await expect(source).toBeVisible();
  await page.evaluate(() => window.scrollTo(0, 0));
  for (const theme of ["paper", "graphite"]) {
    if (theme === "graphite") await button("Switch to dark theme").click();
    for (const [device, width, height] of [
      ["desktop", 1440, 960],
      ["tablet", 820, 1080],
      ["mobile", 390, 844],
    ] as const) {
      await page.setViewportSize({ width, height });
      await capture(device + "-" + theme);
    }
  }
  await source.focus();
  await page.keyboard.press("Enter");
  const dialog = page.getByRole("dialog", { name: "Inspect citation" });
  await expect(dialog.locator("mark")).toContainText(password ? "OAuth" : "Authentication");
  await capture("citation", false);
  await page.keyboard.press("Escape");
  await expect(source).toBeFocused();
  await ask("Why is Marketing potentially affected?");
  await expect(answer).toContainText("Insufficient evidence");
  await expect(answer.getByRole("button")).toHaveCount(0);
  await ask("What depends on Authentication?");
  await answer.getByRole("link", { name: "Explore dependencies for Authentication" }).click();
  await expect(page).toHaveURL(project.url + "/dependencies?task=" + root.id);
  expect(await graph()).toEqual(before);
});
