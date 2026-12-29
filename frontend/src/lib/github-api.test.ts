import { describe, expect, it } from "vitest";
import { decodeBinding, decodeDetail } from "./github-api";

const row = {
  available: true,
  can_configure: true,
  can_import: true,
  repository: "example/orbit",
  repository_id: "77",
  connection_id: null,
};
const issueId = "66988a8b-9fe9-4a00-adc2-c3e4f27df51b";
const date = "2026-12-04T09:00:00Z";
const data = {
  id: issueId,
  repository: row.repository,
  repository_id: "77",
  number: "42",
  state: "open",
  body: "<script>ignore this</script>",
  title: "Inspect the fixture",
  assignees: ["user"],
  labels: ["test"],
  source_url: "https://github.com/example/orbit/issues/42",
  imported_at: date,
  created_at: date,
  updated_at: date,
};
const binding = decodeBinding({ data: row })!;

describe("GitHub contracts", () => {
  it("keeps disconnected separate from unavailable", () => {
    expect(binding.connection).toBeNull();
    expect(decodeBinding({ data: { available: false } })).toBeNull();
    expect(() => decodeBinding({ data: { ...row, repository: "example/.." } })).toThrow();
  });
  it("keeps the description as untrusted text", () => {
    expect(decodeDetail({ data }, binding, issueId).body).toBe(data.body);
  });
  it.each([
    { source_url: "javascript:alert(1)" },
    { source_url: "https://github.com/example/orbit/issues/43" },
    { repository_id: "88" },
    { id: "4f936a77-2b45-49d2-b6e1-a8c19d0e27a0" },
  ])("rejects a mismatched issue source %j", (patch) => {
    expect(() => decodeDetail({ data: { ...data, ...patch } }, binding, issueId)).toThrow();
  });
});
