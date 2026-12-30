export const legacyLogin = "/app/login";

export const sections = [
  { id: "overview", label: "Overview" },
  { id: "intelligence", label: "Intelligence" },
  { id: "tasks", label: "Tasks" },
  { id: "dependencies", label: "Dependencies" },
  { id: "evidence", label: "Evidence" },
  { id: "github", label: "GitHub" },
  { id: "planning", label: "Planning" },
  { id: "proposals", label: "Proposals" },
  { id: "audit", label: "Audit" },
] as const;

export type ProjectSection = (typeof sections)[number];

export function workspacePath(id: string) {
  return "/workspaces/" + encodeURIComponent(id);
}

export function projectPath(workspaceId: string, projectId: string, section = "overview") {
  const base = workspacePath(workspaceId) + "/projects/" + encodeURIComponent(projectId);
  return section === "overview" ? base : base + "/" + section;
}

export function proposalPath(workspaceId: string, projectId: string, proposalId?: string) {
  const base = projectPath(workspaceId, projectId, "proposals");
  return proposalId ? base + "?proposal=" + encodeURIComponent(proposalId) : base;
}
