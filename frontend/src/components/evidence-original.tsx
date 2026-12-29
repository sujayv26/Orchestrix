import { ActionFeedback } from "@/components/ui/state";
import { splitExcerpt, type GitHubSource } from "@/lib/evidence-api";
import { ProjectTime } from "./project-status";

export function GitHubProvenance({ source }: { source: GitHubSource }) {
  return (
    <div className="workflow-stack">
      <a className="text-action" href={source.url} target="_blank" rel="noopener noreferrer">
        {source.repository} #{source.number} ↗
      </a>
      <p className="workflow-muted">
        GitHub issue · {source.state} · Updated <ProjectTime time value={source.updated} />
      </p>
    </div>
  );
}

export function OriginalEvidenceText({
  content,
  start,
  end,
}: {
  content: string;
  start: number | null;
  end: number | null;
}) {
  const span = start !== null && end !== null ? splitExcerpt(content, start, end) : null;
  return (
    <>
      {span && (
        <blockquote className="evidence-excerpt" aria-label="Exact source excerpt">
          {span.match}
        </blockquote>
      )}
      {(start !== null || end !== null) && !span && (
        <ActionFeedback error="The excerpt range is unavailable for this version." />
      )}
      <div
        className="evidence-original"
        role="region"
        aria-label="Original evidence text"
        tabIndex={0}
      >
        {span ? (
          <>
            {span.before}
            <mark>{span.match}</mark>
            {span.after}
          </>
        ) : (
          content
        )}
      </div>
    </>
  );
}
