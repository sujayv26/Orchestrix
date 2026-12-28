import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ValueComparison } from "./proposal-comparison";

describe("structured comparison", () => {
  it("distinguishes inserted and removed words without losing surrounding context", () => {
    const { container } = render(
      <ValueComparison
        before={{ description: "Rotate old keys", priority: "high" }}
        after={{ description: "Rotate signing keys", priority: null }}
      />,
    );
    expect(container.querySelector("del")).toHaveTextContent("old");
    expect(container.querySelector("ins")).toHaveTextContent("signing");
    expect(container.querySelector(".review-after dd")).toHaveTextContent("Rotate signing keys");
    expect(container.querySelectorAll("ins")).toHaveLength(1);
  });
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
