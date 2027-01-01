import { expect, it } from "vitest";
import { clearOtherScopes, createQueryClient, sessionKey } from "./queries";

it("drops scoped cache entries on account loss and workspace changes", () => {
  const queryClient = createQueryClient();
  const entries = [
    sessionKey,
    ["authorized", "one", "workspaces"],
    ["authorized", "one", "workspace", "old", "projects"],
    ["authorized", "one", "workspace", "current"],
    ["authorized", "two", "workspaces"],
    ["authorized", "one", "workspace", "old", "measurement", "7"],
    ["authorized", "one", "beta-inbox"],
    ["authorized", "one", "measurement", "30"],
  ] as const;
  for (const key of entries) queryClient.setQueryData(key, "sentinel");

  clearOtherScopes(queryClient, "one", "current");
  expect(queryClient.getQueryData(entries[2])).toBeUndefined();
  expect(queryClient.getQueryData(entries[4])).toBeUndefined();
  expect(queryClient.getQueryData(entries[5])).toBeUndefined();
  expect(queryClient.getQueryData(entries[3])).toBe("sentinel");

  clearOtherScopes(queryClient, null, null);
  expect(queryClient.getQueryData(entries[1])).toBeUndefined();
  expect(queryClient.getQueryData(entries[6])).toBeUndefined();
  expect(queryClient.getQueryData(entries[7])).toBeUndefined();
  expect(queryClient.getQueryData(entries[3])).toBeUndefined();
  expect(queryClient.getQueryData(sessionKey)).toBe("sentinel");
  queryClient.clear();
});
