import { Check, ChevronDown, CircleAlert, Clock3, GitBranch, X } from "lucide-react";
import { operations, type Execution } from "@/lib/workflow";
import "./execution.css";

const routes = {
  brief: "Project brief",
  blocker: "Blocker analysis",
  report: "Project report",
  question: "Project question",
};
const status = { ok: "Completed", failed: "Failed", attention: "Needs attention" };

function duration(ms: number) {
  return ms < 0.1 ? "<0.1 ms" : ms < 1000 ? ms.toFixed(1) + " ms" : (ms / 1000).toFixed(2) + " s";
}

export function ExecutionTimeline({
  run,
  collapsed = false,
}: {
  run?: Execution;
  collapsed?: boolean;
}) {
  if (!run) return null;
  const label = routes[run.route];
  const name = label + " execution";
  const impacts = run.events.filter((event) => event.tool === "impact");
  return (
    <details className="execution" key={run.correlation_id} open={!collapsed}>
      <summary>
        <GitBranch size={17} aria-hidden="true" />
        <strong>{name}</strong>
        <span className="execution-time">
          <Clock3 size={13} aria-hidden="true" />
          {duration(run.ms)}
        </span>
        <ChevronDown className="execution-chevron" size={16} aria-hidden="true" />
      </summary>
      <div className="execution-body">
        <p>
          {run.provider === "offline_mock" ? "Offline mock" : "Deterministic tools"} ·{" "}
          {run.events.length} steps
        </p>
        <ol aria-label={name}>
          {run.events.map((event, index) => {
            const [title, description, countLabel] = operations[event.tool];
            const Icon =
              event.status === "ok" ? Check : event.status === "failed" ? X : CircleAlert;
            const step =
              event.tool === "impact" && impacts.length > 1
                ? event === impacts[0]
                  ? "Current blocker paths"
                  : "Selected task paths"
                : title;
            return (
              <li key={index} data-status={event.status}>
                <details>
                  <summary>
                    <span className="execution-node">
                      <Icon size={14} aria-hidden="true" />
                    </span>
                    <span>
                      {event.status === "failed" ? <strong>Failed · {event.tool}</strong> : step}
                      {event.status !== "failed" && (
                        <span className="sr-only"> · {status[event.status]}</span>
                      )}
                    </span>
                    <span className="execution-time">{duration(event.ms)}</span>
                    <ChevronDown className="execution-chevron" size={14} aria-hidden="true" />
                  </summary>
                  <div className="execution-note">
                    <strong>
                      {event.tool} · {status[event.status]}
                    </strong>
                    {event.count !== undefined && countLabel && (
                      <span>
                        {countLabel} · {event.count}
                      </span>
                    )}
                    <p>
                      {event.status === "failed"
                        ? "This step did not produce a usable result. Check the request feedback."
                        : description}
                    </p>
                  </div>
                </details>
              </li>
            );
          })}
        </ol>
        <footer>
          Timings include nested steps. <span>Run {run.correlation_id}</span>
        </footer>
      </div>
    </details>
  );
}
