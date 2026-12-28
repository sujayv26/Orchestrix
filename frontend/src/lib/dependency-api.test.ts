import { expect, it } from "vitest";
import { decodeTaskImpact } from "./dependency-api";
const project = "44ca05e3-286d-4a51-a437-41271e9e90fc";
const first = { id: "31c1089e-bf4c-4210-9ec7-194ee4d12f25", title: "Build", status: "blocked" };
const last = { id: "1eb5bdfb-5864-4d07-8f1d-dd75d9069671", title: "Verify", status: "todo" };
const affected = {
  ...last,
  dependency_distance: 1,
  dependency_path: [first, last],
  risk: "potential",
};
const response = {
  project_id: project,
  project_version: 3,
  starting_task: first,
  downstream_count: 1,
  potentially_at_risk_count: 1,
  affected_tasks: [affected],
  assumptions: [],
  schedule_assessment: { status: "not_assessed" },
};
it("rejects duplicate descendants and inconsistent potential counts", () => {
  expect(decodeTaskImpact(response, project).potential).toBe(1);
  expect(() =>
    decodeTaskImpact(
      {
        ...response,
        downstream_count: 2,
        potentially_at_risk_count: 2,
        affected_tasks: [affected, affected],
      },
      project,
    ),
  ).toThrow();
  expect(() => decodeTaskImpact({ ...response, potentially_at_risk_count: 0 }, project)).toThrow();
});
