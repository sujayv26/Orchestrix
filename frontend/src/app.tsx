import { Pilot } from "@/components/analytics";
import { Inbox } from "@/components/beta";
import { useInfiniteQuery, useQuery, useQueryClient } from "@tanstack/react-query";
import { Network, ArrowRight, CircleAlert, FolderKanban } from "lucide-react";
import { lazy, Suspense, useEffect } from "react";
import { Link, Route, Routes, useParams, useSearchParams } from "react-router";
import { ApplicationFrame } from "@/components/application-frame";
import { Directory } from "@/components/directories";
import { SignInForm, GoogleEmailForm } from "@/components/session-controls";
import { Button } from "@/components/ui/controls";
import { LoadingState, StateCard } from "@/components/ui/state";
import { ApiError, isResourceId, type Session, type Workspace } from "@/lib/api";
import {
  clearOtherScopes,
  projectOptions,
  projectsOptions,
  sessionExpired,
  sessionOptions,
  workspaceOptions,
  workspacesOptions,
} from "@/lib/queries";
import { projectPath, sections, type ProjectSection } from "@/lib/routes";

const AccountAccess = lazy(() => import("@/components/account-access"));
const CreateProject = lazy(() => import("@/components/create-project"));
const Landing = lazy(() => import("@/components/landing"));
const EvidenceWorkspace = lazy(() => import("@/components/evidence-workspace"));
const Intelligence = lazy(() => import("@/components/intelligence"));
const GitHubWorkspace = lazy(() => import("@/components/github-workspace"));
const PlanningStudio = lazy(() => import("@/components/planning-studio"));
const DependencyExplorer = lazy(() => import("@/components/dependency-explorer"));
const ProposalStudio = lazy(() => import("@/components/proposal-studio"));
const ProjectAudit = lazy(() => import("@/components/project-audit"));
const ProjectDashboard = lazy(() =>
  import("@/components/project-dashboard").then(({ ProjectDashboard }) => ({
    default: ProjectDashboard,
  })),
);
const TaskWorklist = lazy(() =>
  import("@/components/task-worklist").then(({ TaskWorklist }) => ({ default: TaskWorklist })),
);
const CreateWorkspace = lazy(() =>
  import("@/components/workspace-settings").then(({ CreateWorkspace }) => ({
    default: CreateWorkspace,
  })),
);
const WorkspaceSettings = lazy(() =>
  import("@/components/workspace-settings").then(({ WorkspaceSettings }) => ({
    default: WorkspaceSettings,
  })),
);

export function OrchestrixApplication() {
  return (
    <Routes>
      <Route path="/" element={<ApplicationRoute />} />
      <Route path="/workspaces/:workspaceId" element={<ApplicationRoute />} />
      <Route path="/workspaces/:workspaceId/settings" element={<ApplicationRoute settings />} />
      <Route
        path="/workspaces/:workspaceId/projects/:projectId/:section?"
        element={<ApplicationRoute />}
      />
      <Route path="*" element={<ApplicationRoute missing />} />
    </Routes>
  );
}

function ApplicationRoute({
  missing = false,
  settings = false,
}: {
  missing?: boolean;
  settings?: boolean;
}) {
  const params = useParams();
  const [search] = useSearchParams();
  const session = useQuery(sessionOptions);
  const client = useQueryClient();
  const actor = session.isSuccess ? session.data : null;
  const actorId = actor?.id ?? null;
  const scopeId = isResourceId(params.workspaceId) ? params.workspaceId.toLowerCase() : null;

  useEffect(() => {
    clearOtherScopes(client, actorId, scopeId);
  }, [client, actorId, scopeId]);

  if (session.isPending) return <LoadingState label="Checking your session…" />;

  if (session.isError) {
    return (
      <ApplicationFrame title="Workspaces" sessionState="unavailable">
        <StateCard
          icon={CircleAlert}
          title="Cannot verify your session"
          description="Check your connection and try again."
          tone="error"
        >
          <Button disabled={session.isFetching} onClick={() => void session.refetch()}>
            Try again
          </Button>
        </StateCard>
      </ApplicationFrame>
    );
  }

  if (search.get("access") === "google" && !params.workspaceId && !missing) {
    return (
      <ApplicationFrame title="Confirm email" sessionState="signed-out">
        <GoogleEmailForm />
      </ApplicationFrame>
    );
  }

  if (!actor) {
    if (!missing && !params.workspaceId) {
      const access = search.get("access");
      if (access === "create" || access === "reset")
        return (
          <ApplicationFrame
            title={access === "create" ? "Create account" : "Reset password"}
            sessionState="signed-out"
          >
            <Suspense fallback={<LoadingState label="Opening account access..." />}>
              <AccountAccess key={access} reset={access === "reset"} />
            </Suspense>
          </ApplicationFrame>
        );
      if (!sessionExpired(client) && access !== "signin")
        return (
          <Suspense fallback={<LoadingState label="Opening Orchestrix..." />}>
            <Landing />
          </Suspense>
        );
    }
    return (
      <ApplicationFrame title="Sign in" sessionState="signed-out">
        <SignInForm expired={sessionExpired(client)} />
      </ApplicationFrame>
    );
  }

  const section = sections.find((item) => item.id === (params.section ?? "overview"));
  if (
    missing ||
    !section ||
    (params.workspaceId && !scopeId) ||
    (params.projectId && !isResourceId(params.projectId))
  ) {
    return (
      <ApplicationFrame title="Location unavailable" sessionState="authenticated" session={actor}>
        <MissingLocation />
      </ApplicationFrame>
    );
  }
  if (scopeId)
    return (
      <WorkspaceRoute
        key={`${actor.id}/${scopeId}`}
        session={actor}
        workspaceId={scopeId}
        projectId={params.projectId?.toLowerCase()}
        section={section}
        settings={settings}
      />
    );
  return <WorkspacesRoute key={actor.id} session={actor} />;
}

function MissingLocation() {
  return (
    <StateCard
      icon={FolderKanban}
      title="This location is unavailable"
      description="You may have lost access or the location may no longer exist. Choose an available workspace or project."
    >
      <Button asChild>
        <Link to="/">
          Browse workspaces <ArrowRight size={16} aria-hidden="true" />
        </Link>
      </Button>
    </StateCard>
  );
}

function ResourceError({ error, retry }: { error: Error; retry: () => void }) {
  if (error instanceof ApiError && (error.status === 403 || error.status === 404))
    return <MissingLocation />;
  return (
    <StateCard
      icon={CircleAlert}
      title="Could not load this view"
      description="Try refreshing the current request."
      tone="error"
    >
      <Button onClick={retry}>Try again</Button>
    </StateCard>
  );
}

function WorkspacesRoute({ session }: { session: Session }) {
  const query = useInfiniteQuery(workspacesOptions(session.id));
  return (
    <ApplicationFrame
      title="Workspaces"
      sessionState="authenticated"
      session={session}
      actions={
        <Suspense>
          <CreateWorkspace actorId={session.id} />
        </Suspense>
      }
    >
      <Inbox actor={session.id} />
      {query.isError && !query.isFetchNextPageError ? (
        <ResourceError error={query.error} retry={() => void query.refetch()} />
      ) : query.data ? (
        <Directory
          kind="workspace"
          items={query.data.pages.flatMap((page) => page.items)}
          hasMore={query.hasNextPage}
          fetchingMore={query.isFetchingNextPage}
          pageError={query.isFetchNextPageError}
          onMore={() => void query.fetchNextPage()}
        />
      ) : (
        <LoadingState label="Loading workspaces…" />
      )}
    </ApplicationFrame>
  );
}

function WorkspaceRoute({
  session,
  workspaceId,
  projectId,
  section,
  settings,
}: {
  session: Session;
  workspaceId: string;
  projectId?: string;
  section: ProjectSection;
  settings: boolean;
}) {
  const query = useQuery(workspaceOptions(session.id, workspaceId));
  if (query.isPending) return <LoadingState label="Loading workspace…" />;
  if (!query.isSuccess) {
    return (
      <ApplicationFrame title="Workspace" sessionState="authenticated" session={session}>
        <ResourceError error={query.error} retry={() => void query.refetch()} />
      </ApplicationFrame>
    );
  }
  if (settings) {
    const workspace = query.data;
    return (
      <ApplicationFrame
        title="Workspace settings"
        sessionState="authenticated"
        session={session}
        workspace={workspace}
      >
        {workspace.isAdmin ? (
          <Suspense fallback={<LoadingState label="Opening workspace settings…" />}>
            <WorkspaceSettings actorId={session.id} workspace={workspace} />
          </Suspense>
        ) : (
          <MissingLocation />
        )}
      </ApplicationFrame>
    );
  }
  return projectId ? (
    <ProjectRoute
      key={projectId}
      session={session}
      workspace={query.data}
      projectId={projectId}
      section={section}
    />
  ) : (
    <ProjectsRoute session={session} workspace={query.data} />
  );
}

function ProjectsRoute({ session, workspace }: { session: Session; workspace: Workspace }) {
  const query = useInfiniteQuery(projectsOptions(session.id, workspace.id));
  return (
    <ApplicationFrame
      title={workspace.name}
      description={workspace.description}
      actions={
        workspace.role === "manager" ? (
          <Suspense>
            <CreateProject key={workspace.id} workspaceId={workspace.id} actorId={session.id} />
          </Suspense>
        ) : undefined
      }
      sessionState="authenticated"
      session={session}
      workspace={workspace}
    >
      <Pilot key={workspace.id} actor={session.id} space={workspace.id} admin={workspace.isAdmin} />
      {query.isError && !query.isFetchNextPageError ? (
        <ResourceError error={query.error} retry={() => void query.refetch()} />
      ) : query.data ? (
        <Directory
          kind="project"
          canCreate={workspace.role === "manager"}
          workspaceId={workspace.id}
          items={query.data.pages.flatMap((page) => page.items)}
          hasMore={query.hasNextPage}
          fetchingMore={query.isFetchingNextPage}
          pageError={query.isFetchNextPageError}
          onMore={() => void query.fetchNextPage()}
        />
      ) : (
        <LoadingState label="Loading projects…" />
      )}
    </ApplicationFrame>
  );
}

function ProjectRoute({
  session,
  workspace,
  projectId,
  section,
}: {
  session: Session;
  workspace: Workspace;
  projectId: string;
  section: ProjectSection;
}) {
  const query = useQuery(
    projectOptions(
      session.id,
      workspace.id,
      projectId,
      ["dependencies", "evidence", "planning", "proposals", "audit"].includes(section.id),
    ),
  );
  const denied = query.error instanceof ApiError && [403, 404].includes(query.error.status ?? 0);
  if (query.isPending) return <LoadingState label="Loading project…" />;
  if (!query.data || denied) {
    return (
      <ApplicationFrame
        title={section.label}
        sessionState="authenticated"
        session={session}
        workspace={workspace}
      >
        <ResourceError error={query.error!} retry={() => void query.refetch()} />
      </ApplicationFrame>
    );
  }
  const project = query.data;
  const scope = { actorId: session.id, project, role: workspace.role };
  return (
    <ApplicationFrame
      title={
        section.id === "overview"
          ? project.name
          : section.id === "planning"
            ? "Planning studio"
            : section.id === "dependencies"
              ? "Dependency workspace"
              : section.label
      }
      description={section.id === "overview" ? project.description : undefined}
      sessionState="authenticated"
      session={session}
      workspace={workspace}
      project={project}
      actions={
        section.id === "overview" && (
          <Button asChild>
            <Link to={projectPath(workspace.id, project.id, "dependencies")}>
              <Network size={17} aria-hidden="true" /> Explore dependencies{" "}
              <ArrowRight size={16} aria-hidden="true" />
            </Link>
          </Button>
        )
      }
    >
      {query.isError && (
        <div className="project-refresh-error" role="status">
          Project metadata could not be refreshed. Showing the last confirmed values.
        </div>
      )}
      {section.id === "overview" ? (
        <Suspense fallback={<LoadingState label="Opening project overview…" />}>
          <ProjectDashboard scope={scope} />
        </Suspense>
      ) : section.id === "tasks" ? (
        <Suspense fallback={<LoadingState label="Opening tasks…" />}>
          <TaskWorklist scope={scope} />
        </Suspense>
      ) : section.id === "dependencies" ? (
        <Suspense
          fallback={
            <div className="dependency-canvas dependency-canvas-loading">
              <LoadingState label="Opening dependency explorer…" />
            </div>
          }
        >
          <DependencyExplorer key={project.id} scope={scope} />
        </Suspense>
      ) : section.id === "intelligence" ? (
        <Suspense fallback={<LoadingState label="Opening intelligence…" />}>
          <Intelligence key={project.id + session.id + scope.role} scope={scope} />
        </Suspense>
      ) : section.id === "github" ? (
        <Suspense fallback={<LoadingState label="Opening GitHub issues…" />}>
          <GitHubWorkspace key={project.id + session.id} scope={scope} />
        </Suspense>
      ) : section.id === "evidence" ? (
        <Suspense fallback={<LoadingState label="Opening evidence workspace…" />}>
          <EvidenceWorkspace scope={scope} />
        </Suspense>
      ) : section.id === "proposals" ? (
        <Suspense fallback={<LoadingState label="Opening proposal studio…" />}>
          <ProposalStudio scope={scope} />
        </Suspense>
      ) : section.id === "audit" ? (
        <Suspense fallback={<LoadingState label="Opening audit history…" />}>
          <ProjectAudit scope={scope} />
        </Suspense>
      ) : (
        <Suspense fallback={<LoadingState label="Opening planning studio…" />}>
          <PlanningStudio scope={scope} />
        </Suspense>
      )}
    </ApplicationFrame>
  );
}
