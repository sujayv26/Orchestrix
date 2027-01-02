import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { expect, it, vi } from "vitest";
import { OrchestrixApplication } from "./app";
import { createQueryClient } from "./lib/queries";
import { Button, Input } from "./components/ui/controls";
import { Dialog } from "./components/ui/dialog";

function renderApplication(path = "/") {
  const client = createQueryClient();
  const mounted = render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <OrchestrixApplication />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return () => {
    mounted.unmount();
    client.clear();
  };
}

it("protects a direct workspace link and offers native sign-in", async () => {
  const fetcher = vi
    .fn()
    .mockResolvedValueOnce(new Response(null, { status: 401 }))
    .mockResolvedValueOnce(Response.json({ register: false, reset: false, google: true }));
  vi.stubGlobal("fetch", fetcher);
  const dispose = renderApplication("/workspaces/1eb5bdfb-5864-4d07-8f1d-dd75d9069671");
  expect(await screen.findByRole("button", { name: "Sign in" })).toBeEnabled();
  expect(await screen.findByRole("link", { name: "Continue with Google" })).toHaveAttribute(
    "href",
    "/api/v1/auth/google/start",
  );
  expect(screen.queryByRole("link", { name: /review app/i })).not.toBeInTheDocument();
  expect(document.querySelector('a[href^="/app"]')).toBeNull();
  expect(screen.getByRole("img", { name: "Orchestrix" })).toHaveAttribute("data-motion", "intro");
  expect(document.title).toBe("Sign in · Orchestrix");
  const logo = screen.getByRole("img", { name: "Orchestrix" });
  expect(logo.textContent?.trim()).toBe("Orchestrix");
  const reveal = screen.getByRole("checkbox", { name: "Show characters" });
  await userEvent.click(reveal);
  expect(screen.getByLabelText("Password")).toHaveAttribute("type", "text");
  await userEvent.click(reveal);
  expect(screen.getByLabelText("Password")).toHaveAttribute("type", "password");
  expect(fetcher).toHaveBeenCalledTimes(2);
  expect(fetcher.mock.calls[0]?.[0]).toBe("/api/v1/auth/me");
  expect(fetcher.mock.calls[1]?.[0]).toBe("/api/v1/auth/options");
  dispose();
});

it("offers a real retry when the session cannot be read", async () => {
  const fetcher = vi
    .fn()
    .mockRejectedValueOnce(new TypeError("Unavailable"))
    .mockResolvedValueOnce(new Response(null, { status: 401 }));
  vi.stubGlobal("fetch", fetcher);
  const dispose = renderApplication();
  expect(await screen.findByRole("alert")).toHaveTextContent("Cannot verify your session");
  await userEvent.click(screen.getByRole("button", { name: "Try again" }));
  expect(await screen.findByRole("link", { name: "Sign in" })).toBeVisible();
  expect(fetcher).toHaveBeenCalledTimes(2);
  dispose();
});

it("switches to the graphite theme and remembers only the selected appearance", async () => {
  localStorage.clear();
  vi.stubGlobal("fetch", vi.fn().mockResolvedValueOnce(new Response(null, { status: 401 })));
  const dispose = renderApplication();
  await screen.findByRole("link", { name: "Sign in" });
  const toggle = screen.getByRole("button", { name: "Switch to dark theme" });
  toggle.focus();
  await userEvent.keyboard("{Enter}");
  expect(document.documentElement).toHaveAttribute("data-theme", "graphite");
  expect(localStorage.getItem("orchestrix.appearance")).toBe("graphite");
  expect(screen.getByRole("button", { name: "Switch to light theme" })).toHaveFocus();
  dispose();
  localStorage.clear();
});

it("opens a named dialog, closes with Escape and returns keyboard focus", async () => {
  render(
    <Dialog
      trigger={<Button>Show context</Button>}
      title="Workspace context"
      description="Selected resource"
    >
      <label htmlFor="filter-test">Filter</label>
      <Input id="filter-test" />
    </Dialog>,
  );
  const trigger = screen.getByRole("button", { name: "Show context" });
  trigger.focus();
  await userEvent.keyboard("{Enter}");
  expect(screen.getByRole("dialog", { name: "Workspace context" })).toBeVisible();
  expect(screen.getByRole("textbox", { name: "Filter" })).toBeEnabled();
  await userEvent.keyboard("{Escape}");
  await waitFor(() => expect(trigger).toHaveFocus());
  expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
});
