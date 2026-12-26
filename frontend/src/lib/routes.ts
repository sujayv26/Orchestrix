export const legacyLogin = "/app/login";

export const sections = [
  { id: "overview", label: "Overview" },
  { id: "tasks", label: "Tasks" },
  { id: "dependencies", label: "Dependencies" },
  { id: "evidence", label: "Evidence" },
  { id: "planning", label: "Planning" },
] as const;

export type ProjectSection = (typeof sections)[number];

export function workspacePath(id: string) {
  return "/workspaces/" + encodeURIComponent(id);
}

export function projectPath(workspaceId: string, projectId: string, section = "overview") {
  const base = workspacePath(workspaceId) + "/projects/" + encodeURIComponent(projectId);
  return section === "overview" ? base : base + "/" + section;
}
