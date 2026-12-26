import { expect, it } from "vitest";
import { rebaseTaskDraft, taskDraft, taskWriteFields } from "./task-draft";

it("keeps edited fields and incorporates unrelated server changes during a rebase", () => {
  const before = { ...taskDraft(), title: "Initial title", description: "Initial description" };
  const edited = { ...before, description: "Unsaved text" };
  const latest = {
    ...before,
    title: "Server title",
    description: "Concurrent text",
    priority: "high",
  } as const;

  const draft = rebaseTaskDraft(before, edited, latest);
  expect(draft).toMatchObject({
    title: "Server title",
    description: "Unsaved text",
    priority: "high",
  });
  expect(taskWriteFields(draft, latest)).toEqual({ description: "Unsaved text" });
});

it("only serializes changed fields and uses explicit UTC timestamps and null clears", () => {
  const before = {
    ...taskDraft(),
    title: "Task",
    start_at: "2028-01-01T10:30",
    assigned_to: "existing",
    duration_minutes: "45",
  };
  const edited = { ...before, due_at: "2028-01-02T12:15", assigned_to: "", duration_minutes: "" };
  expect(taskWriteFields(edited, before)).toEqual({
    due_at: "2028-01-02T12:15:00.000Z",
    assigned_to: null,
    duration_minutes: null,
  });
});
