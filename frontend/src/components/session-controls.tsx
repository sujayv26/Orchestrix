import { useQueryClient } from "@tanstack/react-query";
import { ArrowRight, LogOut } from "lucide-react";
import { useId, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router";
import { signIn, signOut } from "@/lib/api";
import { endSession, startSession } from "@/lib/queries";
import { useAction } from "@/lib/use-action";
import { Button, Input } from "./ui/controls";
import { Dialog } from "./ui/dialog";
import { ActionFeedback } from "./ui/state";

export function SignInForm({ expired }: { expired: boolean }) {
  const client = useQueryClient();
  const action = useAction();
  const base = useId();
  const [visible, setVisible] = useState(false);

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const password = event.currentTarget.elements.namedItem("password") as HTMLInputElement;
    void action.run(async () => {
      try {
        const actor = await signIn(String(data.get("email")).trim(), String(data.get("password")));
        startSession(client, actor);
      } finally {
        password.value = "";
        setVisible(false);
      }
    });
  }

  return (
    <section className="surface workflow-panel sign-in-panel" aria-labelledby={base + "-title"}>
      <div className="section-label">Workspace access</div>
      <h1 id={base + "-title"}>{expired ? "Your session expired" : "Welcome back"}</h1>
      <p className="workflow-muted">Sign in to explore dependencies and review changes.</p>
      {expired && <p role="status">Sign in again to return to this page.</p>}
      <form className="workflow-form" onSubmit={submit}>
        <label htmlFor={base + "-email"}>Email</label>
        <Input
          id={base + "-email"}
          name="email"
          type="email"
          autoComplete="username"
          required
          maxLength={254}
          readOnly={action.pending}
        />
        <label htmlFor={base + "-password"}>Password</label>
        <Input
          id={base + "-password"}
          name="password"
          type={visible ? "text" : "password"}
          autoComplete="current-password"
          required
          maxLength={128}
          readOnly={action.pending}
        />
        <label className="password-option">
          <input
            type="checkbox"
            checked={visible}
            disabled={action.pending}
            onChange={(e) => setVisible(e.target.checked)}
          />
          Show characters
        </label>
        <ActionFeedback error={action.error} />
        <div className="workflow-actions">
          <Button type="submit" disabled={action.pending}>
            {action.pending ? "Signing in…" : "Sign in"} <ArrowRight size={16} aria-hidden="true" />
          </Button>
        </div>
      </form>
      <Link className="text-action" to="/?access=reset">
        Forgot password?
      </Link>
      {!expired && (
        <Link className="text-action" to="/?access=create">
          Create account
        </Link>
      )}
      {!expired && (
        <Link className="text-action" to="/">
          About Orchestrix
        </Link>
      )}
      {expired && (
        <Link className="text-action" to="/">
          Return to workspaces
        </Link>
      )}
    </section>
  );
}

export function SignOutControl({ actorId }: { actorId: string }) {
  const client = useQueryClient();
  const navigate = useNavigate();
  const action = useAction(actorId);

  function submit() {
    void action.run(async () => {
      await signOut();
      endSession(client, false);
      void navigate("/?access=signin", { replace: true });
    });
  }

  return (
    <Dialog
      title="Sign out"
      description="End this browser session."
      trigger={
        <Button variant="secondary">
          Sign out
          <LogOut size={17} aria-hidden="true" />
        </Button>
      }
    >
      <div className="workflow-stack">
        <ActionFeedback error={action.error} />
        <div className="workflow-actions">
          <Button disabled={action.pending} onClick={submit}>
            {action.pending ? "Signing out…" : "Confirm sign out"}
          </Button>
        </div>
      </div>
    </Dialog>
  );
}
