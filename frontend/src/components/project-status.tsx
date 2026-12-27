import type { ProjectStatus } from "@/lib/api";
import { statusLabels, type TaskStatus } from "@/lib/project-api";
import { Status, type StatusTone } from "./ui/state";

const taskTones: Record<TaskStatus, StatusTone> = {
  todo: "neutral",
  in_progress: "pending",
  blocked: "attention",
  completed: "active",
  cancelled: "neutral",
};

const projectStatuses: Record<ProjectStatus, { label: string; tone: StatusTone }> = {
  planned: { label: "Planned", tone: "pending" },
  active: { label: "Active", tone: "active" },
  on_hold: { label: "On hold", tone: "attention" },
  completed: { label: "Completed", tone: "active" },
  archived: { label: "Archived", tone: "neutral" },
};

export function TaskStatusBadge({ status }: { status: TaskStatus }) {
  return <Status tone={taskTones[status]}>{statusLabels[status]}</Status>;
}

export function ProjectStatusBadge({ status }: { status: ProjectStatus }) {
  const { label, tone } = projectStatuses[status];
  return <Status tone={tone}>{label}</Status>;
}

const day = new Intl.DateTimeFormat(undefined, { dateStyle: "medium" });
const dateTime = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });

export function ProjectTime({ value, time = false }: { value: string; time?: boolean }) {
  return <time dateTime={value}>{(time ? dateTime : day).format(new Date(value))}</time>;
}
