import { randomUUID } from "node:crypto";
import { mkdir } from "node:fs/promises";
import { expect, type Page } from "@playwright/test";
import { apiWrite, register, signInViaForm } from "./live-support";

export const reviewCaptures = "test-results/milestone-3.6-e";

export async function signOutReview(page: Page) {
  await page.getByRole("button", { name: "Account menu" }).click();
  await page.getByRole("button", { name: "Sign out" }).click();
  await page.getByRole("button", { name: "Confirm sign out" }).click();
  await expect(page.getByRole("button", { name: "Sign in", exact: true })).toBeVisible();
}

export async function seedReview(page: Page) {
  const contributor = await register(page, "Avery Chen");
  const viewer = await register(page, "Robin Shah");
  const manager = await register(page, "Morgan Reyes");
  await page.goto("/");
  const actors = [];
  for (const account of [contributor, viewer, manager]) {
    await signInViaForm(page, account);
    await expect(page.getByRole("button", { name: "New workspace" })).toBeVisible();
    const me = await page.request.get("/api/v1/auth/me");
    expect(me.ok()).toBeTruthy();
    actors.push((await me.json()).id as string);
    if (account !== manager) await signOutReview(page);
  }
  const workspace = await apiWrite(page.request, "/workspaces", "POST", {
    name: "Release Engineering",
  });
  expect(workspace.status()).toBe(201);
  const workspaceId = (await workspace.json()).id as string;
  for (const [userId, role] of [
    [actors[0], "contributor"],
    [actors[1], "viewer"],
  ] as const) {
    const member = await apiWrite(page.request, "/workspaces/" + workspaceId + "/members", "POST", {
      user_id: userId,
      role,
    });
    expect(member.status()).toBe(201);
  }
  const project = await apiWrite(page.request, "/workspaces/" + workspaceId + "/projects", "POST", {
    name: "Relay Release",
    status: "active",
  });
  expect(project.status()).toBe(201);
  const projectId = (await project.json()).data.id as string;
  const api = "/projects/" + projectId;
  const url = "/workspaces/" + workspaceId + api;
  let version = 1;
  const tasks = [];
  for (const title of ["Authentication", "Checkout", "Quality Assurance", "Marketing"]) {
    const result = await apiWrite(
      page.request,
      api + "/tasks",
      "POST",
      { title, description: title === "Authentication" ? "Run the integration smoke test." : null },
      { "X-Expected-Project-Version": String(version++) },
    );
    expect(result.status()).toBe(201);
    tasks.push((await result.json()).data.id as string);
  }
  for (const [source, target] of [
    [tasks[0], tasks[1]],
    [tasks[1], tasks[2]],
  ]) {
    const result = await apiWrite(
      page.request,
      api + "/dependencies",
      "POST",
      { prerequisite_task_id: source, dependent_task_id: target },
      { "X-Expected-Project-Version": String(version++) },
    );
    expect(result.status()).toBe(201);
  }
  const note = await apiWrite(page.request, api + "/documents", "POST", {
    title: "Release validation checklist",
    content:
      "🧪 Release context. Authentication is blocked by an expired signing fixture. Rotate it and attach signed smoke-test results before Checkout can advance.",
  });
  expect(note.status()).toBe(201);
  const document = (await note.json()).data;
  return {
    contributor,
    contributorId: actors[0]!,
    viewer,
    manager,
    managerId: actors[2]!,
    workspaceId,
    projectId,
    api,
    url,
    version,
    tasks,
    document,
  };
}

export async function snapshotReview(page: Page, name: string, fullPage = true) {
  await page.evaluate(() => document.fonts.ready);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(
    page.viewportSize()!.width,
  );
  await mkdir(reviewCaptures, { recursive: true });
  await page.screenshot({
    path: reviewCaptures + "/" + name + ".png",
    fullPage,
    animations: "disabled",
  });
}

export async function seedSubmittedReview(
  page: Page,
  fixture: Awaited<ReturnType<typeof seedReview>>,
) {
  const created = await apiWrite(
    page.request,
    fixture.api + "/proposals",
    "POST",
    {
      proposal_type: "task_update",
      title: "Gateway validation update",
      summary: "Update the integration smoke test.",
      operations: [
        {
          operation: "update_task",
          task_id: fixture.tasks[0],
          changes: { description: "Attach the signed gateway smoke test." },
        },
      ],
      sources: [
        { document_version_id: fixture.document.current.id, excerpt_start: 2, excerpt_end: 18 },
      ],
    },
    { "Idempotency-Key": randomUUID() },
  );
  expect(created.status()).toBe(201);
  const proposalId = (await created.json()).data.id as string;
  const plan = "/plans/" + proposalId;
  expect((await apiWrite(page.request, plan + "/validate", "POST")).status()).toBe(200);
  expect(
    (
      await apiWrite(page.request, plan + "/submit", "POST", undefined, {
        "Idempotency-Key": randomUUID(),
      })
    ).status(),
  ).toBe(200);
  return { proposalId, plan, url: fixture.url + "/proposals?proposal=" + proposalId };
}
