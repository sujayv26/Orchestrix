import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowRight, LogOut } from "lucide-react";
import { useId, useState, type FormEvent } from "react";
import { Link, useNavigate, useSearchParams } from "react-router";
import { accountOptions, signIn, signOut, apiWrite, name, object, invalid } from "@/lib/api";
import { endSession, startSession } from "@/lib/queries";
import { useAction } from "@/lib/use-action";
import { Button, Input } from "./ui/controls";
import { Dialog } from "./ui/dialog";
import { ActionFeedback } from "./ui/state";

const oauthErrors: Record<string, string> = {
  account_conflict:
    "An account with this email already exists. Sign in with your password instead.",
  beta_full: "Sign-up is currently full.",
  cancelled: "Google sign-in was cancelled.",
  disabled: "Google sign-in is not enabled on this server.",
  failed: "Google sign-in could not be completed. Try again.",
  inactive: "This account is inactive.",
  invalid_state: "Your Google sign-in session expired. Try again.",
  registration_closed: "New account sign-up is closed. Use an invited account.",
  unverified_email:
    "We could not verify this email. Use a verified Google address or contact the workspace owner.",
};

export function GoogleEmailForm() {
  const action = useAction();
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const code = String(new FormData(event.currentTarget).get("code")).trim();
    void action.run(async () => {
      const path = await apiWrite(
        "/auth/google/confirm",
        "POST",
        (value) => {
          const target = name(object(value).path);
          if (
            target !== "/" &&
            !/^\/(workspaces\/[a-f0-9-]{36}\/settings)?\?reauth=verified$/.test(target)
          )
            return invalid();
          return target;
        },
        { code },
      );
      window.location.replace(path);
    });
  }
  return (
    <section className="surface workflow-panel sign-in-panel">
      <h1>Confirm your email</h1>
      <p>
        Google does not manage this mailbox. Enter the code sent to your email in this browser
        within ten minutes of starting sign-in.
      </p>
      <form className="workflow-form" onSubmit={submit}>
        <label>
          Email code
          <Input name="code" autoComplete="one-time-code" required minLength={43} maxLength={43} />
        </label>
        <Button type="submit" disabled={action.pending || Boolean(action.error)}>
          Confirm email
        </Button>
        {action.error && (
          <p role="alert">Verification failed. Start again to request a new code.</p>
        )}
      </form>
      <Link className="text-action" to="/?access=signin">
        Return to sign-in
      </Link>
    </section>
  );
}

export function SignInForm({ expired }: { expired: boolean }) {
  const client = useQueryClient();
  const action = useAction();
  const base = useId();
  const [visible, setVisible] = useState(false);
  const [search] = useSearchParams();
  const options = useQuery({
    queryKey: ["access-options"],
    queryFn: ({ signal }) => accountOptions(signal),
    retry: false,
  });
  const oauthError = search.get("oauth_error");
  const oauthMessage = oauthError ? (oauthErrors[oauthError] ?? oauthErrors.failed) : null;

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
      {oauthMessage && <p role="alert">{oauthMessage}</p>}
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
      {options.data?.google && (
        <div className="workflow-actions">
          <Button asChild variant="secondary">
            <a href="/api/v1/auth/google/start">Continue with Google</a>
          </Button>
        </div>
      )}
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
