import { expect, it } from "vitest";
import { decodeAnswer, decodeReport } from "./intelligence-api";

const project = "526710a1-8d10-4d31-ad25-691655e279a1";
const common = {
  project_id: project,
  project_version: 8,
  as_of: "2026-01-01T00:00:00Z",
  impacts: [],
  activity: null,
  evidence: [],
  schedule: "not_assessed",
};
const question = "What depends on Authentication?";
const answer = {
  ...common,
  interpretation: "offline_mock",
  question,
  kind: "impact",
  outcome: "answered",
  explanation: "No dependencies",
  tasks: [],
  downstream_count: 0,
};

it("checks scope and input identity before rendering an offline answer", () => {
  expect(decodeAnswer({ data: answer }, project, question).version).toBe(8);
  for (const change of [
    { project_id: "other" },
    { question: "old" },
    { interpretation: "live" },
    {
      evidence: [
        {
          project_id: project,
          source_type: "manual_note",
          excerpt_start: 0,
          excerpt_end: 2,
          excerpt: "x",
          document_id: project,
          document_version_id: project,
          version: 1,
          document_title: "Note",
        },
      ],
    },
  ]) {
    expect(() => decodeAnswer({ data: { ...answer, ...change } }, project, question)).toThrow();
  }
});
it("keeps hidden activity and proposals separate from confirmed zero counts", () => {
  const data = {
    ...common,
    week_start: common.as_of,
    issues: null,
    notes: 0,
    in_review: null,
    blockers: [],
    downstream_count: 0,
    potential_count: 0,
    statuses: { todo: 4, blocked: 0, in_progress: 0, completed: 0, cancelled: 0 },
  };
  expect(decodeReport({ data }, project)).toMatchObject({
    activity: null,
    reviews: null,
    notes: 0,
    issues: null,
  });
  expect(() => decodeReport({ data: { ...data, potential_count: 1 } }, project)).toThrow();
});
