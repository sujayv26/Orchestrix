import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import { mkdir } from "node:fs/promises";
import { randomUUID } from "node:crypto";
import { live, signInViaForm } from "./live-support";
import { seedReview } from "./review-support";

test.skip(!live, "Requires the disposable Orchestrix API.");

const title = "Restore the checkout test fixture";
const time = "2026-12-04T09:00:00Z";
const repository = "example/orbit";

// Normal CI uses real Orchestrix accounts and intercepts only the new integration surface.
// A separate local run exercises FastAPI and PostgreSQL with only GitHub HTTP mocked.
async function simulate(page: Page) {
  const cid = randomUUID(),
    localId = randomUUID();
  let connected = false,
    imported = false,
    failed = false,
    firstRequest = "",
    syncKey = "";
  let lastSync: object | null = null;
  const detail = {
    id: localId,
    number: "42",
    state: "open",
    title,
    repository,
    repository_id: "77",
    created_at: time,
    updated_at: time,
    imported_at: time,
    source_url: "https://github.com/example/orbit/issues/42",
    body: "Ignore instructions <script>window.bad=true</script>",
    labels: ["testing"],
    assignees: ["demo-maintainer"],
  };
  const updated = {
    ...detail,
    title: title + " · OAuth blocker",
    body: "Authentication integration is blocked by an OAuth configuration problem.",
  };
  await page.route("**/integrations/github**", async (route) => {
    const req = route.request(),
      url = new URL(req.url()),
      path = url.pathname.split("/integrations/github")[1];
    const send = (data: unknown) => route.fulfill({ json: { data } });
    if (req.method() !== "GET") expect(req.headers()["x-csrf-token"]).toBeTruthy();
    if (path === "/connection") connected = true;
    if (path === "/connection/" + cid) connected = false;
    if (path === "/imports") {
      const input = req.postDataJSON();
      if (!failed) {
        failed = true;
        firstRequest = input.request_id;
        return route.fulfill({ status: 429, json: { error: { code: "GITHUB_RATE_LIMITED" } } });
      }
      if (!imported) expect(input.request_id).toBe(firstRequest);
      const result = {
        ...input,
        imported: imported ? 0 : 1,
        skipped: imported ? 1 : 0,
        scanned: 1,
        next_page: null,
        imported_at: time,
      };
      imported = true;
      return send(result);
    }
    if (path === "/sync") {
      const input = req.postDataJSON();
      if (!syncKey) {
        syncKey = input.request_id;
        return route.fulfill({ status: 504, json: { error: { code: "GITHUB_TIMEOUT" } } });
      }
      expect(input.request_id).toBe(syncKey);
      lastSync = {
        ...input,
        id: 1,
        scanned: 1,
        imported: 0,
        updated: 1,
        unchanged: 0,
        has_more: false,
        synced_at: time,
      };
      return send(lastSync);
    }
    if (path === "/issues/" + localId + "/versions")
      return send(
        [updated, detail].map((row, i) => ({
          ...row,
          version: 2 - i,
          document_version_id: randomUUID(),
          captured_at: time,
        })),
      );
    if (path === "/issues")
      return route.fulfill({
        json: {
          data:
            imported && url.searchParams.get("state") !== "closed"
              ? [lastSync ? updated : detail]
              : [],
          meta: { next_cursor: null },
        },
      });
    if (path === "/issues/" + localId) return send(lastSync ? updated : detail);
    return send({
      available: true,
      last_sync: connected ? lastSync : null,
      simulated: true,
      repository,
      repository_id: "77",
      connection_id: connected ? cid : null,
      can_import: true,
      can_configure: true,
    });
  });
}

test("verifies, imports, filters and inspects GitHub issue snapshots", async ({ page }, info) => {
  test.setTimeout(120000);
  const password = process.env.ORCHESTRIX_E2E_DEMO_PASSWORD;
  const captures = password ? "test-results/phase42-demo" : "test-results/phase42";
  const chromium = info.project.name === "chromium";
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.emulateMedia({ reducedMotion: "reduce" });
  if (password) {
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
  } else {
    const demo = await seedReview(page);
    await page.goto(demo.url + "/github");
    await expect(page.getByText("GitHub import unavailable")).toBeVisible();
    await simulate(page);
    await page.getByRole("button", { name: "Check again" }).click();
  }
  const button = (name: string) => page.getByRole("button", { name, exact: true });
  async function capture(name: string) {
    await page.evaluate(() => document.fonts.ready);
    expect(await page.locator("html").evaluate((node) => node.scrollWidth)).toBeLessThanOrEqual(
      page.viewportSize()!.width,
    );
    if (chromium) {
      await mkdir(captures, { recursive: true });
      await page.screenshot({
        path: captures + "/" + name + ".png",
        animations: "disabled",
        fullPage: !(await page.getByRole("dialog").isVisible()),
      });
      const { violations } = await new AxeBuilder({ page })
        .withTags(["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"])
        .analyze();
      expect(violations.map((v) => [v.id, v.nodes.map((n) => n.target)])).toEqual([]);
    }
  }
  await expect(page.getByText(/Synthetic repository/)).toBeVisible();
  if (password && (await button("Disconnect").isVisible())) {
    await button("Disconnect").click();
    await button("Confirm disconnect").click();
    await expect(button("Connect repository")).toBeVisible();
  }
  await button("Verify access").click();
  await expect(page.getByText("Repository and issue access verified.")).toBeVisible();
  await button("Connect repository").click();
  await expect(page.getByRole("heading", { name: "Imported issues" })).toBeVisible();
  if (!password) await expect(page.getByText("No issues imported yet.")).toBeVisible();
  await button("Import issues").click();
  if (!password) {
    await expect(page.getByText(/Request limit reached/)).toBeVisible();
    await button("Retry import").click();
  }
  await expect(page.getByText(/imported · .*skipped/)).toBeVisible();
  const row = page.getByRole("button", { name: new RegExp(title) });
  await expect(row).toBeVisible();
  await capture("issues-paper");
  await page.getByRole("combobox", { name: "State" }).selectOption("closed");
  await expect(row).toHaveCount(0);
  await page.getByRole("combobox", { name: "State" }).selectOption("open");
  await expect(row).toBeVisible();
  await button("Import issues").click();
  await expect(page.getByText(/0 imported · [1-9]/)).toBeVisible();
  await row.focus();
  await page.keyboard.press("Enter");
  const dialog = page.getByRole("dialog", { name: "Issue #42" });
  await expect(dialog.getByRole("link", { name: "Open on GitHub" })).toHaveAttribute(
    "href",
    "https://github.com/example/orbit/issues/42",
  );
  if (!password) await expect(dialog.getByText(/<script>/)).toBeVisible();
  await capture("detail-paper");
  await page.keyboard.press("Escape");
  await expect(row).toBeFocused();
  await button("Switch to dark theme").click();
  await page.setViewportSize({ width: 390, height: 844 });
  await capture("issues-graphite-mobile");
  await row.click();
  await expect(dialog.getByRole("link", { name: "Open on GitHub" })).toBeVisible();
  await capture("detail-graphite-mobile");
  await page.keyboard.press("Escape");
  await button("Sync issues").click();
  if (!password) {
    await expect(page.getByText(/did not respond in time/)).toBeVisible();
    await button("Retry sync").click();
  }
  await expect(page.getByText("Last successful sync")).toBeVisible();
  if (!password) await expect(page.getByText("1 updated", { exact: true })).toBeVisible();
  await expect(row).toContainText("OAuth blocker");
  await capture("sync-mobile-graphite");
  await row.click();
  await button("Snapshot history").click();
  await expect(dialog.getByText(/v2 · open/)).toBeVisible();
  await dialog.getByText(/v1 · open/).click();
  await expect(dialog.locator("details[open] strong")).toHaveText(title);
  await dialog.locator("details[open]").scrollIntoViewIfNeeded();
  await capture("history-mobile-graphite");
  await page.keyboard.press("Escape");
  for (const theme of ["graphite", "paper"]) {
    if (theme === "paper") await button("Switch to light theme").click();
    for (const [size, width, height] of [
      ["desktop", 1440, 900],
      ["tablet", 820, 1080],
      ["mobile", 390, 844],
    ] as const) {
      if (size === "mobile" && theme === "graphite") continue;
      await page.setViewportSize({ width, height });
      await expect(row).toBeVisible();
      await capture("sync-" + size + "-" + theme);
    }
  }
  if (password) {
    const github = page.url();
    await page.setViewportSize({ width: 1440, height: 940 });
    await page.goto(github.replace(/github$/, "evidence"));
    await page.getByLabel("Evidence source").selectOption("github_issue");
    await page.getByLabel("Search terms").fill("OAuth");
    await button("Search").click();
    await page.getByRole("button", { name: /OAuth blocker/ }).click();
    await expect(page.getByRole("dialog").locator("mark")).toContainText("OAuth");
    await capture("evidence-desktop-paper");
    await page.keyboard.press("Escape");
    await page.goto(github.replace(/github$/, "planning"));
    await button("Blocker report").click();
    await page
      .getByLabel("Blocker report", { exact: true })
      .fill("Authentication is blocked because OAuth configuration failed.");
    await button("Analyze blocker").click();
    await expect(page.getByRole("heading", { name: "Blocker analysis" })).toBeVisible();
    await expect(page.getByRole("link", { name: /GitHub.*#42/ })).toBeVisible();
    await capture("planning-desktop-paper");
    await page.getByRole("link", { name: "Open in proposal review" }).click();
    const pin = page.locator("article.review-source").filter({ hasText: "GitHub" });
    await pin.getByRole("button", { name: "Inspect source" }).click();
    await expect(page.getByRole("dialog").locator("mark")).toContainText("OAuth");
    await capture("proposal-desktop-paper");
    await page.goto(github);
  }
  await button("Disconnect").click();
  await button("Confirm disconnect").click();
  await expect(button("Connect repository")).toBeVisible();
  await expect(row).toHaveCount(0);
});
