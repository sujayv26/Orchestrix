import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page, type TestInfo } from "@playwright/test";
import { live } from "./live-support";
import { seedReview, seedSubmittedReview } from "./review-support";

test.skip(!live, "Requires a disposable FastAPI and PostgreSQL stack.");
test.use({ hasTouch: true });

const widths = [320, 390, 768, 834, 1024, 1440];
const tags = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"];

async function inspectLayout(page: Page, info: TestInfo, screen: string) {
  await page.evaluate(() => document.fonts.ready);
  const root = page.locator("html");
  for (const [layout, width, theme] of [
    ["desktop", 1440, "paper"],
    ["mobile", 390, "graphite"],
  ] as const) {
    if (theme === "graphite")
      await page.getByRole("button", { name: "Switch to dark theme" }).click();
    await expect(root).toHaveAttribute("data-theme", theme);
    for (const viewportWidth of widths) {
      await page.setViewportSize({ width: viewportWidth, height: 900 });
      const overlap = await root.evaluate((element) => {
        const project = element.querySelector(".breadcrumb .switch-project");
        const actions = element.querySelector(".masthead-actions");
        return project && actions
          ? project.getBoundingClientRect().right > actions.getBoundingClientRect().left
          : false;
      });
      expect.soft(overlap, `${screen} project switcher at ${viewportWidth} px`).toBe(false);
      expect
        .soft(
          await root.evaluate((element) => element.scrollWidth),
          `${screen} ${theme} at ${viewportWidth} px`,
        )
        .toBeLessThanOrEqual(viewportWidth);
    }
    await page.setViewportSize({ width, height: layout === "desktop" ? 900 : 844 });
    await scan(page, info, screen + "-" + theme);
    if (info.project.name === "chromium")
      await page.screenshot({
        path: `test-results/gallery/${layout}/${screen}.png`,
        fullPage: true,
        animations: "disabled",
      });
  }
  await page.getByRole("button", { name: "Switch to light theme" }).click();
}

async function scan(page: Page, info: TestInfo, name: string) {
  // Keep the automated rules in Chromium, with layout and interaction checks in every engine.
  if (info.project.name !== "chromium") return;
  const { violations, incomplete, passes } = await new AxeBuilder({ page })
    .withTags(tags)
    .analyze();
  const report = {
    rulesPassed: passes.length,
    violations: violations.map(({ id, nodes }) => ({
      id,
      nodes: nodes.map((node) => node.target),
    })),
    manualReview: incomplete.map(({ id, nodes }) => ({
      id,
      nodes: nodes.map((node) => ({ target: node.target, reason: node.failureSummary })),
    })),
  };
  await info.attach(name + "-axe", {
    body: JSON.stringify(report, null, 2),
    contentType: "application/json",
  });
  expect.soft(report.violations, name + " WCAG 2.2 AA axe findings").toEqual([]);
}

test("checks both themes and six widths across the primary screens", async ({ page }, info) => {
  test.setTimeout(240_000);
  await page.emulateMedia({ colorScheme: "light", reducedMotion: "reduce" });
  await page.goto("/?access=signin");
  const signIn = page.getByRole("button", { name: "Sign in", exact: true });
  await expect(signIn).toBeVisible();
  await page.keyboard.press("Tab");
  const skip = page.getByRole("link", { name: "Skip to main content" });
  await expect(skip).toBeFocused();
  await expect(skip).toBeInViewport();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("main")).toBeFocused();
  await inspectLayout(page, info, "01-sign-in");

  const seed = await seedReview(page);
  const review = await seedSubmittedReview(page, seed);
  await page.goto("/");
  await expect(page.getByRole("link", { name: /^Release Engineering/ })).toBeVisible();
  await inspectLayout(page, info, "02-workspaces");
  await page.goto(`/workspaces/${seed.workspaceId}/settings`);
  await expect(page.getByRole("button", { name: "Manage Avery Chen" })).toBeVisible();
  await inspectLayout(page, info, "03-workspace-settings");
  await page.goto(`/workspaces/${seed.workspaceId}`);
  await expect(page.getByRole("link", { name: /^Relay Release/ })).toBeVisible();
  await inspectLayout(page, info, "04-projects");
  await page.goto(seed.url);
  await expect(page.getByRole("link", { name: "To do 4 tasks" })).toBeVisible();
  await inspectLayout(page, info, "05-project-overview");
  await page.goto(seed.url + "/tasks");
  const task = page.getByRole("button", { name: "Authentication", exact: true });
  await expect(task).toBeVisible();
  await inspectLayout(page, info, "06-tasks");
  await task.focus();
  await page.keyboard.press("Enter");
  const drawer = page.getByRole("dialog", { name: "Task details" });
  await expect(drawer).toBeVisible();
  await expect(drawer.getByRole("button", { name: "Close dialog" })).toBeFocused();
  await expect(drawer.getByRole("button", { name: "Edit task" })).toBeVisible();
  await page.keyboard.press("Shift+Tab");
  expect(await drawer.evaluate((element) => element.contains(document.activeElement))).toBe(true);
  await page.keyboard.press("Tab");
  expect(await drawer.evaluate((element) => element.contains(document.activeElement))).toBe(true);
  await scan(page, info, "task-drawer-paper");
  await page.keyboard.press("Escape");
  await expect(task).toBeFocused();
  const openNavigation = page.getByRole("button", { name: "Open navigation" });
  await openNavigation.tap();
  const navigation = page.getByRole("dialog", { name: "Workspace navigation" });
  await expect(navigation.getByRole("link", { name: "All workspaces" })).toBeVisible();
  await expect(navigation.getByRole("button", { name: "Close dialog" })).toBeFocused();
  await page.keyboard.press("Shift+Tab");
  expect(await navigation.evaluate((element) => element.contains(document.activeElement))).toBe(
    true,
  );
  await scan(page, info, "mobile-navigation-paper");
  await navigation.getByRole("button", { name: "Close dialog" }).tap();
  await expect(openNavigation).toBeFocused();

  await page.goto(seed.url + "/dependencies?task=" + seed.tasks[0]);
  const graph = page.getByRole("region", { name: "Directed task graph" });
  await expect(graph.locator(".dependency-edge-highlight")).toHaveCount(2);
  const alternative = page.getByRole("button", { name: "Relationships", exact: true });
  await alternative.focus();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("button", { name: "Checkout", exact: true }).first()).toBeVisible();
  await page.getByRole("button", { name: "Graph", exact: true }).click();
  await expect(graph.locator(".dependency-edge-highlight")).toHaveCount(2);
  await expect(graph.locator(".react-flow__edge.animated")).toHaveCount(0);
  await inspectLayout(page, info, "07-dependencies");

  await page.goto(seed.url + "/evidence");
  await page.getByRole("searchbox", { name: "Search terms" }).fill("Authentication");
  await page.getByRole("button", { name: "Search", exact: true }).click();
  await expect(page.getByText("1 result · keyword retrieval")).toBeVisible();
  await inspectLayout(page, info, "08-evidence");
  await page.goto(seed.url + "/planning");
  await expect(page.getByRole("heading", { name: "Plan input" })).toBeVisible();
  await inspectLayout(page, info, "09-planning");
  await page.goto(review.url);
  await expect(page.getByRole("heading", { name: "Gateway validation update" })).toBeVisible();
  await inspectLayout(page, info, "10-proposal-review");
  await page.goto(seed.url + "/audit");
  await expect(page.locator("summary").filter({ hasText: "Proposal submitted" })).toBeVisible();
  await inspectLayout(page, info, "11-audit");
});
