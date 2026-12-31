import { randomUUID } from "node:crypto";
import { test, expect } from "@playwright/test";
import { live, signInViaForm, testCode } from "./live-support";

test.skip(!live, "Requires disposable PostgreSQL and the private test mailbox.");
test.use({ trace: "off", screenshot: "off", video: "off" });

test("verify email, resume onboarding, create projects and recover a verified account", async ({
  page,
}, info) => {
  test.setTimeout(65000);
  const email = randomUUID() + "@example.test";
  const password = randomUUID();
  await page.goto("/");
  await page.getByRole("link", { name: "Get started" }).click();
  await expect(page.getByRole("button", { name: "Send email code" })).toBeVisible();
  if (info.project.name === "chromium")
    await page.screenshot({ path: "test-results/phase6/register.png", animations: "disabled" });
  await page.getByLabel("Email", { exact: true }).fill(email);
  await page.getByRole("button", { name: "Send email code" }).click();
  await expect(page.getByLabel("Email code")).toBeVisible();
  await page.reload();
  await page.getByRole("button", { name: "I have a code" }).click();
  await page.getByLabel("Email", { exact: true }).fill(email);
  await page.getByLabel("Email code").fill(await testCode(email, "register"));
  await page.getByLabel("Full name").fill("Sample Reviewer");
  await page.getByLabel("New password").fill(password);
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByText(/Email confirmed/)).toBeVisible();
  await signInViaForm(page, { email, password });
  await page.getByRole("button", { name: "New workspace" }).click();
  await page.getByLabel("Workspace name").fill("Personal workspace");
  await page.getByRole("button", { name: "Create workspace" }).click();
  await expect(page.getByRole("heading", { name: "No projects" })).toBeVisible();
  await page.reload();
  await page.getByRole("button", { name: "New project" }).click();
  await page.getByLabel("Use a sample project").check();
  if (info.project.name === "chromium")
    await page.screenshot({ path: "test-results/phase6/sample.png", animations: "disabled" });
  await page.getByRole("button", { name: "Create sample project" }).click();
  await expect(page).toHaveURL(/\/dependencies$/);
  await expect(page.getByRole("button", { name: /Authentication/ }).first()).toBeVisible();
  await page.getByRole("link", { name: "Projects in Personal workspace" }).click();
  await page.getByRole("button", { name: "New project" }).click();
  await page.getByLabel("Project name").fill("Release plan");
  await page.getByRole("button", { name: "Create project" }).click();
  await expect(page).toHaveURL(/\/projects\/[a-f0-9-]+$/);
  await page.getByRole("button", { name: "Account menu" }).click();
  await page.getByRole("button", { name: "Sign out", exact: true }).click();
  await page.getByRole("button", { name: "Confirm sign out" }).click();
  await page.getByRole("link", { name: "Forgot password?" }).click();
  await page.getByLabel("Email", { exact: true }).fill(email);
  await page.getByRole("button", { name: "Send email code" }).click();
  await page.getByLabel("Email code").fill(await testCode(email, "reset"));
  const next = randomUUID();
  await page.getByLabel("New password").fill(next);
  await page.getByRole("button", { name: "Reset password" }).click();
  await expect(page.getByText(/Your password has changed/)).toBeVisible();
  await signInViaForm(page, { email, password: next });
  await expect(page.getByRole("link", { name: /Personal workspace/ })).toBeVisible();
});
