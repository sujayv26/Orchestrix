import { ActionFeedback } from "@/components/ui/state";
import { splitExcerpt } from "@/lib/evidence-api";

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
