import { mkdir } from "node:fs/promises";
import { randomUUID } from "node:crypto";
import { expect, test, type Page } from "@playwright/test";
import { apiWrite, live, liveOrigin, register, signInViaForm } from "./live-support";

test.skip(!live, "Requires an explicitly enabled disposable FastAPI and PostgreSQL stack.");

const screenshotPath = "test-results/milestone-3.6-c";

async function capture(page: Page, name: string, fullPage = true) {
  await page.evaluate(() => document.fonts.ready);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(
    page.viewportSize()!.width,
  );
  await mkdir(screenshotPath, { recursive: true });
  await page.screenshot({
    path: `${screenshotPath}/${name}.png`,
    fullPage,
    animations: "disabled",
  });
}

async function currentUser(page: Page) {
  const response = await page.request.get("/api/v1/auth/me");
  expect(response.status()).toBe(200);
  return (await response.json()).id as string;
}

async function seedProject(page: Page, contributorId: string, viewerId: string) {
  const workspaceResponse = await apiWrite(page.request, "/workspaces", "POST", {
    name: "Release Engineering",
  });
  expect(workspaceResponse.status()).toBe(201);
  const workspace = (await workspaceResponse.json()).id as string;
  for (const [user_id, role] of [
    [contributorId, "contributor"],
    [viewerId, "viewer"],
  ]) {
    expect(
      (
        await apiWrite(page.request, `/workspaces/${workspace}/members`, "POST", { user_id, role })
      ).status(),
    ).toBe(201);
  }
  const projectResponse = await apiWrite(
    page.request,
    `/workspaces/${workspace}/projects`,
    "POST",
    {
      name: "Relay Release",
      description:
        "Coordinate gateway validation and rollout readiness across Release Engineering.",
      status: "active",
    },
  );
  expect(projectResponse.status()).toBe(201);
  const projectId = (await projectResponse.json()).data.id as string;
  const projectApi = "/projects/" + projectId;
  const projectUrl = "/workspaces/" + workspace + projectApi;
  const names = [
    "Confirm rollback checklist",
    "Check packaging manifest",
    "Gather release notes",
    "Rehearse restore procedure",
    "Update runbook recipients",
    "Confirm incident commander",
    "Verify staging backups",
    "Prepare operations handoff",
    "Record service owner sign-off",
    "Compare build provenance",
    "Publish internal release brief",
    "Run canary rollout",
    "Validate gateway",
    "Rotate signing fixture",
  ];
  let version = 1;
  let blockedId = "";
  for (const [index, title] of names.entries()) {
    const status =
      index === 13 ? "blocked" : index === 12 ? "in_progress" : index < 7 ? "completed" : "todo";
    const response = await apiWrite(
      page.request,
      projectApi + "/tasks",
      "POST",
      {
        title,
        status,
        priority: status === "blocked" ? "high" : "medium",
        assigned_to: status === "blocked" || status === "in_progress" ? contributorId : null,
        description:
          status === "blocked"
            ? "Confirm the signing fixture before gateway smoke tests can proceed."
            : null,
        due_at: status === "blocked" ? "2028-01-22T17:00:00Z" : null,
      },
      { "X-Expected-Project-Version": String(version) },
    );
    expect(response.status()).toBe(201);
    const payload = await response.json();
    version = payload.meta.project_version as number;
    if (status === "blocked") blockedId = payload.data.id as string;
  }
  const proposal = await apiWrite(
    page.request,
    projectApi + "/proposals",
    "POST",
    {
      proposal_type: "task_update",
      title: "Gateway validation update",
      summary: "Review the notes for the scheduled gateway smoke tests.",
      schema_version: 1,
      operations: [
        {
          operation: "update_task",
          task_id: blockedId,
          changes: { description: "Confirm the fixture and attach validation notes." },
        },
      ],
    },
    { "Idempotency-Key": randomUUID() },
  );
  expect(proposal.status()).toBe(201);
  const proposalPath = "/plans/" + (await proposal.json()).data.id;
  expect(
    (
      await apiWrite(page.request, proposalPath + "/validate", "POST", undefined, {
        "Idempotency-Key": randomUUID(),
      })
    ).status(),
  ).toBe(200);
  expect(
    (
      await apiWrite(page.request, proposalPath + "/submit", "POST", undefined, {
        "Idempotency-Key": randomUUID(),
      })
    ).status(),
  ).toBe(200);
  return { workspace, projectApi, projectUrl, version, blockedId };
}

test("live project metrics, role restrictions, task pagination and versioned edits", async ({
  browser,
  page,
}) => {
  test.setTimeout(90_000);
  const contributorContext = await browser.newContext({ baseURL: liveOrigin });
  const viewerContext = await browser.newContext({ baseURL: liveOrigin });
  try {
    const contributorPage = await contributorContext.newPage();
    const viewerPage = await viewerContext.newPage();
    const manager = await register(page, "Morgan Reyes");
    const contributor = await register(contributorPage, "Riley Chen");
    const viewer = await register(viewerPage, "Jamie Patel");
    for (const [actorPage, account] of [
      [page, manager],
      [contributorPage, contributor],
      [viewerPage, viewer],
    ] as const) {
      await actorPage.goto("/");
      await signInViaForm(actorPage, account);
      await expect(actorPage.getByRole("button", { name: "New workspace" })).toBeVisible();
    }
    const contributorId = await currentUser(contributorPage);
    const viewerId = await currentUser(viewerPage);
    const fixture = await seedProject(page, contributorId, viewerId);
    const tasksUrl = fixture.projectUrl + "/tasks";

    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto(fixture.projectUrl);
    await expect(page.getByRole("heading", { name: "Relay Release" })).toBeVisible();
    await expect(page.getByRole("link", { name: "Completed 7 tasks" })).toBeVisible();
    await expect(page.getByRole("link", { name: "Blocked 1 task" })).toBeVisible();
    await expect(page.getByText("Gateway validation update")).toBeVisible();
    await expect(page.getByRole("heading", { name: "Recent activity" })).toBeVisible();
    await expect(page.getByText("Proposal submitted")).toBeVisible();
    await capture(page, "desktop-paper");
    const switcher = page.getByRole("button", { name: /Switch project/ });
    await switcher.click();
    const choices = page.getByRole("dialog", { name: "Switch project" });
    await expect(choices.getByRole("link", { name: "Relay Release" })).toHaveAttribute(
      "href",
      fixture.projectUrl,
    );
    await page.keyboard.press("Escape");
    await expect(switcher).toBeFocused();

    await page.setViewportSize({ width: 834, height: 1194 });
    await page.getByRole("button", { name: "Switch to dark theme" }).click();
    await page.getByRole("link", { name: "Tasks", exact: true }).click();
    await expect(page.getByRole("table")).toBeVisible();
    await expect(page.locator("html")).toHaveAttribute("data-theme", "graphite");
    await capture(page, "tablet-graphite");
    await page.getByRole("button", { name: "Next", exact: true }).click();
    await expect(page.getByRole("button", { name: "Confirm rollback checklist" })).toBeVisible();
    await expect(page.getByRole("status")).toHaveText("Page 2");
    await page.getByRole("button", { name: "Previous" }).click();
    await expect(page.getByRole("button", { name: "Rotate signing fixture" })).toBeVisible();

    await page.setViewportSize({ width: 390, height: 844 });
    await page.getByRole("button", { name: "Switch to light theme" }).click();
    await page.getByRole("link", { name: "Overview", exact: true }).click();
    await expect(page.getByText("Gateway validation update")).toBeVisible();
    await capture(page, "mobile-paper");
    await page.emulateMedia({ reducedMotion: "reduce" });
    await expect(
      page.getByRole("link", { name: "Inspect impact of Rotate signing fixture" }),
    ).toHaveAttribute("href", /dependencies\?task=/);
    await page.getByRole("link", { name: "Rotate signing fixture", exact: true }).click();
    const drawer = page.getByRole("dialog", { name: "Task details" });
    await expect(drawer.getByRole("heading", { name: "Rotate signing fixture" })).toBeVisible();
    await expect(drawer).toHaveCSS("animation-duration", "0s");
    await capture(page, "mobile-task-inspection", false);
    await page.keyboard.press("Escape");
    await expect(page.getByRole("heading", { name: "Work list" })).toBeFocused();
    await page.setViewportSize({ width: 320, height: 800 });
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(
      320,
    );

    await contributorPage.goto(fixture.projectUrl);
    await expect(contributorPage.getByText("Gateway validation update")).toBeVisible();
    await expect(contributorPage.getByRole("heading", { name: "Recent activity" })).toHaveCount(0);
    expect(
      (
        await contributorPage.request.get(`/api/v1/workspaces/${fixture.workspace}/members`)
      ).status(),
    ).toBe(403);
    await contributorPage.getByRole("link", { name: "Blocked 1 task" }).click();
    await expect(
      contributorPage.getByRole("combobox", { name: "Status", exact: true }),
    ).toHaveValue("blocked");
    const assignee = contributorPage.getByRole("combobox", { name: "Assignee" });
    await assignee.selectOption({ label: "My tasks" });
    await expect(contributorPage).toHaveURL(new RegExp("assigned_to=" + contributorId));
    const blocked = contributorPage.getByRole("button", { name: "Rotate signing fixture" });
    await blocked.focus();
    await contributorPage.keyboard.press("Enter");
    const editor = contributorPage.getByRole("dialog", { name: "Task details" });
    await editor.getByRole("button", { name: "Edit task" }).click();
    await editor.getByLabel("Description").fill("Keep this description through the conflict.");
    await editor.getByRole("combobox", { name: "Status", exact: true }).selectOption("completed");
    const concurrent = await apiWrite(
      page.request,
      fixture.projectApi + "/tasks/" + fixture.blockedId,
      "PATCH",
      {
        title: "Rotate approved signing fixture",
        description: "Manager saved a concurrent description.",
        priority: "critical",
      },
      { "X-Expected-Project-Version": String(fixture.version) },
    );
    expect(concurrent.status()).toBe(200);
    await editor.getByRole("button", { name: "Save changes" }).click();
    await expect(editor.getByRole("alert")).toContainText("The project changed");
    await expect(editor.getByLabel("Description")).toHaveValue(
      "Keep this description through the conflict.",
    );
    await expect(editor.getByRole("button", { name: "Save changes" })).toBeDisabled();
    await editor.getByRole("button", { name: "Refresh latest version" }).click();
    await expect(editor.getByText("Manager saved a concurrent description.")).toBeVisible();
    await expect(editor.getByLabel("Title")).toHaveValue("Rotate approved signing fixture");
    await expect(editor.getByRole("combobox", { name: "Priority", exact: true })).toHaveValue(
      "critical",
    );
    await expect(editor.getByLabel("Description")).toHaveValue(
      "Keep this description through the conflict.",
    );
    await editor.getByRole("button", { name: "Save changes" }).click();
    await expect(contributorPage.getByText("Task updated.")).toBeVisible();
    const saved = await contributorPage.request.get(
      "/api/v1" + fixture.projectApi + "/tasks/" + fixture.blockedId,
    );
    expect((await saved.json()).data).toMatchObject({
      description: "Keep this description through the conflict.",
      title: "Rotate approved signing fixture",
      status: "completed",
      priority: "critical",
      completed_at: expect.any(String),
    });

    await contributorPage.getByRole("button", { name: "New task" }).click();
    const create = contributorPage.getByRole("dialog", { name: "New task" });
    await create.getByLabel("Title").fill("Confirm test environment");
    await expect(create.getByRole("option", { name: "Jamie Patel" })).toHaveCount(0);
    await create.getByLabel("Assignee").selectOption({ label: "Riley Chen" });
    await create.getByRole("button", { name: "Create task" }).click();
    await expect(contributorPage.getByText("Task created.")).toBeVisible();
    await contributorPage.getByRole("combobox", { name: "Status", exact: true }).selectOption("");
    await contributorPage.getByRole("searchbox", { name: "Search tasks" }).fill("test environment");
    await contributorPage.getByRole("button", { name: "Apply task search" }).click();
    const newTask = contributorPage.getByRole("button", { name: "Confirm test environment" });
    await expect(newTask).toBeVisible();
    await newTask.click();
    await expect(editor.getByRole("button", { name: "Close dialog" })).toBeFocused();
    await contributorPage.keyboard.press("Escape");
    await expect(newTask).toBeFocused();
    await newTask.click();
    await editor.getByRole("button", { name: "Edit task" }).click();
    await editor.getByRole("button", { name: "Archive task", exact: true }).click();
    await editor.getByRole("button", { name: "Confirm archive" }).click();
    await expect(contributorPage.getByText("Task archived.")).toBeVisible();
    await expect(contributorPage.getByRole("heading", { name: "No matching tasks" })).toBeVisible();

    await viewerPage.goto(fixture.projectUrl);
    await expect(viewerPage.getByRole("link", { name: "Completed 8 tasks" })).toBeVisible();
    await expect(viewerPage.getByRole("heading", { name: "Awaiting review" })).toHaveCount(0);
    await expect(viewerPage.getByRole("heading", { name: "Recent activity" })).toHaveCount(0);
    await viewerPage.goto(tasksUrl);
    await expect(viewerPage.getByRole("combobox", { name: "Assignee" })).toHaveCount(0);
    await expect(viewerPage.getByRole("table")).toBeVisible();
    expect(
      (
        await viewerPage.request.get("/api/v1" + fixture.projectApi + "/eligible-assignees")
      ).status(),
    ).toBe(403);
    await expect(viewerPage.getByRole("button", { name: "New task" })).toHaveCount(0);
    await viewerPage.getByRole("button", { name: "Rotate approved signing fixture" }).click();
    await expect(viewerPage.getByRole("dialog")).toContainText("Completed");
    await expect(viewerPage.getByRole("button", { name: "Edit task" })).toHaveCount(0);
  } finally {
    await contributorContext.close();
    await viewerContext.close();
  }
});
