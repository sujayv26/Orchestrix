import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

test("signed-out visitors can trace impact, tour verified screens and enter restricted access", async ({
  page,
}, info) => {
  await page.route("**/api/v1/auth/me", (route) => route.fulfill({ status: 401 }));
  await page.route("**/api/v1/auth/options", (route) =>
    route.fulfill({ json: { register: false, reset: false } }),
  );
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("One blocker");
  await page.getByRole("button", { name: "Resolve blocker" }).click();
  await expect(page.getByText("Blocker cleared")).toBeVisible();
  await page.getByRole("button", { name: "Reset example" }).click();
  for (const width of [1440, 768, 375, 320]) {
    await page.setViewportSize({ width, height: 900 });
    await page.evaluate(() => document.fonts.ready.then(() => true));
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
    ).toBeTruthy();
    if (info.project.name === "chromium" && width !== 320)
      await page.screenshot({
        path: "test-results/phase6/landing-" + width + ".png",
        fullPage: true,
      });
  }
  await page.getByRole("link", { name: "Explore demo" }).click();
  await page.getByRole("button", { name: "Evidence" }).click();
  await expect(page.getByRole("img", { name: /Project Intelligence/ })).toBeVisible();
  await page.getByRole("button", { name: "Review" }).click();
  await expect
    .poll(() => page.locator("#demo img").evaluate((img) => (img as HTMLImageElement).naturalWidth))
    .toBeGreaterThan(0);
  await page.getByRole("button", { name: "Switch to dark theme" }).click();
  if (info.project.name === "chromium") {
    const report = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"])
      .analyze();
    expect(report.violations).toEqual([]);
  }
  await page.getByRole("link", { name: "Get started" }).click();
  await expect(page.getByText(/Registration is closed/)).toBeVisible();
  await page.getByRole("link", { name: "Sign in", exact: true }).click();
  await expect(page.getByLabel("Email")).toBeVisible();
});
