import { useInfiniteQuery, useQuery, useQueryClient } from "@tanstack/react-query";
import { Archive, ArrowRight, FileText, Plus, Search } from "lucide-react";
import { useRef, useState, type FormEvent } from "react";
import { useSearchParams } from "react-router";
import { ApiError, isResourceId } from "@/lib/api";
import {
  appendEvidence,
  archiveEvidence,
  evidenceParams,
  indexEvidence,
  saveDocument,
  searchEvidence,
  type EvidenceHit,
  type EvidenceDocument,
  type EvidenceReference,
  type RetrievalMode,
  type SourceFilter,
} from "@/lib/evidence-api";
import {
  documentOptions,
  documentsOptions,
  evidenceKey,
  originalOptions,
  useEvidenceCapabilities,
  versionsOptions,
} from "@/lib/evidence-queries";
import { canWriteTasks, type ProjectScope } from "@/lib/project-queries";
import { useAction } from "@/lib/use-action";
import { OriginalEvidenceText, GitHubProvenance } from "./evidence-original";
import { ProjectTime } from "./project-status";
import { Button, Input } from "./ui/controls";
import { Dialog } from "./ui/dialog";
import { ActionFeedback, LoadingState, Status } from "./ui/state";

export default function EvidenceWorkspace({ scope }: { scope: ProjectScope }) {
  const [params, setParams] = useSearchParams();
  const [create, setCreate] = useState(false);
  const [notice, setNotice] = useState("");
  const [results, setResults] = useState<{ hits: EvidenceHit[]; mode: RetrievalMode }>();
  const [mode, setMode] = useState<RetrievalMode>("keyword");
  const [source, setSource] = useState<SourceFilter>("");
  const [searchError, setSearchError] = useState("");
  const opener = useRef<HTMLButtonElement>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  const caps = useEvidenceCapabilities(scope);
  const docs = useInfiniteQuery(documentsOptions(scope));
  const action = useAction(scope.actorId, scope.project.workspaceId);
  const writable = canWriteTasks(scope.role) && scope.project.status !== "archived";
  const documentId = params.get("document");
  const version = params.get("version");
  const document = isResourceId(documentId) ? documentId.toLowerCase() : null;

  function inspect(id: string, button?: HTMLButtonElement, reference?: EvidenceReference) {
    opener.current = button ?? null;
    setParams(reference ? evidenceParams(reference) : new URLSearchParams({ document: id }), {
      replace: true,
    });
  }

  function find(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const query = String(new FormData(event.currentTarget).get("q") ?? "").trim();
    if (!query || Array.from(query).length > 256) {
      setSearchError("Enter search terms of up to 256 characters.");
      return;
    }
    setSearchError("");
    setResults(undefined);
    void action.run(async () =>
      setResults(
        await searchEvidence(
          scope.project.id,
          query,
          caps.modes.includes(mode) ? mode : "keyword",
          source,
        ),
      ),
    );
  }

  return (
    <div className="project-flow">
      <section className="surface workflow-panel" aria-labelledby="evidence-search">
        <h2 id="evidence-search">Search evidence</h2>
        <form onSubmit={find} className="evidence-search-form">
          <label className="sr-only" htmlFor="evidence-terms">
            Search terms
          </label>
          <Input
            id="evidence-terms"
            name="q"
            type="search"
            required
            placeholder="Search notes and GitHub issues"
          />
          <label>
            <span className="sr-only">Evidence source</span>
            <select
              className="input"
              disabled={action.pending}
              value={source}
              onChange={(event) => {
                setSource(event.target.value as SourceFilter);
                setResults(undefined);
                setMode("keyword");
              }}
            >
              <option value="">All sources</option>
              <option value="manual_note">Project notes</option>
              <option value="github_issue">GitHub issues</option>
            </select>
          </label>
          {!source && caps.modes.length > 1 && (
            <label className="evidence-mode">
              <span className="sr-only">Retrieval mode</span>
              <select
                className="input"
                value={caps.modes.includes(mode) ? mode : "keyword"}
                onChange={(event) => setMode(event.target.value as RetrievalMode)}
              >
                {caps.modes.map((option) => (
                  <option value={option} key={option}>
                    {option}
                  </option>
                ))}
              </select>
            </label>
          )}
          <Button type="submit" disabled={action.pending}>
            <Search size={16} aria-hidden="true" /> Search
          </Button>
        </form>
        {action.pending && <p role="status">Searching permitted evidence…</p>}
        <ActionFeedback error={searchError || action.error} />
        {results && (
          <>
            <p className="workflow-muted" role="status">
              {results.hits.length} {results.hits.length === 1 ? "result" : "results"} ·{" "}
              {results.mode} retrieval
            </p>
            {!!results.hits.length && (
              <ul className="project-read-list evidence-results">
                {results.hits.map((hit) => (
                  <li key={hit.versionId}>
                    <div>
                      <button
                        className="task-title-link"
                        onClick={(event) => inspect(hit.documentId, event.currentTarget, hit)}
                      >
                        {hit.github ? hit.github.title : hit.title}
                      </button>
                      <p className="workflow-muted">
                        {hit.github
                          ? "GitHub · " +
                            hit.github.repository +
                            " #" +
                            hit.github.number +
                            " · " +
                            hit.github.state
                          : "Project note"}
                      </p>
                      {hit.excerpt && (
                        <blockquote className="evidence-excerpt">{hit.excerpt}</blockquote>
                      )}
                    </div>
                    <span className="font-mono">v{hit.version}</span>
                  </li>
                ))}
              </ul>
            )}
          </>
        )}
      </section>
      <section className="surface directory" aria-labelledby="evidence-documents">
        <div className="directory-heading">
          <h2 id="evidence-documents" tabIndex={-1} ref={heading}>
            Project notes
          </h2>
          {writable && (
            <Dialog
              open={create}
              onOpenChange={setCreate}
              title="Add evidence"
              description="Save an engineering note as an immutable source version."
              trigger={
                <Button>
                  <Plus size={16} aria-hidden="true" /> Add evidence
                </Button>
              }
            >
              <EvidenceForm
                scope={scope}
                onSave={(id) => {
                  setCreate(false);
                  setNotice("Evidence saved.");
                  inspect(id);
                }}
              />
            </Dialog>
          )}
        </div>
        {notice && (
          <div className="dependency-note">
            <ActionFeedback success={notice} />
          </div>
        )}
        {docs.isPending ? (
          <LoadingState label="Loading project notes…" />
        ) : docs.isError && !docs.isFetchNextPageError ? (
          <div className="directory-footer">
            <ActionFeedback error="Project notes could not load." />
            <Button variant="secondary" onClick={() => void docs.refetch()}>
              Retry notes
            </Button>
          </div>
        ) : docs.data?.pages.some((page) => page.items.length) ? (
          <ul className="directory-list evidence-library">
            {docs.data.pages
              .flatMap((page) => page.items)
              .map((item) => (
                <li key={item.id}>
                  <button
                    className="directory-row evidence-row"
                    onClick={(event) => inspect(item.id, event.currentTarget)}
                  >
                    <span className="directory-icon">
                      <FileText size={16} aria-hidden="true" />
                    </span>
                    <span>
                      <strong className="directory-name">{item.title}</strong>
                      <span className="directory-description">
                        Current v{item.current.number} · <ProjectTime value={item.updatedAt} />
                      </span>
                    </span>
                    <ArrowRight size={17} aria-hidden="true" />
                  </button>
                </li>
              ))}
          </ul>
        ) : (
          <p className="dependency-note">No project notes yet.</p>
        )}
        {docs.hasNextPage && (
          <div className="directory-footer">
            <Button
              variant="secondary"
              disabled={docs.isFetchingNextPage}
              onClick={() => void docs.fetchNextPage()}
            >
              {docs.isFetchNextPageError ? "Retry next page" : "Load more notes"}
            </Button>
          </div>
        )}
      </section>
      <Dialog
        open={!!document}
        onOpenChange={(open) => {
          if (!open) setParams({}, { replace: true });
        }}
        onCloseAutoFocus={(event) => {
          event.preventDefault();
          (opener.current?.isConnected ? opener.current : heading.current)?.focus();
        }}
        placement="right"
        className="evidence-drawer"
        title="Evidence inspection"
        description={scope.project.name}
      >
        {document && params.get("source") === "github_issue" && isResourceId(version) ? (
          <IssueOriginal scope={scope} document={document} version={version} params={params} />
        ) : (
          document && (
            <EvidenceInspector
              key={document}
              scope={scope}
              documentId={document}
              selected={isResourceId(version) ? version.toLowerCase() : null}
              start={params.get("start")}
              end={params.get("end")}
              onVersion={(versionId) =>
                setParams({ document, version: versionId }, { replace: true })
              }
              onUnavailable={() =>
                setResults(
                  (current) =>
                    current && {
                      ...current,
                      hits: current.hits.filter((hit) => hit.documentId !== document),
                    },
                )
              }
              onArchive={() => {
                setResults(
                  (current) =>
                    current && {
                      ...current,
                      hits: current.hits.filter((hit) => hit.documentId !== document),
                    },
                );
                setNotice("Evidence archived.");
                setParams({}, { replace: true });
              }}
            />
          )
        )}
      </Dialog>
    </div>
  );
}

function IssueOriginal({
  scope,
  document,
  version,
  params,
}: {
  scope: ProjectScope;
  document: string;
  version: string;
  params: URLSearchParams;
}) {
  const original = useQuery(originalOptions(scope, document, version));
  if (original.isFetching) return <LoadingState label="Checking issue access…" />;
  if (!original.isSuccess || !original.data.github)
    return (
      <div className="workflow-stack">
        <ActionFeedback error="This issue version is unavailable." />
        <Button variant="secondary" onClick={() => void original.refetch()}>
          Retry evidence
        </Button>
      </div>
    );
  const row = original.data;
  return (
    <div className="workflow-stack evidence-inspector">
      <div className="workflow-heading">
        <h3 dir="auto">{original.data.github.title}</h3>
        <Status tone="active">Pinned v{row.number}</Status>
      </div>
      <GitHubProvenance source={original.data.github} />
      <OriginalEvidenceText
        content={row.content}
        start={params.has("start") ? Number(params.get("start")) : null}
        end={params.has("end") ? Number(params.get("end")) : null}
      />
    </div>
  );
}

function EvidenceInspector({
  scope,
  documentId,
  selected,
  start,
  end,
  onVersion,
  onArchive,
  onUnavailable,
}: {
  scope: ProjectScope;
  documentId: string;
  selected: string | null;
  start: string | null;
  end: string | null;
  onVersion: (version: string) => void;
  onArchive: () => void;
  onUnavailable: () => void;
}) {
  const note = useQuery(documentOptions(scope, documentId));
  if (note.isPending) return <LoadingState label="Loading evidence…" />;
  if (!note.isSuccess) {
    const unavailable =
      note.error instanceof ApiError && [403, 404].includes(note.error.status ?? 0);
    return (
      <div className="workflow-stack">
        <ActionFeedback
          error={unavailable ? "This evidence is unavailable." : "Could not load evidence."}
        />
        <Button
          variant="secondary"
          onClick={() => {
            if (unavailable) onUnavailable();
            void note.refetch();
          }}
        >
          Retry evidence
        </Button>
      </div>
    );
  }
  return (
    <EvidenceVersionPanel
      scope={scope}
      note={note.data}
      versionId={selected ?? note.data.current.id}
      start={start}
      end={end}
      onVersion={onVersion}
      onArchive={onArchive}
    />
  );
}

function EvidenceVersionPanel({
  scope,
  note,
  versionId,
  start,
  end,
  onVersion,
  onArchive,
}: {
  scope: ProjectScope;
  note: EvidenceDocument;
  versionId: string;
  start: string | null;
  end: string | null;
  onVersion: (version: string) => void;
  onArchive: () => void;
}) {
  const client = useQueryClient();
  const current = versionId === note.current.id;
  const original = useQuery(originalOptions(scope, note.id, versionId));
  const versions = useInfiniteQuery(versionsOptions(scope, note.id));
  const caps = useEvidenceCapabilities(scope);
  const action = useAction(scope.actorId, scope.project.workspaceId);
  const [compose, setCompose] = useState(false);
  const [confirmArchive, setConfirmArchive] = useState(false);
  const active = scope.project.status !== "archived";
  const canEdit = active && canWriteTasks(scope.role);
  const refresh = () => client.invalidateQueries({ queryKey: evidenceKey(scope) });
  const content = original.isSuccess ? original.data.content : null;

  return (
    <div className="workflow-stack evidence-inspector">
      <h3>{note.title}</h3>
      {original.isPending ? (
        <LoadingState label="Loading original source…" />
      ) : original.isError ? (
        <div className="workflow-stack">
          <ActionFeedback error="This source version is unavailable." />
          <Button variant="secondary" onClick={() => void original.refetch()}>
            Retry source
          </Button>
        </div>
      ) : (
        <>
          <div className="workflow-heading">
            <h4>Original text</h4>
            <Status tone={current ? "active" : "neutral"}>
              {current ? "Current" : "Historical"} v{original.data.number}
            </Status>
          </div>
          <OriginalEvidenceText
            content={content ?? ""}
            start={start === null ? null : /^\d+$/.test(start) ? Number(start) : NaN}
            end={end === null ? null : /^\d+$/.test(end) ? Number(end) : NaN}
          />
        </>
      )}
      {canEdit && current && original.isSuccess && !compose && (
        <Button variant="secondary" onClick={() => setCompose(true)}>
          Add version
        </Button>
      )}
      {compose && canEdit && original.isSuccess && (
        <EvidenceForm
          scope={scope}
          note={note}
          original={original.data.content}
          onSave={(_, version) => {
            if (version) onVersion(version);
            setCompose(false);
          }}
          onCancel={() => setCompose(false)}
        />
      )}
      {caps.indexing && canEdit && current && original.isSuccess && (
        <Button
          variant="secondary"
          disabled={action.pending}
          onClick={() =>
            void action.run(async () => {
              await indexEvidence(scope.project.id, note.id, versionId);
            }, "Current version indexed.")
          }
        >
          Index current version
        </Button>
      )}
      <section className="workflow-stack" aria-label="Version history">
        <h4>Version history</h4>
        {versions.isPending ? (
          <p role="status">Loading versions…</p>
        ) : versions.isError && !versions.isFetchNextPageError ? (
          <Button variant="secondary" onClick={() => void versions.refetch()}>
            Retry version history
          </Button>
        ) : (
          <ul className="evidence-versions">
            {versions.data?.pages
              .flatMap((page) => page.items)
              .map((version) => (
                <li key={version.id}>
                  <Button
                    variant="ghost"
                    aria-pressed={version.id === versionId}
                    onClick={() => {
                      setCompose(false);
                      onVersion(version.id);
                    }}
                  >
                    <span>
                      {version.id === note.current.id ? "Current" : "Historical"} v{version.number}
                    </span>
                    <ProjectTime value={version.createdAt} />
                  </Button>
                </li>
              ))}
          </ul>
        )}
        {versions.hasNextPage && (
          <Button
            variant="secondary"
            onClick={() => void versions.fetchNextPage()}
            disabled={versions.isFetchingNextPage}
          >
            Load more versions
          </Button>
        )}
      </section>
      <ActionFeedback error={action.error} success={action.success} />
      {active &&
        scope.role === "manager" &&
        (confirmArchive ? (
          <div className="task-conflict workflow-stack">
            <p>Archive this note? Its versions will become unavailable to project readers.</p>
            <div className="workflow-actions">
              <Button
                disabled={action.pending}
                onClick={() =>
                  void action.run(async () => {
                    await archiveEvidence(scope.project.id, note.id);
                    onArchive();
                    await refresh();
                  })
                }
              >
                Confirm archive
              </Button>
              <Button variant="secondary" onClick={() => setConfirmArchive(false)}>
                Cancel
              </Button>
            </div>
          </div>
        ) : (
          <Button
            variant="ghost"
            className="task-archive-button"
            onClick={() => setConfirmArchive(true)}
          >
            <Archive size={15} aria-hidden="true" /> Archive note
          </Button>
        ))}
    </div>
  );
}

function EvidenceForm({
  scope,
  note,
  original,
  onSave,
  onCancel,
}: {
  scope: ProjectScope;
  note?: EvidenceDocument;
  original?: string;
  onSave: (id: string, version?: string) => void;
  onCancel?: () => void;
}) {
  const client = useQueryClient();
  const action = useAction(scope.actorId, scope.project.workspaceId);
  const [base, setBase] = useState(note?.current.number ?? 0);
  const [conflict, setConflict] = useState(false);
  const [validation, setValidation] = useState("");
  const projectId = scope.project.id;

  function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (conflict) return;
    const fields = new FormData(event.currentTarget);
    const title = String(fields.get("title") ?? "").trim();
    const content = String(fields.get("content") ?? "");
    if (
      (!note && (!title || Array.from(title).length > 250)) ||
      !content.trim() ||
      Array.from(content).length > 16000
    ) {
      setValidation(
        "Provide a title of up to 250 characters and note text of up to 16,000 characters.",
      );
      return;
    }
    setValidation("");
    void action.run(async () => {
      try {
        if (note) {
          const saved = await appendEvidence(projectId, note.id, content, base);
          onSave(note.id, saved.id);
        } else {
          const saved = await saveDocument(projectId, title, content);
          onSave(saved.id);
        }
      } catch (error) {
        if (error instanceof ApiError && error.code === "DOCUMENT_VERSION_CONFLICT") {
          setConflict(true);
          return;
        }
        throw error;
      }
      await client.invalidateQueries({ queryKey: evidenceKey(scope) });
    });
  }
  return (
    <form className="workflow-form" onSubmit={save}>
      {!note && (
        <label>
          Note title <Input name="title" required readOnly={action.pending} />
        </label>
      )}
      <label>
        Note text{" "}
        <textarea
          className="input"
          rows={7}
          name="content"
          defaultValue={original}
          required
          readOnly={action.pending}
        />
      </label>
      {conflict && note && (
        <div className="task-conflict workflow-stack">
          <p role="alert">A newer version was saved. Your draft is still here.</p>
          <Button
            variant="secondary"
            disabled={action.pending}
            onClick={() =>
              void action.run(async () => {
                const latest = await client.fetchQuery(documentOptions(scope, note.id));
                setBase(latest.current.number);
                setConflict(false);
              }, "Latest version loaded. Review your text before appending.")
            }
          >
            Refresh current version
          </Button>
        </div>
      )}
      <ActionFeedback error={validation || action.error} success={action.success} />
      <div className="workflow-actions">
        <Button type="submit" disabled={action.pending || conflict}>
          {note ? "Save new version" : "Save evidence"}
        </Button>
        {onCancel && (
          <Button variant="secondary" disabled={action.pending} onClick={onCancel}>
            Cancel
          </Button>
        )}
      </div>
    </form>
  );
}
