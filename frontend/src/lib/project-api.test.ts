import { expect, it, vi } from "vitest";
import { archiveTask, defaultTaskFilters, readTasks, saveTask } from "./project-api";

const workspace = "1eb5bdfb-5864-4d07-8f1d-dd75d9069671";
const project = "44ca05e3-286d-4a51-a437-41271e9e90fc";
const task = "31c1089e-bf4c-4210-9ec7-194ee4d12f25";

it("sends version and CSRF preconditions and exposes a scoped version-conflict code", async () => {
  const fetcher = vi
    .fn()
    .mockResolvedValueOnce(Response.json({ csrf_token: "fixture-csrf" }))
    .mockResolvedValueOnce(Response.json({ error: { code: "VERSION_CONFLICT" } }, { status: 409 }))
    .mockResolvedValueOnce(Response.json({ csrf_token: "fresh-csrf" }))
    .mockResolvedValueOnce(new Response(null, { status: 204 }));
  vi.stubGlobal("fetch", fetcher);

  await expect(
    saveTask(workspace, project, 7, { status: "completed" }, task),
  ).rejects.toMatchObject({ code: "VERSION_CONFLICT" });
  expect(fetcher.mock.calls[1]).toMatchObject([
    `/api/v1/projects/${project}/tasks/${task}`,
    {
      method: "PATCH",
      headers: { "X-Expected-Project-Version": "7", "X-CSRF-Token": "fixture-csrf" },
      body: '{"status":"completed"}',
    },
  ]);
  await expect(archiveTask(project, task, 9)).resolves.toBeUndefined();
  expect(fetcher.mock.calls[3]?.[1]).toMatchObject({
    method: "DELETE",
    headers: { "X-Expected-Project-Version": "9", "X-CSRF-Token": "fresh-csrf" },
  });
});

it("uses server filters and encodes search and cursors as data", async () => {
  const fetcher = vi
    .fn()
    .mockResolvedValue(Response.json({ data: [], meta: { next_cursor: "next" } }));
  vi.stubGlobal("fetch", fetcher);
  const response = await readTasks(
    workspace,
    project,
    { ...defaultTaskFilters, q: "a & b", priority: "high" },
    "a? /",
    12,
    new AbortController().signal,
  );
  expect(response).toEqual({ items: [], next: "next" });
  const url = new URL(fetcher.mock.calls[0]?.[0], "http://localhost");
  expect(Object.fromEntries(url.searchParams)).toEqual({
    q: "a & b",
    priority: "high",
    sort: "-created_at",
    cursor: "a? /",
    limit: "12",
  });
});
