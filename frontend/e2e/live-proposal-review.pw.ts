import { expect, test } from "@playwright/test";
import { apiWrite, live, signInViaForm } from "./live-support";
import { seedReview, signOutReview, snapshotReview } from "./review-support";

test.skip(!live, "Requires a disposable FastAPI and PostgreSQL stack.");

test("contributor submits a grounded proposal and a manager applies it exactly once", async ({
  page,
}) => {
  test.setTimeout(120_000);
  await page.setViewportSize({ width: 1440, height: 900 });
  const demo = await seedReview(page);
  await page.goto(demo.url + "/evidence");
  await page.getByRole("button", { name: "Add evidence" }).click();
  const note = page.getByRole("dialog", { name: "Add evidence" });
  await note.getByLabel("Note title").fill("Gateway certificate checklist");
  await note.getByLabel("Note text").fill("Verify the certificate serial against the handoff.");
  await note.getByRole("button", { name: "Save evidence" }).click();
  await page
    .getByRole("dialog", { name: "Evidence inspection" })
    .getByRole("button", { name: "Close dialog" })
    .click();
  await page.getByRole("searchbox", { name: "Search terms" }).fill("certificate");
  await page.getByRole("button", { name: "Search", exact: true }).click();
  await expect(page.getByText("1 result · keyword retrieval")).toBeVisible();
  await expect(
    page
      .locator(".evidence-results")
      .getByRole("button", { name: "Gateway certificate checklist" }),
  ).toBeVisible();

  await signOutReview(page);
  await signInViaForm(page, demo.contributor);
  await page.getByRole("link", { name: /^Release Engineering/ }).click();
  await page.getByRole("link", { name: /^Relay Release/ }).click();
  const navigation = page.getByRole("navigation", { name: "Project navigation" });
  await navigation.getByRole("link", { name: "Tasks", exact: true }).click();
  await expect(page.getByRole("button", { name: "Authentication", exact: true })).toBeVisible();
  await navigation.getByRole("link", { name: "Dependencies", exact: true }).click();
  await page.getByRole("combobox", { name: "Inspect task" }).selectOption(demo.tasks[0]!);
  await expect(page.getByRole("region", { name: "Task impact" })).toContainText(
    "2 potentially affected",
  );
  await expect(navigation.getByRole("link", { name: "Planning", exact: true })).toBeVisible();
  await page.getByRole("link", { name: "Report blocker" }).click();
  await expect(page.getByRole("combobox", { name: "Affected task" })).toHaveValue(demo.tasks[0]!);
  await page.getByRole("button", { name: "Blocker report" }).click();
  const brief = "Authentication is blocked because the signing fixture expired.";
  await page.getByLabel("Blocker report", { exact: true }).fill(brief);
  await page.getByText("Evidence selection", { exact: true }).click();
  await page.getByRole("checkbox", { name: /Release validation checklist/ }).check();
  await page.getByRole("button", { name: "Analyze blocker" }).click();
  await page.getByRole("button", { name: "Edit draft", exact: true }).click();
  const preview = page.getByRole("dialog", { name: "Edit draft" });
  await expect(preview.getByLabel("Proposal title")).not.toHaveValue("");
  await page.keyboard.press("Escape");
  await expect(page.getByRole("button", { name: "Edit draft", exact: true })).toBeFocused();
  await page.getByRole("link", { name: "Open in proposal review" }).click();
  await expect(
    page.getByRole("heading", { name: "Original blocker report", level: 3 }),
  ).toBeVisible();
  await expect(page.getByText(brief, { exact: true }).first()).toBeVisible();
  await expect(
    page.getByText("Authentication → Checkout → Quality Assurance", { exact: true }),
  ).toBeVisible();
  await expect(page.getByText("Avery Chen", { exact: true }).first()).toBeVisible();
  await page.getByRole("button", { name: "Edit proposal" }).click();
  const editor = page.getByRole("dialog", { name: "Edit proposal" });
  await editor.getByLabel("Proposal title").fill("Signing fixture blocks Authentication");
  await editor.getByLabel("Change task description").check();
  await editor
    .getByLabel("Task description", { exact: true })
    .fill("Attach signed integration results.");
  await editor.getByRole("button", { name: "Save changes" }).click();
  await expect(page.locator(".review-drawer")).toHaveCount(0);
  await expect(
    page.getByRole("heading", { name: "Signing fixture blocks Authentication" }),
  ).toBeVisible();
  await expect(page.getByText("Invalid blocker operation · Operation 1")).toBeVisible();
  await page.getByRole("button", { name: "Edit proposal" }).click();
  await editor.getByLabel("Change task description").uncheck();
  await editor
    .getByLabel("Proposal rationale")
    .fill("Review the signing fixture and collect signed integration results.");
  await editor.getByRole("button", { name: "Save changes" }).click();
  await expect(page.locator(".review-drawer")).toHaveCount(0);
  await expect(
    page.getByText("Review the signing fixture and collect signed integration results.", {
      exact: true,
    }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Validate proposal" }).click();
  await expect(page.getByText("Draft passed deterministic validation.")).toBeVisible();
  await page.getByRole("button", { name: "Submit for review" }).click();
  await expect(page.getByText("Submitted for human review.")).toBeVisible();
  const selectedUrl = page.url();
  const proposalId = new URL(selectedUrl).searchParams.get("proposal")!;
  const official = (
    await (await page.request.get("/api/v1" + demo.api + "/tasks/" + demo.tasks[0])).json()
  ).data;
  expect(official.status).toBe("todo");
  expect(official.description).toBe("Run the integration smoke test.");
  expect((await (await page.request.get("/api/v1" + demo.api)).json()).data.version).toBe(
    demo.version,
  );
  await expect(page.getByRole("button", { name: "Approve and apply" })).toHaveCount(0);
  expect(
    (
      await apiWrite(
        page.request,
        "/plans/" + proposalId + "/approve",
        "POST",
        {},
        {
          "X-Expected-Project-Version": String(demo.version),
        },
      )
    ).status(),
  ).toBe(403);

  const evidence = page
    .getByRole("article")
    .filter({ has: page.getByRole("heading", { name: "Release validation checklist" }) });
  await evidence.getByRole("button", { name: "Inspect source" }).focus();
  await page.keyboard.press("Enter");
  const drawer = page.getByRole("dialog", { name: "Pinned evidence inspection" });
  await expect(drawer.getByLabel("Original evidence text")).toContainText("signing fixture");
  await snapshotReview(page, "evidence-desktop-paper", false);
  await page.keyboard.press("Escape");
  await expect(evidence.getByRole("button", { name: "Inspect source" })).toBeFocused();

  await signOutReview(page);
  await signInViaForm(page, demo.manager);
  await expect(page.getByRole("button", { name: "New workspace" })).toBeVisible();
  await page.goto(selectedUrl);
  await expect(
    page.getByRole("heading", { name: "Signing fixture blocks Authentication" }),
  ).toBeVisible();
  await expect(page.getByText("Saved comparison")).toBeVisible();
  await snapshotReview(page, "comparison-desktop-paper");
  await page.setViewportSize({ width: 834, height: 1194 });
  await page.getByRole("button", { name: "Switch to dark theme" }).click();
  await snapshotReview(page, "comparison-tablet-graphite");
  await page.setViewportSize({ width: 390, height: 844 });
  await page.getByRole("button", { name: "Switch to light theme" }).click();
  await page.emulateMedia({ reducedMotion: "reduce" });
  await snapshotReview(page, "comparison-mobile-paper");
  await page.getByRole("button", { name: "Review queue" }).click();
  await page.getByLabel("Lifecycle state").selectOption("in_review");
  await page.getByRole("searchbox", { name: "Search loaded proposals" }).fill("unmatched");
  await expect(page.getByText("No loaded proposals match this search.")).toBeVisible();
  await expect(
    page.getByRole("status").filter({ hasText: "0 of 1 loaded proposals match." }),
  ).toBeVisible();
  await page.getByRole("searchbox", { name: "Search loaded proposals" }).fill("Signing fixture");
  await page.getByRole("link", { name: /Signing fixture blocks Authentication/ }).click();
  await expect(
    page.getByRole("heading", { name: "Signing fixture blocks Authentication" }),
  ).toBeFocused();

  const selection = new URL(page.url()).searchParams;
  expect(selection.get("state")).toBe("in_review");
  expect(selection.get("proposal")).toBe(proposalId);

  await page.setViewportSize({ width: 1440, height: 900 });
  await page.getByRole("button", { name: "Approve and apply" }).focus();
  await page.keyboard.press("Enter");
  const confirm = page.getByRole("dialog", { name: "Approve and apply" });
  await expect(confirm.getByText("Reviewed project version v" + demo.version)).toBeVisible();
  await expect(confirm.getByRole("button", { name: "Confirm approval" })).toBeDisabled();
  await confirm.getByRole("checkbox").check();
  await snapshotReview(page, "approval-confirmation-desktop", false);
  let attempts = 0;
  await page.route("**/api/v1/plans/" + proposalId + "/approve", async (route) => {
    expect(route.request().headers()["x-expected-project-version"]).toBe(String(demo.version));
    attempts++;
    if (attempts === 1) {
      expect((await route.fetch()).status()).toBe(200);
      await route.abort("failed");
    } else await route.continue();
  });
  await confirm.getByRole("button", { name: "Confirm approval" }).click();
  await expect(confirm.getByText(/connection was interrupted/)).toBeVisible();
  await expect(page.getByText(/Proposal applied. Official plan/)).toHaveCount(0);
  await confirm.getByRole("button", { name: "Retry decision confirmation" }).click();
  await expect(
    page.getByRole("status").filter({ hasText: "Proposal applied. Official plan v7 → v8." }),
  ).toBeVisible();
  expect(attempts).toBe(2);
  await snapshotReview(page, "approval-receipt-desktop");
  const applied = (
    await (await page.request.get("/api/v1" + demo.api + "/tasks/" + demo.tasks[0])).json()
  ).data;
  expect(applied.status).toBe("blocked");
  expect((await (await page.request.get("/api/v1" + demo.api)).json()).data.version).toBe(
    demo.version + 1,
  );
  const auditPath =
    "/api/v1" + demo.api + "/audit?action=proposal.applied&proposal_id=" + proposalId;
  const audit = (await (await page.request.get(auditPath)).json()).data;
  expect(audit).toHaveLength(1);
  expect(audit[0].project_version_before).toBe(demo.version);
  expect(audit[0].project_version_after).toBe(demo.version + 1);
  await expect(page.getByRole("link", { name: "View updated task" })).toHaveAttribute(
    "href",
    demo.url + "/tasks?task=" + demo.tasks[0],
  );
  const activity = await page
    .getByRole("link", { name: "View recorded activity" })
    .getAttribute("href");
  expect(activity).toContain("event=" + audit[0].id);
  await page.getByRole("link", { name: "View updated graph" }).click();
  await expect(page.locator(".dependency-node[aria-pressed=true]")).toHaveAttribute(
    "data-status",
    "blocked",
  );
  await expect(page.getByRole("region", { name: "Task impact" })).toContainText(
    "2 potentially affected",
  );
  await page.goto(activity!);
  await expect(page.getByRole("heading", { name: "Project activity" })).toBeVisible();
  await expect(
    page.locator("details[open] > summary").filter({ hasText: "Proposal applied" }),
  ).toBeVisible();
  await expect(page.getByText("Operation 1 · Update task")).toBeVisible();
  await expect(page.getByText("Blocked", { exact: true })).toBeVisible();
  await snapshotReview(page, "audit-desktop-paper");
  await page.setViewportSize({ width: 834, height: 1194 });
  await page.getByRole("button", { name: "Switch to dark theme" }).click();
  await snapshotReview(page, "audit-tablet-graphite");
  await page.setViewportSize({ width: 390, height: 844 });
  await page.getByRole("button", { name: "Switch to light theme" }).click();
  await snapshotReview(page, "audit-mobile-paper");
  await page.getByRole("button", { name: "Filter by actor" }).click();
  const actor = page.getByRole("combobox", { name: "Actor", exact: true });
  await expect(actor).toHaveValue(demo.managerId);
  await expect(actor.locator("option:checked")).toHaveText("Morgan Reyes");
  await expect(page.getByRole("heading", { name: "Project activity" })).toBeFocused();
  await page.getByLabel("From date (UTC)").fill("2020-01-01");
  await page.getByLabel("To date (UTC)").fill("2020-12-31");
  await page.getByRole("button", { name: "Apply filters" }).click();
  await expect(page.getByText("No audit events match these filters.")).toBeVisible();

  await signOutReview(page);
  await signInViaForm(page, demo.viewer);
  await expect(
    page.getByRole("heading", { level: 1, name: "Workspaces", exact: true }),
  ).toBeVisible();
  await expect(page.getByRole("link", { name: /Release Engineering/ })).toBeVisible();
  await page.goto(selectedUrl);
  await expect(page.getByRole("heading", { name: "Proposal access is restricted" })).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Signing fixture blocks Authentication" }),
  ).toHaveCount(0);
  await page.goto(demo.url + "/audit");
  await expect(page.getByRole("heading", { name: "Audit history is restricted" })).toBeVisible();
  expect((await page.request.get(auditPath)).status()).toBe(403);
  const forbidden = await apiWrite(
    page.request,
    "/plans/" + proposalId + "/approve",
    "POST",
    {},
    {
      "X-Expected-Project-Version": String(demo.version),
    },
  );
  expect(forbidden.status()).toBe(403);
});
