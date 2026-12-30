import { expect, test, type Page } from "@playwright/test";
import { apiWrite, live, liveOrigin, register, signInViaForm } from "./live-support";
import { seedReview, seedSubmittedReview, signOutReview } from "./review-support";

test.skip(!live, "Requires a disposable FastAPI and PostgreSQL stack.");

async function beginDecision(page: Page, name: string) {
  await page.getByRole("button", { name, exact: true }).click();
  return page.getByRole("dialog", { name, exact: true });
}

async function confirmApproval(page: Page) {
  const dialog = await beginDecision(page, "Approve and apply");
  await dialog.getByRole("checkbox").check();
  await dialog.getByRole("button", { name: "Confirm approval" }).click();
}

test("records required review reasons and keeps rejected and revised decisions traceable", async ({
  page,
}) => {
  test.setTimeout(90_000);
  const seed = await seedReview(page);
  const review = await seedSubmittedReview(page, seed);
  await page.goto("/app/proposals/" + review.proposalId);
  await expect(page).toHaveURL(review.url);
  const changes = await beginDecision(page, "Request changes");
  await expect(changes.getByRole("button", { name: "Confirm request" })).toBeDisabled();
  await changes.getByLabel("Reason").fill("Include a signed record from the release engineer.");
  await changes.getByRole("button", { name: "Confirm request" }).click();
  await expect(
    page.getByText("Changes requested. The author can create a linked revision."),
  ).toBeVisible();
  await expect(page.getByText("Include a signed record from the release engineer.")).toBeVisible();
  await page.getByRole("button", { name: "Create linked revision" }).click();
  const revision = page.getByRole("dialog", { name: "Create linked revision" });
  await revision.getByLabel("Proposal title").fill("Revised signed validation");
  await revision
    .getByRole("textbox", { name: "Task description", exact: true })
    .fill("Publish the signed smoke-test record.");
  await revision.getByRole("button", { name: "Create draft" }).click();
  await expect(page.getByRole("heading", { name: "Revised signed validation" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Open predecessor" })).toHaveAttribute(
    "href",
    review.url,
  );
  await expect(
    page.getByText("Publish the signed smoke-test record.", { exact: true }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Validate proposal" }).click();
  await page.getByRole("button", { name: "Submit for review" }).click();
  const reject = await beginDecision(page, "Reject proposal");
  await reject.getByLabel("Reason").fill("   ");
  await expect(reject.getByRole("button", { name: "Confirm rejection" })).toBeDisabled();
  await reject.getByLabel("Reason").fill("The release owner closed this workstream.");
  await reject.getByRole("button", { name: "Confirm rejection" }).click();
  await expect(page.getByRole("status").filter({ hasText: "Proposal rejected." })).toBeVisible();
  await expect(page.getByText("The release owner closed this workstream.")).toBeVisible();
  expect((await (await page.request.get("/api/v1" + seed.api)).json()).data.version).toBe(
    seed.version,
  );

  await page.goto(seed.url + "/audit?action=proposal.rejected");
  await expect(page.getByRole("heading", { name: "Project activity" })).toBeVisible();
  await expect(page.locator("summary").filter({ hasText: "Proposal rejected" })).toHaveCount(1);
  await page.route("**/api/v1/projects/" + seed.projectId + "/audit?*", (route) => route.abort());
  await page.getByRole("button", { name: "Clear filters" }).click();
  await expect(page.getByText("Project audit history could not be loaded.")).toBeVisible();
  await page.unroute("**/api/v1/projects/" + seed.projectId + "/audit?*");
  await page.getByRole("button", { name: "Retry activity" }).click();
  await expect(page.locator("summary").filter({ hasText: "Proposal rejected" })).toHaveCount(1);
});

test("recovers from concurrent changes and protects frozen evidence across source and workspace changes", async ({
  page,
}) => {
  test.setTimeout(120_000);
  const seed = await seedReview(page);
  const concurrent = await seedSubmittedReview(page, seed);
  await page.goto(concurrent.url);
  const decision = await beginDecision(page, "Approve and apply");
  expect(
    (
      await apiWrite(
        page.request,
        seed.api + "/tasks/" + seed.tasks[3],
        "PATCH",
        { description: "New marketing brief." },
        {
          "X-Expected-Project-Version": String(seed.version),
        },
      )
    ).status(),
  ).toBe(200);
  await decision.getByRole("checkbox").check();
  await decision.getByRole("button", { name: "Confirm approval" }).click();
  await expect(page.getByText(/official plan changed during this review/i)).toBeVisible();
  await page.getByRole("button", { name: "Refresh into a new draft" }).click();
  await expect(page.getByRole("link", { name: "Open predecessor" })).toHaveAttribute(
    "href",
    concurrent.url,
  );

  const changed = await seedSubmittedReview(page, seed);
  await page.goto(changed.url);
  await expect(page.getByText("Release context.", { exact: true })).toBeVisible();
  const documentPath = seed.api + "/documents/" + seed.document.id;
  const updated = await apiWrite(page.request, documentPath + "/versions", "POST", {
    content: "New evidence after review.",
    expected_version: 1,
  });
  expect(updated.status()).toBe(201);
  await page.getByRole("button", { name: "Inspect source" }).click();
  const drawer = page.getByRole("dialog", { name: "Pinned evidence inspection" });
  await expect(drawer.locator("mark")).toHaveText("Release context.");
  await expect(drawer.getByLabel("Original evidence text")).not.toContainText(
    "New evidence after review.",
  );
  await page.keyboard.press("Escape");
  await confirmApproval(page);
  await expect(page.getByText(/Required evidence changed after submission/)).toBeVisible();
  await page.getByRole("button", { name: "Refresh into a new draft" }).click();
  await expect(page.getByRole("link", { name: "Open predecessor" })).toHaveAttribute(
    "href",
    changed.url,
  );
  await expect(page.getByText("Pinned v2 · Required")).toBeVisible();

  const fresh = await apiWrite(page.request, seed.api + "/documents", "POST", {
    title: "Archive source",
    content: "🧪 Release context. Archived evidence fixture.",
  });
  expect(fresh.status()).toBe(201);
  const note = (await fresh.json()).data;
  const archiveReview = await seedSubmittedReview(page, { ...seed, document: note });
  await page.goto(archiveReview.url);
  await expect(page.getByRole("heading", { name: "Archive source" })).toBeVisible();
  expect(
    (await apiWrite(page.request, seed.api + "/documents/" + note.id, "DELETE")).status(),
  ).toBe(204);
  await page.getByRole("button", { name: "Inspect source" }).click();
  await expect(drawer.getByText("This pinned source version is unavailable.")).toBeVisible();
  await expect(drawer.getByLabel("Original evidence text")).toHaveCount(0);
  await page.keyboard.press("Escape");
  await confirmApproval(page);
  await expect(page.getByText(/A required pinned source is unavailable/)).toBeVisible();
  await expect(page.getByText("1 required source is unavailable.")).toBeVisible();
  expect(
    (await (await page.request.get("/api/v1" + seed.api + "/audit?action=proposal.applied")).json())
      .data,
  ).toHaveLength(0);

  await page.goto(seed.url + "/audit");
  await expect(page.locator(".audit-ledger > li")).toHaveCount(20);
  await page.getByRole("button", { name: "Load more activity" }).click();
  await expect.poll(() => page.locator(".audit-ledger > li").count()).toBeGreaterThan(20);

  const outsider = await register(page, "External reviewer");
  await signOutReview(page);
  await signInViaForm(page, outsider);
  await expect(page.getByRole("button", { name: "New workspace" })).toBeVisible();
  await page.goto(archiveReview.url);
  await expect(page.getByRole("heading", { name: "This location is unavailable" })).toBeVisible();
  expect((await page.request.get("/api/v1" + seed.api + "/audit")).status()).toBe(404);
  expect(
    (
      await page.request.get(
        "/api/v1" + seed.api + "/proposals/" + archiveReview.proposalId + "/review",
      )
    ).status(),
  ).toBe(404);
});

test("revoked manager permissions cannot apply a proposal from an open confirmation", async ({
  page,
  browser,
}) => {
  test.setTimeout(70_000);
  const seed = await seedReview(page);
  const review = await seedSubmittedReview(page, seed);
  const member = "/workspaces/" + seed.workspaceId + "/members/" + seed.contributorId;
  expect((await apiWrite(page.request, member, "PATCH", { role: "manager" })).status()).toBe(200);
  const session = await browser.newContext({ baseURL: liveOrigin });
  try {
    const reviewer = await session.newPage();
    await reviewer.goto(review.url);
    await signInViaForm(reviewer, seed.contributor);
    const pending = await beginDecision(reviewer, "Approve and apply");
    await pending.getByRole("checkbox").check();
    expect((await apiWrite(page.request, member, "PATCH", { role: "contributor" })).status()).toBe(
      200,
    );
    const denial = reviewer.waitForResponse((response) =>
      response.url().endsWith(review.plan + "/approve"),
    );
    await pending.getByRole("button", { name: "Confirm approval" }).click();
    expect((await denial).status()).toBe(403);
    await expect(reviewer.getByRole("button", { name: "Approve and apply" })).toHaveCount(0);
    await expect(
      reviewer
        .getByRole("navigation", { name: "Project navigation" })
        .getByRole("link", { name: "Audit" }),
    ).toHaveCount(0);
    expect((await (await page.request.get("/api/v1" + seed.api)).json()).data.version).toBe(
      seed.version,
    );
    expect(
      (
        await (
          await page.request.get("/api/v1" + seed.api + "/audit?action=proposal.applied")
        ).json()
      ).data,
    ).toHaveLength(0);
  } finally {
    await session.close();
  }
});
