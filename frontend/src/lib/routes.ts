export const legacyLogin = "/app/login";

export const sections = [
  { id: "overview", label: "Overview", legacySuffix: "" },
  { id: "tasks", label: "Tasks", legacySuffix: "" },
  { id: "dependencies", label: "Dependencies", legacySuffix: "/dependencies" },
  { id: "evidence", label: "Evidence", legacySuffix: "/documents" },
  { id: "planning", label: "Planning", legacySuffix: "/proposals" },
] as const;

export type ProjectSection = (typeof sections)[number];

export function workspacePath(id: string) {
  return "/workspaces/" + encodeURIComponent(id);
}

export function projectPath(workspaceId: string, projectId: string, section = "overview") {
  const base = workspacePath(workspaceId) + "/projects/" + encodeURIComponent(projectId);
  return section === "overview" ? base : base + "/" + section;
}

export function legacyProject(projectId: string, section: ProjectSection) {
  return "/app/projects/" + encodeURIComponent(projectId) + section.legacySuffix;
}
