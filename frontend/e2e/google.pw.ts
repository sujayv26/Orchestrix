import { randomUUID } from "node:crypto";
import { expect, test, type Page } from "@playwright/test";
import { liveOrigin } from "./live-support";

test.skip(process.env.ORCHESTRIX_E2E_GOOGLE !== "1", "Dedicated offline Google test server only");
test.use({ trace: "off", screenshot: "off", video: "off" });

async function mockGoogle(page: Page) {
  const subject = randomUUID();
  // A browser can follow the initial 302 without a second Playwright route event.
  // Read the local redirect first so the test never needs a network call to Google.
  await page.route("**/api/v1/auth/google/start", async (route) => {
    const response = await page.request.get("/api/v1/auth/google/start", { maxRedirects: 0 });
    expect(response.status()).toBe(302);
    const url = response.headers().location;
    if (!url) throw new Error("Google redirect missing");
    expect(new URL(url).origin).toBe("https://accounts.google.com");
    await route.fulfill({
      status: 200,
      contentType: "text/html",
      body: "<script>location.replace(" + JSON.stringify(url) + ")</script>",
    });
  });
  await page.route("https://accounts.google.com/**", async (route) => {
    const query = new URL(route.request().url()).searchParams;
    expect(query.get("client_id")).toBe("offline-browser");
    expect(query.get("scope")).toBe("openid email profile");
    expect(query.get("code_challenge_method")).toBe("S256");
    const callback = new URL(liveOrigin + "/api/v1/auth/google/callback");
    expect(query.get("redirect_uri")).toBe(callback.href);
    callback.searchParams.set("code", subject + "." + query.get("nonce"));
    callback.searchParams.set("state", query.get("state") ?? "");
    await route.fulfill({ status: 302, headers: { location: callback.href } });
  });
}

test("Google onboarding, isolation, session restoration and reauthentication", async ({
  page,
  browser,
}, info) => {
  test.setTimeout(75000);
  page.setDefaultTimeout(12500);
  const capture = async (name: string) => {
    if (info.project.name === "chromium")
      await page.screenshot({
        path: "test-results/google/" + name + ".png",
        animations: "disabled",
        fullPage: true,
      });
  };
  await mockGoogle(page);
  await page.goto("/?access=signin");
  const login = page.getByRole("link", { name: "Continue with Google" });
  await expect(login).toBeVisible();
  await page.setViewportSize({ width: 390, height: 844 });
  await expect
    .poll(() => page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
    .toBeTruthy();
  await capture("mobile-sign-in");
  await page.setViewportSize({ width: 1360, height: 880 });
  await capture("sign-in");
  await login.click();
  await page.getByRole("button", { name: "New workspace" }).click();
  await page.getByLabel("Workspace name").fill("Release Engineering");
  await capture("workspace");
  await page.getByRole("button", { name: "Create workspace" }).click();
  await page.getByRole("button", { name: "New project" }).click();
  await page.getByLabel("Project name").fill("Launch readiness");
  await page.getByRole("button", { name: "Create project" }).click();
  await expect(page).toHaveURL(/\/projects\/[a-f0-9-]+$/);
  const project = page.url().split("/").pop();
  await page.reload();
  await expect(page.getByRole("heading", { name: "Task progress" })).toBeVisible();
  await capture("project");
  const outsider = await browser.newPage({ baseURL: liveOrigin });
  await mockGoogle(outsider);
  await outsider.goto("/?access=signin");
  await outsider.getByRole("link", { name: "Continue with Google" }).click();
  await expect(outsider.getByRole("button", { name: "New workspace" })).toBeVisible();
  expect((await outsider.request.get("/api/v1/projects/" + project)).status()).toBe(404);
  await outsider.close();
  await page.getByRole("button", { name: "Account menu" }).click();
  await page.getByRole("button", { name: "Sign out", exact: true }).click();
  await page.getByRole("button", { name: "Confirm sign out" }).click();
  await expect(login).toBeVisible();
  expect((await page.request.get("/api/v1/auth/me")).status()).toBe(401);
  await login.click();
  await expect(page.getByRole("link", { name: /Release Engineering/ }).first()).toBeVisible();
  await capture("returning");
  await page.getByText("Account and privacy").click();
  const closure = page.getByRole("button", { name: "Delete account" });
  await closure.click();
  await expect(page.getByRole("button", { name: "Confirm deletion" })).toBeDisabled();
  await page.getByRole("button", { name: "Verify with Google" }).click();
  await expect(page.getByText(/Google verified/)).toBeVisible();
  await closure.click();
  await expect(page.getByRole("button", { name: "Confirm deletion" })).toBeEnabled();
  await capture("reauthentication");
});
