import { expect, test } from "@playwright/test";
import { apiWrite, live, register, signInViaForm } from "./live-support";

test.skip(!live, "Requires an explicitly enabled disposable FastAPI and PostgreSQL stack.");

test("creates and administers a workspace using actual cookies, API writes and PostgreSQL", async ({
  page,
}) => {
  const account = await register(page, "Workspace QA manager");
  await page.goto("/app/login?next=//outside.invalid");
  await expect(page).toHaveURL("/");
  await expect(page.getByRole("link", { name: /review app/i })).toHaveCount(0);
  await signInViaForm(page, account);
  await page.getByRole("button", { name: "New workspace" }).click();
  await page.getByLabel("Workspace name").fill("Platform QA workspace");
  await page.getByRole("button", { name: "Create workspace" }).click();
  await expect(page.getByRole("heading", { name: "Platform QA workspace" })).toBeVisible();
  const workspacePath = new URL(page.url()).pathname;
  await page.goto("/app" + workspacePath);
  await expect(page).toHaveURL(workspacePath);
  await expect(page.getByRole("heading", { name: "Platform QA workspace" })).toBeVisible();
  await expect(page.locator('a[href^="/app"]')).toHaveCount(0);
  await page.reload();
  await page.getByRole("link", { name: "Workspace settings" }).click();
  await page.getByLabel("Description").fill("Validated against disposable PostgreSQL.");
  await page.getByRole("button", { name: "Save settings" }).click();
  await expect(page.getByText("Workspace settings saved.")).toBeVisible();
  const saved = await page.request.get("/api/v1" + workspacePath);
  expect(await saved.json()).toMatchObject({
    description: "Validated against disposable PostgreSQL.",
  });
  await page.getByRole("button", { name: "Manage Workspace QA manager" }).click();
  await page.getByRole("button", { name: "Revoke administrator access" }).click();
  await expect(page.getByRole("alert")).toHaveText(
    "The workspace needs at least one active administrator.",
  );
  await page.keyboard.press("Escape");
  expect((await apiWrite(page.request, "/auth/logout", "POST")).status()).toBe(204);
  await page.getByRole("link", { name: "All workspaces" }).click();
  await expect(page.getByRole("heading", { name: "Your session expired" })).toBeVisible();
  await signInViaForm(page, account);
  await expect(page.getByRole("link", { name: /Platform QA workspace/ })).toBeVisible();
  await page.getByRole("button", { name: "Account menu" }).click();
  await page.getByRole("button", { name: "Sign out", exact: true }).click();
  await page.getByRole("button", { name: "Confirm sign out" }).click();
  await expect(page.getByRole("button", { name: "Sign in", exact: true })).toBeVisible();
  expect((await page.request.get("/api/v1/auth/me")).status()).toBe(401);
});
