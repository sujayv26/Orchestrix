import {
  Network,
  ListChecks,
  Files,
  History,
  Sparkles,
  ClipboardCheck,
  ArrowUpRight,
  FolderKanban,
  LayoutGrid,
  Menu,
  PanelRight,
  Settings,
} from "lucide-react";
import { useEffect, useRef, type ReactNode } from "react";
import { Link, NavLink, useLocation } from "react-router";
import { Dialog, CloseDialog } from "@/components/ui/dialog";
import { Button } from "@/components/ui/controls";
import { Status, type StatusTone } from "@/components/ui/state";
import { ThemeSwitch } from "@/components/theme-switch";
import { SignOutControl } from "@/components/session-controls";
import type { Project, Session, Workspace } from "@/lib/api";
import { projectPath, sections, workspacePath } from "@/lib/routes";

import { OrchestrixLogo } from "./OrchestrixLogo";
const icons = {
  overview: LayoutGrid,
  tasks: ListChecks,
  dependencies: Network,
  evidence: Files,
  planning: Sparkles,
  proposals: ClipboardCheck,
  audit: History,
};
type SessionState = "checking" | "signed-out" | "unavailable" | "authenticated";

const sessionLabels = {
  checking: { label: "Checking session", tone: "pending" },
  "signed-out": { label: "Signed out", tone: "neutral" },
  unavailable: { label: "Unavailable", tone: "error" },
  authenticated: { label: "Signed in", tone: "active" },
} satisfies Record<SessionState, { label: string; tone: StatusTone }>;

interface Scope {
  sessionState: SessionState;
  session?: Session;
  workspace?: Workspace;
  project?: Project;
}

interface FrameProps extends Scope {
  title: string;
  context: string;
  description?: string | null;
  actions?: ReactNode;
  featureCanvas?: boolean;
  children: ReactNode;
}

function Navigation({ workspace, modal = false }: { workspace?: Workspace; modal?: boolean }) {
  const item = (node: React.ReactElement) => (modal ? <CloseDialog>{node}</CloseDialog> : node);

  return (
    <div className="navigation-contents">
      <nav aria-label="Workspace navigation">
        <div className="section-label">Workspace</div>
        {item(
          <NavLink end to="/" className="rail-link">
            <LayoutGrid size={16} aria-hidden="true" /> All workspaces
          </NavLink>,
        )}
        {workspace &&
          item(
            <NavLink end to={workspacePath(workspace.id)} className="rail-link">
              <FolderKanban size={16} aria-hidden="true" /> <span>{workspace.name}</span>
            </NavLink>,
          )}
        {workspace?.isAdmin &&
          item(
            <NavLink to={workspacePath(workspace.id) + "/settings"} className="rail-link">
              <Settings size={16} aria-hidden="true" /> Workspace settings
            </NavLink>,
          )}
      </nav>
      <a className="rail-link legacy-link" href="/app">
        Review app <ArrowUpRight size={15} aria-hidden="true" />
      </a>
    </div>
  );
}

function Inspection({ sessionState, session, workspace, project }: Scope) {
  const status = sessionLabels[sessionState];

  return (
    <dl className="inspection-list">
      <div>
        <dt>Session</dt>
        <dd>
          <Status tone={status.tone}>{status.label}</Status>
        </dd>
      </div>
      {session && (
        <div>
          <dt>Account</dt>
          <dd>{session.fullName}</dd>
        </div>
      )}
      {workspace && (
        <>
          <div>
            <dt>Workspace</dt>
            <dd>{workspace.name}</dd>
          </div>
          <div>
            <dt>Role</dt>
            <dd className="capitalize">{workspace.role}</dd>
          </div>
          {workspace.isAdmin && (
            <div>
              <dt>Workspace administration</dt>
              <dd>Granted</dd>
            </div>
          )}
        </>
      )}
      {project && (
        <>
          <div>
            <dt>Project</dt>
            <dd>{project.name}</dd>
          </div>
          <div>
            <dt>Committed plan</dt>
            <dd className="font-mono">
              {project.version === null ? "Version unavailable" : "v" + project.version}
            </dd>
          </div>
        </>
      )}
    </dl>
  );
}

function ProjectNavigation({ workspace, project }: Scope) {
  const node = useRef<HTMLElement>(null);
  const { pathname } = useLocation();
  useEffect(() => {
    const nav = node.current;
    if (!nav) return;
    function revealSelection() {
      const active = nav?.querySelector('[aria-current="page"]');
      if (!nav || !active) return;
      const bounds = nav.getBoundingClientRect();
      const tab = active.getBoundingClientRect();
      if (tab.right > bounds.right) nav.scrollLeft += tab.right - bounds.right + 4;
      else if (tab.left < bounds.left) nav.scrollLeft += tab.left - bounds.left - 4;
    }
    revealSelection();
    const observer = new ResizeObserver(revealSelection);
    observer.observe(nav);
    return () => observer.disconnect();
  }, [pathname]);
  if (!workspace || !project) {
    return (
      <nav className="top-nav" aria-label="Application navigation">
        <NavLink to="/" end>
          Workspaces
        </NavLink>
      </nav>
    );
  }

  return (
    <nav className="top-nav" aria-label="Project navigation" ref={node}>
      {sections
        .filter((section) => section.id !== "proposals" || workspace.role !== "viewer")
        .filter((section) => section.id !== "audit" || workspace.role === "manager")
        .map((section) => {
          const Icon = icons[section.id];
          return (
            <NavLink key={section.id} end to={projectPath(workspace.id, project.id, section.id)}>
              <Icon size={17} aria-hidden="true" /> {section.label}
            </NavLink>
          );
        })}
    </nav>
  );
}

export function ApplicationFrame({
  title,
  context,
  description,
  children,
  actions,
  featureCanvas,
  ...scope
}: FrameProps) {
  if (scope.sessionState === "signed-out")
    return (
      <div className="welcome">
        <a className="skip-link" href="#main-content" tabIndex={0}>
          Skip to main content
        </a>
        <div className="orbit-stage">
          <svg viewBox="0 0 800 800" aria-hidden="true">
            {[200, 250, 300, 350, 395].map((r, i) => (
              <g key={r} transform={"rotate(" + (i * 73 - 131) + " 400 400)"}>
                <circle
                  cx="400"
                  cy="400"
                  r={r}
                  fill="none"
                  stroke="currentColor"
                  opacity=".24"
                  strokeDasharray={i % 2 ? "2 6" : undefined}
                />
                <circle cx={400 + r} cy="400" r={i % 2 ? 4 : 6} fill="currentColor" />
              </g>
            ))}
          </svg>
          <OrchestrixLogo motion="intro" size={90} />
          <span className="section-label">Engineering intelligence</span>
        </div>
        <main id="main-content" tabIndex={-1}>
          <div className="welcome-controls">
            <ThemeSwitch />
          </div>
          {children}
        </main>
      </div>
    );
  return (
    <div className={featureCanvas ? "app-frame app-frame-feature" : "app-frame"}>
      <a className="skip-link" href="#main-content" tabIndex={0}>
        Skip to main content
      </a>
      <header className="masthead">
        <div className="masthead-inner">
          <div className="identity">
            <Dialog
              placement="left"
              title="Workspace navigation"
              description="Browse workspaces or open the review application."
              trigger={
                <Button
                  className="mobile-navigation"
                  size="icon"
                  variant="ghost"
                  aria-label="Open navigation"
                >
                  <Menu size={19} aria-hidden="true" />
                </Button>
              }
            >
              <Navigation workspace={scope.workspace} modal />
            </Dialog>
            <Link className="wordmark" to="/" aria-label="Orchestrix workspaces">
              <OrchestrixLogo size={32} variant="icon" />{" "}
              <span>{scope.project?.name ?? "Orchestrix"}</span>
            </Link>
          </div>
          <div className="breadcrumb">
            {scope.project ? scope.workspace?.name + " / " + scope.project.name : context}
          </div>
          <ProjectNavigation {...scope} />
          <div className="masthead-actions">
            <Dialog
              placement="right"
              title="Workspace context"
              description="Session and selected resource details."
              trigger={
                <Button
                  className="inspection-toggle"
                  size="icon"
                  variant="secondary"
                  aria-label="Open context"
                >
                  <PanelRight size={17} aria-hidden="true" />
                </Button>
              }
            >
              <Inspection {...scope} />
            </Dialog>
            <ThemeSwitch />
            {scope.session && <SignOutControl key={scope.session.id} actorId={scope.session.id} />}
          </div>
        </div>
      </header>
      <div className="canvas">
        <div className="page-heading page-heading-layout">
          <div>
            <div className="section-label page-context">
              {scope.project && scope.workspace?.name === context ? "Project overview" : context}
            </div>
            <h1 id="page-title">{title}</h1>
            {description && <p>{description}</p>}
          </div>
          {actions}
        </div>
        <div className="shell-layout">
          <aside className="workspace-rail surface" aria-label="Workspace sidebar">
            <Link to="/" className="rail-brand" aria-label="Orchestrix AI home">
              <OrchestrixLogo size={35} />
            </Link>
            {scope.project && (
              <>
                <div className="project-chip">
                  <strong>{scope.project.name}</strong>
                  <small>{scope.workspace?.name}</small>
                </div>
                <ProjectNavigation {...scope} />
              </>
            )}
            <Navigation workspace={scope.workspace} />
            {scope.session && (
              <div className="rail-user">
                {scope.session.fullName}
                <small className="capitalize">{scope.workspace?.role}</small>
              </div>
            )}
          </aside>
          <main
            className="workspace-content"
            id="main-content"
            tabIndex={-1}
            aria-labelledby="page-title"
          >
            {children}
          </main>
          <aside className="context-rail surface" aria-label="Workspace context">
            <h2 className="section-label">Workspace context</h2>
            <Inspection {...scope} />
          </aside>
        </div>
      </div>
    </div>
  );
}
