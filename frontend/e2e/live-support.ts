import { expect, type APIRequestContext, type Page } from "@playwright/test";

export const live = process.env.ORCHESTRIX_E2E_LIVE === "1";
export const liveOrigin = "http://127.0.0.1:5178";

export async function apiWrite(
  request: APIRequestContext,
  path: string,
  method: string,
  data?: object,
  headers?: Record<string, string>,
) {
  const csrf = await request.get("/api/v1/auth/csrf");
  expect(csrf.ok()).toBeTruthy();
  const { csrf_token: token } = await csrf.json();
  return request.fetch("/api/v1" + path, {
    method,
    data,
    headers: { Origin: liveOrigin, "X-CSRF-Token": token, ...headers },
  });
}

export async function testCode(email: string, purpose: "register" | "reset") {
  const { readFile, unlink } = await import("node:fs/promises");
  const { join } = await import("node:path");
  const path = process.env.ORCHESTRIX_E2E_INBOX;
  if (!path || !/^[a-f0-9-]{36}@example[.]test$/.test(email))
    throw new Error("Use the isolated Playwright inbox");
  const file = join(path, email.split("@")[0] + "." + purpose);
  let code = "";
  await expect
    .poll(async () => {
      code = await readFile(file, "ascii").catch(() => "");
      return code.length;
    })
    .toBe(43);
  await unlink(file);
  return code;
}

export async function register(page: Page, fullName: string) {
  const { randomUUID } = await import("node:crypto");
  const email = `${randomUUID()}@example.test`;
  const password = randomUUID();
  const issue = await apiWrite(page.request, "/auth/email-code", "POST", {
    email,
    purpose: "register",
  });
  expect(issue.status()).toBe(204);
  const response = await apiWrite(page.request, "/auth/register", "POST", {
    code: await testCode(email, "register"),
    full_name: fullName,
    email,
    password,
  });
  expect(response.status()).toBe(204);
  return { email, password };
}

export async function signInViaForm(page: Page, account: { email: string; password: string }) {
  const enter = page.getByRole("link", { name: "Sign in", exact: true });
  await expect(enter.or(page.getByLabel("Email"))).toBeVisible();
  if (await enter.isVisible()) await enter.click();
  await page.getByLabel("Email").fill(account.email);
  await page.getByLabel("Password").fill(account.password);
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
}
