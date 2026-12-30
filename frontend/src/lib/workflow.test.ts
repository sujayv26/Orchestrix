import { expect, it } from "vitest";
import { execution } from "./workflow";

const trace = {
  correlation_id: "1b50b4dc-3eab-4974-9e38-c08f00a26420",
  route: "brief",
  provider: "offline_mock",
  ms: 15,
  events: [
    { tool: "planner", ms: 2, status: "failed" },
    { tool: "recover", ms: 0.01, status: "attention" },
  ],
};
const headers = (value: unknown) => new Headers({ "X-Orchestrix-Workflow": JSON.stringify(value) });

it("preserves measured failed steps and rejects mismatched workflow metadata", () => {
  expect(execution(headers(trace), "brief")).toEqual(trace);
  expect(execution(headers(trace), "blocker")).toBeUndefined();
  expect(execution(headers({ ...trace, provider: "deterministic" }))).toBeUndefined();
});
it("ignores missing, malformed, unbounded or non-allowlisted telemetry", () => {
  expect(execution(new Headers())).toBeUndefined();
  expect(execution(new Headers({ "X-Orchestrix-Workflow": "{" }))).toBeUndefined();
  for (const events of [
    [],
    Array(21).fill(trace.events[0]),
    [{ ...trace.events[0], ms: -1 }],
    [{ ...trace.events[0], tool: "approve" }],
    [{ ...trace.events[0], tool: "constructor" }],
  ]) {
    expect(execution(headers({ ...trace, events }))).toBeUndefined();
  }
});
