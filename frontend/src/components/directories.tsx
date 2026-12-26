import { ArrowRight, FolderKanban, LayoutGrid, SearchX } from "lucide-react";
import { useId, useState } from "react";
import { Link } from "react-router";
import { ProjectStatusBadge } from "@/components/project-status";
import { Button, Input } from "@/components/ui/controls";
import { StateCard, Status } from "@/components/ui/state";
import type { ProjectStatus, Role } from "@/lib/api";
import { projectPath, workspacePath } from "@/lib/routes";

interface DirectoryItem {
  id: string;
  name: string;
  description: string | null;
  role?: Role;
  status?: ProjectStatus;
}

export function Directory({
  kind,
  items,
  workspaceId,
  hasMore,
  fetchingMore,
  pageError,
  onMore,
}: {
  kind: "workspace" | "project";
  items: DirectoryItem[];
  workspaceId?: string;
  hasMore: boolean;
  fetchingMore: boolean;
  pageError: boolean;
  onMore: () => void;
}) {
  const [filter, setFilter] = useState("");
  const inputId = useId();
  const isWorkspace = kind === "workspace";
  const plural = isWorkspace ? "Workspaces" : "Projects";
  const Icon = isWorkspace ? LayoutGrid : FolderKanban;

  if (!items.length) {
    return (
      <StateCard
        icon={Icon}
        title={"No " + plural.toLowerCase()}
        description={
          isWorkspace
            ? "Your account has no active workspace memberships."
            : "This workspace has no active projects."
        }
      />
    );
  }

  const term = filter.trim().toLowerCase();
  const filtered = items.filter((item) => item.name.toLowerCase().includes(term));

  return (
    <section className="directory surface" aria-label={plural}>
      <div className="directory-heading">
        <h2>{plural}</h2>
        {(items.length >= 6 || filter) && (
          <div className="directory-filter">
            <label className="sr-only" htmlFor={inputId}>
              Filter loaded {plural.toLowerCase()}
            </label>
            <Input
              id={inputId}
              type="search"
              placeholder={"Filter loaded " + plural.toLowerCase()}
              value={filter}
              onChange={(event) => setFilter(event.target.value)}
            />
          </div>
        )}
      </div>
      {filtered.length ? (
        <ul className="directory-list">
          {filtered.map((item) => {
            const title = `${kind}-${item.id}-title`;
            const details = `${kind}-${item.id}-details`;
            return (
              <li key={item.id}>
                <Link
                  className="directory-row"
                  to={workspaceId ? projectPath(workspaceId, item.id) : workspacePath(item.id)}
                  aria-labelledby={title}
                  aria-describedby={
                    item.description || item.status || item.role ? details : undefined
                  }
                >
                  <span className="directory-icon">
                    <Icon size={18} aria-hidden="true" />
                  </span>
                  <span className="directory-item">
                    <span id={title} className="directory-name">
                      {item.name}
                    </span>
                    <span id={details}>
                      {item.description && (
                        <span className="directory-description">{item.description}</span>
                      )}
                      <span className="directory-attributes">
                        {item.status && <ProjectStatusBadge status={item.status} />}
                        {item.role && (
                          <Status>
                            <span className="capitalize">{item.role}</span>
                          </Status>
                        )}
                      </span>
                    </span>
                  </span>
                  <ArrowRight size={17} aria-hidden="true" />
                </Link>
              </li>
            );
          })}
        </ul>
      ) : (
        <div className="filter-empty" role="status">
          <SearchX size={18} aria-hidden="true" /> No loaded {plural.toLowerCase()} match this
          filter.
        </div>
      )}
      {hasMore && (
        <div className="directory-footer">
          {pageError && <p role="alert">Unable to load the next page.</p>}
          <Button variant="secondary" disabled={fetchingMore} onClick={onMore}>
            {fetchingMore ? "Loading…" : pageError ? "Retry next page" : "Load more"}
          </Button>
        </div>
      )}
    </section>
  );
}
