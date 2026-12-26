import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ValueComparison } from "./proposal-comparison";

describe("structured comparison", () => {
  it("shows a clear and only the fields that changed", () => {
    render(
      <ValueComparison
        before={{ title: "Gateway", status: "todo", description: "Old instruction" }}
        after={{ title: "Gateway", status: "blocked", description: null }}
      />,
    );
    expect(screen.queryByText("Gateway")).not.toBeInTheDocument();
    const before = screen.getByRole("heading", { name: "Before" }).parentElement!;
    const after = screen.getByRole("heading", { name: "Proposed" }).parentElement!;
    expect(within(before).getByText("Old instruction")).toBeVisible();
    expect(within(after).getByText("Blocked")).toBeVisible();
    expect(within(after).getByText("—")).toBeVisible();
  });

  it("represents an absent side and resolves proposed prerequisite labels", () => {
    render(
      <ValueComparison
        before={null}
        after={{ prerequisite_task_id: "temp:a", dependent_task_id: "task-b" }}
        labels={
          new Map([
            ["temp:a", "Gateway"],
            ["task-b", "Canary"],
          ])
        }
      />,
    );
    expect(screen.getByText("None")).toBeVisible();
    expect(screen.getByText("Gateway")).toBeVisible();
    expect(screen.getByText("Canary")).toBeVisible();
  });
});
