import type { Task, TaskFields } from "./project-api";

export const taskFieldLabels = {
  title: "Title",
  description: "Description",
  status: "Status",
  priority: "Priority",
  assigned_to: "Assignee",
  start_at: "Start (UTC)",
  due_at: "Due (UTC)",
  duration_minutes: "Duration in minutes",
} satisfies Record<keyof TaskFields, string>;

type TextField = "description" | "assigned_to" | "start_at" | "due_at" | "duration_minutes";
export type TaskDraft = Omit<TaskFields, TextField> & Record<TextField, string>;

export const draftKeys = Object.keys(taskFieldLabels) as (keyof TaskDraft)[];

export function taskDraft(task?: Task): TaskDraft {
  const inputDate = (value: string | null | undefined) =>
    value ? new Date(value).toISOString().slice(0, 16) : "";
  return {
    title: task?.title ?? "",
    description: task?.description ?? "",
    status: task?.status ?? "todo",
    priority: task?.priority ?? "medium",
    assigned_to: task?.assigned_to ?? "",
    start_at: inputDate(task?.start_at),
    due_at: inputDate(task?.due_at),
    duration_minutes: task?.duration_minutes?.toString() ?? "",
  };
}

export function changedFields(before: TaskDraft, after: TaskDraft) {
  return draftKeys.filter((key) => before[key] !== after[key]);
}

export function rebaseTaskDraft(before: TaskDraft, edits: TaskDraft, latest: TaskDraft): TaskDraft {
  return {
    ...latest,
    ...Object.fromEntries(changedFields(before, edits).map((key) => [key, edits[key]])),
  };
}

export function taskWriteFields(draft: TaskDraft, baseline?: TaskDraft): Partial<TaskFields> {
  const toDate = (value: string) => (value ? new Date(value + "Z").toISOString() : null);
  const fields: TaskFields = {
    title: draft.title.trim(),
    description: draft.description || null,
    status: draft.status,
    priority: draft.priority,
    assigned_to: draft.assigned_to || null,
    start_at: toDate(draft.start_at),
    due_at: toDate(draft.due_at),
    duration_minutes: draft.duration_minutes ? Number(draft.duration_minutes) : null,
  };
  return baseline
    ? Object.fromEntries(changedFields(baseline, draft).map((key) => [key, fields[key]]))
    : fields;
}
