import { mkdir } from "node:fs/promises";
import { expect, test } from "@playwright/test";
import { apiWrite, live, liveOrigin, register, signInViaForm } from "./live-support";

test.skip(!live, "Requires an explicitly enabled disposable FastAPI and PostgreSQL stack.");

test("manages immutable evidence, applies exact Unicode offsets and enforces project access", async ({
  page,
  browser,
}) => {
  test.setTimeout(80_000);
  const guestContext = await browser.newContext({ baseURL: liveOrigin });
  try {
    const guest = await guestContext.newPage();
    const ownerAccount = await register(page, "Morgan Reyes");
    const guestAccount = await register(guest, "Riley Chen");
    for (const entry of [
      [page, ownerAccount],
      [guest, guestAccount],
    ] as const) {
      await entry[0].goto("/");
      await signInViaForm(entry[0], entry[1]);
      await expect(entry[0].getByRole("button", { name: "New workspace" })).toBeVisible();
    }
    const workspace = await apiWrite(page.request, "/workspaces", "POST", {
      name: "Release Engineering",
    });
    expect(workspace.status()).toBe(201);
    const workspaceId = (await workspace.json()).id as string;
    const project = await apiWrite(page.request, `/workspaces/${workspaceId}/projects`, "POST", {
      name: "Relay Release",
      status: "active",
    });
    expect(project.status()).toBe(201);
    const projectId = (await project.json()).data.id as string;
    const api = `/projects/${projectId}`;
    const url = `/workspaces/${workspaceId}${api}/evidence`;
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto(url);
    await expect(page.getByText("No project notes yet.")).toBeVisible();
    await expect(page.getByRole("combobox", { name: "Retrieval mode" })).toHaveCount(0);
    await page.getByRole("button", { name: "Add evidence" }).click();
    const compose = page.getByRole("dialog", { name: "Add evidence" });
    const content =
      "🛠️ Release Engineering verified the staging baseline with synthetic accounts. " +
      "The signed fixture is ready. Release verification requires the OAuth gateway smoke test. Retain the <strong>original</strong> logs.  ";
    await compose.getByLabel("Note title").fill("Gateway validation checklist");
    await compose.getByLabel("Note text").fill(content);
    await compose.getByRole("button", { name: "Save evidence" }).click();
    const drawer = page.getByRole("dialog", { name: "Evidence inspection" });
    await expect(drawer.getByRole("region", { name: "Original evidence text" })).toHaveText(
      content,
    );
    await expect(drawer.getByRole("button", { name: "Index current version" })).toHaveCount(0);
    await drawer.getByRole("button", { name: "Close dialog" }).click();
    const doc = (await (await page.request.get(`/api/v1${api}/documents`)).json()).data[0];
    const originalPath = `/api/v1${api}/documents/${doc.id}/versions/${doc.current.id}`;
    expect((await guest.request.get(originalPath)).status()).toBe(404);
    expect((await guest.request.get(`/api/v1${api}/evidence/capabilities`)).status()).toBe(404);

    // Exercise the optional controls without requiring a vector model in browser CI.
    const capabilities = "**/api/v1" + api + "/evidence/capabilities";
    await page.route(capabilities, (route) =>
      route.fulfill({
        json: { data: { modes: ["keyword", "semantic", "hybrid"], indexing: true } },
      }),
    );
    await page.goto(url);
    const mode = page.getByRole("combobox", { name: "Retrieval mode" });
    await mode.selectOption("hybrid");
    await expect(mode).toHaveValue("hybrid");
    await page.getByRole("button", { name: /Gateway validation checklist.*Current v1/ }).click();
    await expect(drawer.getByRole("button", { name: "Index current version" })).toBeVisible();
    await page.unroute(capabilities);
    await page.goto(url);
    await expect(page.getByRole("button", { name: "Add evidence" })).toBeVisible();
    await expect(mode).toHaveCount(0);

    await page.getByRole("searchbox", { name: "Search terms" }).fill("OAuth");
    await page.getByRole("button", { name: "Search", exact: true }).click();
    await expect(page.getByText("1 result · keyword retrieval")).toBeVisible();
    const match = (
      await (await apiWrite(page.request, api + "/evidence/search", "POST", { q: "OAuth" })).json()
    ).data[0];
    expect(match.excerpt_start).toBeGreaterThan(0);
    const output = "test-results/milestone-3.6-d/evidence";
    await mkdir(output, { recursive: true });
    await page.screenshot({
      path: output + "/desktop-paper.png",
      fullPage: true,
      animations: "disabled",
    });
    const result = page
      .locator(".evidence-results")
      .getByRole("button", { name: "Gateway validation checklist" });
    await result.click();
    await expect(drawer.locator("mark")).toHaveText(match.excerpt);
    await expect(drawer.getByLabel("Exact source excerpt")).toHaveText(match.excerpt);
    await expect(drawer.getByRole("region", { name: "Original evidence text" })).toHaveText(
      content,
    );
    await page.setViewportSize({ width: 390, height: 844 });
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(
      390,
    );
    await page.screenshot({ path: output + "/mobile-original.png", animations: "disabled" });
    await drawer.getByRole("button", { name: "Add version" }).click();
    await drawer.getByLabel("Note text").fill("OAuth smoke tests now include the rotated fixture.");
    await drawer.getByRole("button", { name: "Save new version" }).click();
    await expect(drawer.getByRole("region", { name: "Original evidence text" })).toHaveText(
      "OAuth smoke tests now include the rotated fixture.",
    );
    await drawer.getByRole("button", { name: /Historical v1/ }).click();
    await expect(drawer.getByRole("region", { name: "Original evidence text" })).toHaveText(
      content,
    );
    expect((await (await page.request.get(originalPath)).json()).data.content).toBe(content);
    await drawer.getByRole("button", { name: "Close dialog" }).click();
    await page.setViewportSize({ width: 834, height: 1194 });
    await page.getByRole("button", { name: "Switch to dark theme" }).click();
    await page.getByRole("button", { name: /Gateway validation checklist.*Current v2/ }).click();
    await expect(drawer.getByRole("button", { name: /Historical v1/ })).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(
      834,
    );
    await page.screenshot({ path: output + "/tablet-graphite.png", animations: "disabled" });

    const guestId = (await (await guest.request.get("/api/v1/auth/me")).json()).id;
    expect(
      (
        await apiWrite(page.request, `/workspaces/${workspaceId}/members`, "POST", {
          user_id: guestId,
          role: "viewer",
        })
      ).status(),
    ).toBe(201);
    const excerpt = `&start=${match.excerpt_start}&end=${match.excerpt_end}`;
    await guest.goto(`/app${api}/documents/${doc.id}?version=${doc.current.id}${excerpt}`);
    await expect(guest).toHaveURL(
      url + "?document=" + doc.id + "&version=" + doc.current.id + excerpt,
    );
    await expect(guest.getByRole("dialog").locator("mark")).toHaveText(match.excerpt);
    await expect(
      guest.getByRole("region", { name: "Original evidence text" }).locator("strong"),
    ).toHaveCount(0);
    await expect(guest.getByRole("region", { name: "Original evidence text" })).toHaveText(content);
    await expect(guest.getByRole("button", { name: "Add version" })).toHaveCount(0);
    expect((await apiWrite(guest.request, api + "/documents/" + doc.id, "DELETE")).status()).toBe(
      403,
    );
    await drawer.getByRole("button", { name: "Archive note" }).click();
    await drawer.getByRole("button", { name: "Confirm archive" }).click();
    await expect(page.getByText("Evidence archived.")).toBeVisible();
    expect((await guest.request.get(originalPath)).status()).toBe(404);
    expect((await (await page.request.get("/api/v1" + api)).json()).data.version).toBe(1);
  } finally {
    await guestContext.close();
  }
});
