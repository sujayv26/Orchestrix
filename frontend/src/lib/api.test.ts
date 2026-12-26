import { describe, expect, it, vi } from "vitest";
import {
  ApiError,
  readProject,
  readProjects,
  readSession,
  readWorkspace,
  signIn,
  signOut,
} from "./api";

const workspaceId = "1eb5bdfb-5864-4d07-8f1d-dd75d9069671";
const otherWorkspaceId = "d34301f8-e99a-49a6-a8a3-cdf11dfbf744";
const projectId = "44ca05e3-286d-4a51-a437-41271e9e90fc";

const project = {
  id: projectId,
  workspace_id: workspaceId,
  name: "Fixture project",
  description: null,
  version: 4,
  status: "active",
  updated_at: "2026-12-25T12:00:00Z",
};

function json(value: unknown) {
  return Response.json(value);
}

describe("API reads", () => {
  it("treats a 401 session response as signed out and uses same-origin credentials", async () => {
    const fetcher = vi.fn().mockResolvedValueOnce(new Response(null, { status: 401 }));
    vi.stubGlobal("fetch", fetcher);
    const signal = new AbortController().signal;
    await expect(readSession(signal)).resolves.toBeNull();
    expect(fetcher).toHaveBeenCalledExactlyOnceWith("/api/v1/auth/me", {
      credentials: "same-origin",
      cache: "no-store",
      redirect: "error",
      headers: { Accept: "application/json" },
      signal,
    });
  });

  it("classifies a successful HTML fallback as a contract error", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValueOnce(new Response("<html></html>")));
    await expect(readSession(new AbortController().signal)).rejects.toMatchObject({
      kind: "contract",
    });
  });

  it("keeps network failure distinct from a 401", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValueOnce(new TypeError("Network unavailable")));
    await expect(readSession(new AbortController().signal)).rejects.toMatchObject({
      kind: "network",
    });
  });

  it("rejects a response whose project belongs to another workspace", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValueOnce(json({ data: project })));
    await expect(
      readProject(otherWorkspaceId, projectId, new AbortController().signal),
    ).rejects.toMatchObject({ kind: "contract" });
  });

  it("reads a project page and treats the cursor as opaque", async () => {
    const fetcher = vi
      .fn()
      .mockResolvedValueOnce(json({ data: [project], meta: { next_cursor: "cursor" } }));
    vi.stubGlobal("fetch", fetcher);
    await expect(readProjects(workspaceId, "a /?=", new AbortController().signal)).resolves.toEqual(
      {
        items: [
          {
            id: projectId,
            workspaceId,
            name: "Fixture project",
            description: null,
            version: 4,
            status: "active",
            updatedAt: project.updated_at,
          },
        ],
        next: "cursor",
      },
    );
    expect(fetcher.mock.calls[0]?.[0]).toContain("cursor=a+%2F%3F%3D");
  });

  it("rejects an invalid resource path before any HTTP request", async () => {
    const fetcher = vi.fn();
    vi.stubGlobal("fetch", fetcher);
    expect(() => readWorkspace("../auth/me", new AbortController().signal)).toThrow(ApiError);
    expect(fetcher).not.toHaveBeenCalled();
  });
});

it("uses a fresh same-origin CSRF token for each authentication write", async () => {
  const fetcher = vi
    .fn()
    .mockResolvedValueOnce(json({ csrf_token: "pre-auth" }))
    .mockResolvedValueOnce(json({ id: workspaceId, full_name: "Test account" }))
    .mockResolvedValueOnce(json({ csrf_token: "signed-in" }))
    .mockResolvedValueOnce(new Response(null, { status: 204 }));
  vi.stubGlobal("fetch", fetcher);
  await expect(signIn("test@example.test", "test password")).resolves.toMatchObject({
    id: workspaceId,
  });
  await expect(signOut()).resolves.toBeUndefined();
  expect(fetcher.mock.calls.map(([path]) => path)).toEqual([
    "/api/v1/auth/csrf",
    "/api/v1/auth/login",
    "/api/v1/auth/csrf",
    "/api/v1/auth/logout",
  ]);
  expect(fetcher.mock.calls[1]?.[1]).toMatchObject({
    method: "POST",
    credentials: "same-origin",
    headers: { "X-CSRF-Token": "pre-auth" },
  });
  expect(fetcher.mock.calls[3]?.[1]).toMatchObject({
    method: "POST",
    credentials: "same-origin",
    headers: { "X-CSRF-Token": "signed-in" },
  });
});
