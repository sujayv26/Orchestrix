import { randomUUID } from "node:crypto";
import { test, expect } from "@playwright/test";
import { apiWrite, live, register, signInViaForm, testCode } from "./live-support";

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
  if (info.project.name === "chromium")
    await page.screenshot({
      path: "test-results/phase6/verification.png",
      maskColor: "#eef0f4",
      mask: [page.getByLabel("Email", { exact: true })],
      animations: "disabled",
    });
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
  if (info.project.name === "chromium")
    await page.screenshot({ path: "test-results/phase6/workspace.png", animations: "disabled" });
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
  if (process.env.ORCHESTRIX_E2E_SAAS === "1") {
    const capture = async (name: string) => {
      if (info.project.name === "chromium")
        await page.screenshot({
          path: "test-results/phase6/" + name + ".png",
          animations: "disabled",
        });
    };
    await expect(page.getByRole("link", { name: "Projects in Personal workspace" })).toBeVisible();
    await expect(page.getByRole("heading", { name: "Task progress" })).toBeVisible();
    await page.getByRole("link", { name: "Projects in Personal workspace" }).click();
    await page.getByRole("button", { name: "Record pilot" }).click();
    await capture("pilot");
    for (const k of ["Manual", "Assisted"]) {
      const group = page.getByRole("group", { name: k });
      await group.getByLabel("Seconds").fill(k === "Manual" ? "180" : "165");
      await group.getByLabel("Corrections").fill("1");
      await group.getByLabel("Correct result").check();
    }
    await page.getByLabel(/Helpfulness/).fill("4");
    await page.getByLabel(/I agree/).check();
    await page.getByRole("button", { name: "Submit comparison" }).click();
    await expect(page.getByText(/Pair recorded/)).toBeVisible();
    await page.keyboard.press("Escape");
    await page.getByRole("button", { name: "Workspace analytics" }).click();
    await expect(page.getByText(/1 correct pair/)).toBeVisible();
    await page.getByLabel("Date range").selectOption("7");
    await expect(page.getByText("Local rehearsal", { exact: true })).toBeVisible();
    await capture("analytics");
    await page.getByText(/1 correct pair/).scrollIntoViewIfNeeded();
    await capture("pilot-results");
    await page.setViewportSize({ width: 375, height: 812 });
    await page.getByLabel("Daily metric").selectOption("projects");
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
    ).toBeTruthy();
    await capture("mobile-analytics");
    await page.keyboard.press("Escape");
    await page.setViewportSize({ width: 1280, height: 820 });
  }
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

test("invited viewer can trace a blocker but cannot change the plan", async ({
  page,
  browser,
}, info) => {
  test.skip(process.env.ORCHESTRIX_E2E_SAAS !== "1", "Requires SaaS intake.");
  test.setTimeout(90000);
  await page.setViewportSize({ width: 1440, height: 960 });
  const capture = async (name: string) => {
    if (info.project.name === "chromium")
      await page.screenshot({
        path: "test-results/phase6/" + name + ".png",
        animations: "disabled",
        fullPage: true,
      });
  };
  const viewer = await register(page, "Team Reviewer");
  const manager = await register(page, "Team Manager");
  await page.goto("/");
  await signInViaForm(page, manager);
  await expect(page.getByRole("button", { name: "New workspace" })).toBeVisible();
  const space = await apiWrite(page.request, "/workspaces", "POST", {
    name: "Gateway Engineering",
  });
  expect(space.status()).toBe(201);
  const ws = (await space.json()).id;
  const invite = await apiWrite(page.request, "/beta/spaces/" + ws + "/invite", "POST", {
    email: viewer.email,
    role: "viewer",
  });
  expect(invite.status()).toBe(204);
  const project = await apiWrite(page.request, "/workspaces/" + ws + "/projects", "POST", {
    name: "Checkout integration",
    status: "active",
  });
  expect(project.status()).toBe(201);
  const api = "/projects/" + (await project.json()).data.id;
  const url = "/workspaces/" + ws + api;
  const ids: string[] = [];
  let version = 1;
  async function add(path: string, data: object) {
    const response = await apiWrite(page.request, api + path, "POST", data, {
      "X-Expected-Project-Version": String(version),
    });
    expect(response.status()).toBe(201);
    const body = await response.json();
    version = body.meta.project_version;
    return body.data.id as string;
  }
  for (const title of ["Authentication", "Checkout", "Quality Assurance", "Release notes"]) {
    ids.push(await add("/tasks", { title, status: ids.length ? "todo" : "blocked" }));
  }
  for (const i of [0, 1]) {
    await add("/dependencies", { prerequisite_task_id: ids[i], dependent_task_id: ids[i + 1] });
  }
  const note = await apiWrite(page.request, api + "/documents", "POST", {
    title: "Gateway smoke test",
    content:
      "Authentication is blocked by an expired test fixture. Checkout depends on Authentication.",
  });
  expect(note.status()).toBe(201);
  await page.goto(url);
  await expect(page.getByRole("heading", { name: "Task progress" })).toBeVisible();
  await expect(
    page.getByRole("region", { name: "Recent activity" }).getByRole("list"),
  ).toBeVisible();
  await capture("project");
  await page.goto(url + "/dependencies");
  const graph = page.getByRole("region", { name: "Directed task graph" });
  await expect(graph.locator(".react-flow__edge")).toHaveCount(2);
  await graph.getByRole("button", { name: /Authentication/ }).press("Enter");
  await expect(graph.locator(".dependency-edge-highlight")).toHaveCount(2);
  await capture("dependencies");
  await page.goto(url + "/intelligence");
  await page
    .getByLabel("Ask about this project")
    .fill("What happens if Authentication remains blocked?");
  await page.getByRole("button", { name: "Ask", exact: true }).click();
  await expect(page.getByRole("region", { name: "Project answer" })).toContainText(
    "Quality Assurance",
  );
  await expect(page.getByRole("list", { name: "Project question execution" })).toBeVisible();
  await capture("execution");
  const guest = await browser.newPage({ baseURL: "http://127.0.0.1:5178" });
  try {
    await guest.goto("/");
    await signInViaForm(guest, viewer);
    await guest.getByRole("button", { name: "Accept invitation" }).click();
    await expect(guest.getByRole("link", { name: /Gateway Engineering/ })).toBeVisible();
    expect((await guest.request.get("/api/v1" + api + "/graph")).status()).toBe(200);
    const rejected = await apiWrite(
      guest.request,
      api + "/tasks",
      "POST",
      { title: "Denied" },
      { "X-Expected-Project-Version": String(version) },
    );
    expect(rejected.status()).toBe(403);
    expect((await guest.request.get("/api/v1/beta/analytics?space=" + ws)).status()).toBe(403);
  } finally {
    await guest.close();
  }
});
