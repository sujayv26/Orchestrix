import { expect, test, type Page } from "@playwright/test";

const actor = { id: "76b43066-0cd4-46a1-ad61-5a73120b8744", full_name: "Avery Wilson" };
const first = {
  id: "c12bb8ca-e936-4ca6-b450-690811d89667",
  name: "Platform",
  description: null,
  role: "manager",
  is_workspace_admin: true,
};
const second = {
  id: "2abca6bf-c910-4be6-a706-4cb9ae544ee9",
  name: "Operations",
  description: null,
  role: "contributor",
  is_workspace_admin: false,
};
const newId = "1df2dddb-a84f-41bd-83f5-a8fbb2bd4243";
const newUser = "a47ae48d-4128-4275-a4d2-4d956681cce0";

async function fixture(page: Page, signedIn = false) {
  let authenticated = signedIn;
  let csrfReads = 0;
  let memberReads = 0;
  const workspaces = [{ ...first }, { ...second }];
  const members = [
    {
      user_id: actor.id,
      full_name: actor.full_name,
      role: "manager",
      is_workspace_admin: true,
      is_active: true,
    },
  ];
  await page.route("**/api/v1/**", async (route) => {
    const request = route.request();
    const path = new URL(request.url()).pathname.slice("/api/v1".length);
    const method = request.method();
    if (path === "/auth/csrf")
      return route.fulfill({ json: { csrf_token: `token-${++csrfReads}` } });
    if (method !== "GET") expect(request.headers()["x-csrf-token"]).toBe(`token-${csrfReads}`);
    if (path === "/auth/login") {
      if (request.postDataJSON().password !== "fixture-password")
        return route.fulfill({ status: 401, json: { error: { code: "INVALID_CREDENTIALS" } } });
      authenticated = true;
      return route.fulfill({ json: actor });
    }
    if (path === "/auth/logout") {
      authenticated = false;
      return route.fulfill({ status: 204 });
    }
    if (!authenticated) return route.fulfill({ status: 401 });
    if (path === "/auth/me") return route.fulfill({ json: actor });
    if (path === "/workspaces") {
      if (method === "GET") return route.fulfill({ json: workspaces });
      const workspace = { ...first, ...request.postDataJSON(), id: newId };
      workspaces.push(workspace);
      return route.fulfill({ status: 201, json: workspace });
    }
    const [, , id, child, userId, grant] = path.split("/");
    const workspace = workspaces.find((item) => item.id === id);
    if (!workspace) return route.fulfill({ status: 404 });
    if (child === "projects") {
      return route.fulfill({
        json: {
          data: [
            {
              id: newId,
              workspace_id: id,
              name: `${workspace.name} project`,
              description: null,
              version: 1,
              status: "active",
              updated_at: "2026-12-25T12:00:00Z",
            },
          ],
          meta: { next_cursor: null },
        },
      });
    }
    if (child === "members") {
      memberReads += Number(method === "GET");
      if (!workspace.is_workspace_admin) return route.fulfill({ status: 403 });
      if (method === "GET") return route.fulfill({ json: members });
      if (method === "POST") {
        const member = {
          ...request.postDataJSON(),
          full_name: "Elliot Morgan",
          is_workspace_admin: false,
          is_active: true,
        };
        members.push(member);
        return route.fulfill({ status: 201, json: member });
      }
      const index = members.findIndex((member) => member.user_id === userId);
      const member = members[index];
      if (!member) return route.fulfill({ status: 404 });
      if (grant && userId === actor.id)
        return route.fulfill({ status: 409, json: { error: { code: "LAST_WORKSPACE_ADMIN" } } });
      if (grant) {
        member.is_workspace_admin = method === "PUT";
        return route.fulfill({ status: 204 });
      }
      if (method === "DELETE") {
        members.splice(index, 1);
        return route.fulfill({ status: 204 });
      }
      member.role = request.postDataJSON().role;
      return route.fulfill({ json: member });
    }
    if (method === "PATCH") Object.assign(workspace, request.postDataJSON());
    return route.fulfill({ json: workspace });
  });
  return {
    expire: () => {
      authenticated = false;
    },
    memberReads: () => memberReads,
  };
}

async function logIn(page: Page, password = "fixture-password") {
  await page.getByLabel("Email").fill("avery@example.test");
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
}

test("native sign-in, restoration, expired deep-link recovery and logout", async ({ page }) => {
  const api = await fixture(page);
  await page.goto(`/workspaces/${first.id}`);
  await logIn(page, "incorrect-password");
  await expect(page.getByRole("alert")).toHaveText("The email or password is incorrect.");
  await logIn(page);
  await expect(page.getByRole("link", { name: "Platform project" })).toBeVisible();
  await page.reload();
  await expect(page.getByRole("link", { name: "Platform project" })).toBeVisible();
  api.expire();
  await page.getByRole("link", { name: "All workspaces" }).click();
  await expect(page.getByRole("heading", { name: "Your session expired" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Platform project" })).toHaveCount(0);
  await logIn(page);
  await expect(page.getByRole("link", { name: "Operations" })).toBeVisible();
  await page.getByRole("button", { name: "Account menu" }).click();
  await page.getByRole("button", { name: "Sign out", exact: true }).click();
  await page.getByRole("button", { name: "Confirm sign out" }).click();
  await expect(page.getByRole("button", { name: "Sign in", exact: true })).toBeVisible();
  expect(await page.evaluate(() => Object.keys(localStorage))).toEqual([]);
});

test("switches scopes and never requests administrative membership as a contributor", async ({
  page,
}) => {
  const api = await fixture(page, true);
  await page.goto("/");
  await page
    .getByRole("region", { name: "Workspaces" })
    .getByRole("link", { name: /^Platform/ })
    .click();
  await expect(page.getByRole("link", { name: "Platform project" })).toBeVisible();
  await page.getByRole("link", { name: "All workspaces" }).click();
  await page
    .getByRole("region", { name: "Workspaces" })
    .getByRole("link", { name: /^Operations/ })
    .click();
  await expect(page.getByRole("link", { name: "Operations project" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Platform project" })).toHaveCount(0);
  await expect(page.getByRole("link", { name: "Workspace settings" })).toHaveCount(0);
  await page.goto(`/workspaces/${second.id}/settings`);
  await expect(page.getByRole("heading", { name: "This location is unavailable" })).toBeVisible();
  expect(api.memberReads()).toBe(0);
});

test("creates, edits and administers a workspace with server confirmation", async ({ page }) => {
  await fixture(page, true);
  await page.goto("/");
  const create = page.getByRole("button", { name: "New workspace" });
  await create.focus();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("dialog", { name: "New workspace" })).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(create).toBeFocused();
  await create.click();
  await page.getByLabel("Workspace name").fill("Release engineering");
  await page.getByRole("button", { name: "Create workspace" }).click();
  await expect(page.getByRole("heading", { name: "Release engineering" })).toBeVisible();
  await page.getByRole("link", { name: "Workspace settings" }).click();
  await page.getByLabel("Description").fill("Coordinates internal releases.");
  await page.getByRole("button", { name: "Save settings" }).click();
  await expect(page.getByText("Workspace settings saved.")).toBeVisible();
  await page.getByRole("button", { name: "Manage Avery Wilson" }).click();
  await page.getByRole("button", { name: "Revoke administrator access" }).click();
  await expect(
    page.getByText("The workspace needs at least one active administrator."),
  ).toBeVisible();
  await page.keyboard.press("Escape");
  await page.getByRole("button", { name: "Add member" }).click();
  const drawer = page.getByRole("dialog", { name: "Add member" });
  await drawer.getByLabel("Account ID").fill(newUser);
  await drawer.getByLabel("Workspace role").selectOption("manager");
  await drawer.getByRole("button", { name: "Add member" }).click();
  await expect(drawer.getByRole("status")).toHaveText("Member added.");
  await page.keyboard.press("Escape");
  await page.getByRole("button", { name: "Manage Elliot Morgan" }).click();
  await page.getByRole("button", { name: "Grant administrator access" }).click();
  await expect(page.getByRole("button", { name: "Revoke administrator access" })).toBeVisible();
  await page.getByRole("button", { name: "Revoke administrator access" }).click();
  await expect(page.getByRole("button", { name: "Grant administrator access" })).toBeVisible();
  await page.getByRole("button", { name: "Remove member" }).click();
  await page.getByRole("button", { name: "Confirm removal" }).click();
  await expect(page.getByRole("button", { name: "Manage Elliot Morgan" })).toHaveCount(0);
});
