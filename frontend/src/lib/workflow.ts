// This is the complete presentation vocabulary. Never render arbitrary tool output.
export const operations = {
  route: ["Request received", "The selected project operation limits which tools can run."],
  access: [
    "Evidence access checked",
    "Only sources allowed by your current permissions can be returned.",
  ],
  reserve: ["Input saved", "The original request is preserved for review and safe retry."],
  resume: [
    "Saved input resumed",
    "The server checked the original input, its owner and current access.",
  ],
  context: [
    "Project context loaded",
    "Active tasks and dependencies came from the authorized plan.",
    "Active tasks",
  ],
  resolve: [
    "Task lookup",
    "The backend checked visible tasks. Multiple matches require clarification.",
    "Matches",
  ],
  impact: [
    "Dependency analysis",
    "The backend followed official dependency paths. Timing and schedule risk require separate evidence.",
    "Reachable tasks",
  ],
  evidence: [
    "Evidence search",
    "Matches come from accessible source versions. Inspect the related citations to assess support.",
    "Matches",
  ],
  search: [
    "Retrieval mode checked",
    "The planner checked the selected retrieval mode and available excerpts.",
    "Excerpts",
  ],
  planner: [
    "Plan interpreted",
    "The offline mock interpreted the request under a structured output contract.",
  ],
  validate: [
    "Result checked",
    "The backend validates the interpretation and references before staging any draft. Manager approval is still required.",
  ],
  replay: [
    "Saved result returned",
    "This request reused an authorized receipt without running the planner again.",
  ],
  question: [
    "Question interpreted",
    "The offline mock classified your question. The backend calculates the answer.",
  ],
  report: [
    "Report calculation",
    "Counts and paths use one authorized snapshot of the official plan.",
  ],
  answer: [
    "Answer assembly",
    "The backend uses accessible records for facts, paths and source references.",
  ],
  github: [
    "Issue evidence checked",
    "Only accessible saved issue versions can appear in the answer.",
    "Matches",
  ],
  clarify: [
    "Clarification required",
    "Review the request and supply the missing detail before continuing.",
    "Candidates",
  ],
  recover: [
    "Recovery available",
    "Retry the request or continue with manual review. No official change was applied.",
  ],
} as const;

export type Stage = {
  tool: keyof typeof operations;
  status: "ok" | "failed" | "attention";
  ms: number;
  count?: number;
};
export type Execution = {
  correlation_id: string;
  route: "question" | "report" | "brief" | "blocker";
  provider: "offline_mock" | "deterministic";
  ms: number;
  events: Stage[];
};

function duration(value: unknown): value is number {
  return typeof value === "number" && Number.isFinite(value) && value >= 0;
}
function stage(value: unknown): value is Stage {
  if (!value || typeof value !== "object") return false;
  const row = value as Partial<Stage>;
  return (
    typeof row.tool === "string" &&
    Object.hasOwn(operations, row.tool) &&
    (row.status === "ok" || row.status === "failed" || row.status === "attention") &&
    duration(row.ms) &&
    (row.count === undefined || (Number.isSafeInteger(row.count) && row.count >= 0))
  );
}

// Missing or invalid optional telemetry must never invalidate an accepted draft.
export function execution(headers: Headers, expected?: Execution["route"]): Execution | undefined {
  const raw = headers.get("X-Orchestrix-Workflow");
  if (!raw || raw.length > 4096) return;
  try {
    const row = JSON.parse(raw) as Execution;
    if (
      !row ||
      typeof row.correlation_id !== "string" ||
      !/^[\da-f]{8}-(?:[\da-f]{4}-){3}[\da-f]{12}$/i.test(row.correlation_id) ||
      !["question", "report", "brief", "blocker"].includes(row.route) ||
      (expected && row.route !== expected) ||
      row.provider !== (row.route === "report" ? "deterministic" : "offline_mock") ||
      !duration(row.ms) ||
      !Array.isArray(row.events) ||
      !row.events.length ||
      row.events.length > 20 ||
      !row.events.every((event) => stage(event) && event.ms <= row.ms)
    )
      return;
    return row;
  } catch {
    return;
  }
}
