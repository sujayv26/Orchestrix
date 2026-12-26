import { expect, test } from "@playwright/test";
import { live, signInViaForm } from "./live-support";
import { seedReview, signOutReview, snapshotReview } from "./review-support";

test.skip(!live, "Requires a disposable FastAPI and PostgreSQL stack.");

test("contributor generates, edits, validates and submits a pinned proposal in React", async ({
  page,
}) => {
  test.setTimeout(120_000);
  await page.setViewportSize({ width: 1440, height: 900 });
  const demo = await seedReview(page);
  await signOutReview(page);
  await signInViaForm(page, demo.contributor);
  await expect(page.getByRole("button", { name: "New workspace" })).toBeVisible();
  await page.goto(demo.url + "/planning");
  await page.getByRole("button", { name: "Blocker report" }).click();
  const brief = "Authentication is blocked because the signing fixture expired.";
  await page.getByLabel("Blocker report", { exact: true }).fill(brief);
  await page.getByText("Evidence selection", { exact: true }).click();
  await page.getByRole("checkbox", { name: /Release validation checklist/ }).check();
  await page.getByRole("button", { name: "Analyze blocker" }).click();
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
  const official = (
    await (await page.request.get("/api/v1" + demo.api + "/tasks/" + demo.tasks[0])).json()
  ).data;
  expect(official.status).toBe("todo");
  expect(official.description).toBe("Run the integration smoke test.");
  expect((await (await page.request.get("/api/v1" + demo.api)).json()).data.version).toBe(
    demo.version,
  );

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
  await expect(page.getByText("Frozen or historical snapshot")).toBeVisible();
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
  await page.getByRole("searchbox", { name: "Search loaded proposals" }).fill("Signing fixture");
  await page.getByRole("link", { name: /Signing fixture blocks Authentication/ }).click();
  await expect(
    page.getByRole("heading", { name: "Signing fixture blocks Authentication" }),
  ).toBeFocused();

  await signOutReview(page);
  await signInViaForm(page, demo.viewer);
  await expect(page.getByRole("heading", { name: "Workspaces", exact: true })).toBeVisible();
  await expect(page.getByRole("link", { name: /Release Engineering/ })).toBeVisible();
  await page.goto(selectedUrl);
  await expect(page.getByRole("heading", { name: "Proposal access is restricted" })).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Signing fixture blocks Authentication" }),
  ).toHaveCount(0);
});
