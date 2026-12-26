import { describe, expect, it } from "vitest";
import { auditDate } from "./audit-api";

describe("project audit date boundaries", () => {
  it("includes the entire UTC date down to PostgreSQL microseconds", () => {
    expect(auditDate("2026-12-26")).toBe("2026-12-26T00:00:00.000Z");
    expect(auditDate("2026-12-26", true)).toBe("2026-12-26T23:59:59.999999Z");
  });
  it("rejects normalized and malformed date strings", () => {
    expect(auditDate("2026-02-29")).toBe("");
    expect(auditDate("2024-02-29")).not.toBe("");
    expect(auditDate("2026-1-01")).toBe("");
  });
});
