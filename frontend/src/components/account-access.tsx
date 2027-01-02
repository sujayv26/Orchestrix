import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link } from "react-router";
import { accountOptions, requestCode, finishAccount } from "@/lib/api";
import { useAction } from "@/lib/use-action";
import { Button, Input } from "./ui/controls";
import { ActionFeedback, LoadingState } from "./ui/state";

export default function AccountAccess({ reset }: { reset: boolean }) {
  const options = useQuery({
    queryKey: ["access-options"],
    queryFn: ({ signal }) => accountOptions(signal),
  });
  const [email, setEmail] = useState("");
  const [step, setStep] = useState<"request" | "verify" | "done">("request");
  const action = useAction();
  const purpose = reset ? "reset" : "register";
  const heading = reset ? "Reset password" : "Create account";
  const verifying = step === "verify";
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const values = new FormData(form);
    void action.run(async () => {
      if (!verifying) {
        await requestCode(email.trim(), purpose);
        setStep("verify");
        return;
      }
      const password = String(values.get("password"));
      const code = String(values.get("code")).trim();
      const fullName = reset ? undefined : String(values.get("full_name")).trim();
      await finishAccount(email.trim(), code, password, fullName);
      form.reset();
      setEmail("");
      setStep("done");
    });
  }
  if (options.isPending) return <LoadingState label="Checking account access..." />;
  return (
    <section className="surface workflow-panel sign-in-panel">
      <div className="section-label">Workspace access</div>
      <h1>{heading}</h1>
      {options.data?.google && (
        <div className="workflow-stack">
          {reset && (
            <p>
              Signed up with Google? Use{" "}
              <a
                className="text-action"
                href="https://accounts.google.com/signin/recovery"
                rel="noreferrer"
              >
                Google account recovery
              </a>
              , then sign in again with the same Google account.
            </p>
          )}
          <Button asChild variant="secondary">
            <a href="/api/v1/auth/google/start">Continue with Google</a>
          </Button>
        </div>
      )}
      {options.isError ? (
        <>
          <p role="alert">Could not check account access.</p>
          <Button disabled={options.isFetching} onClick={() => void options.refetch()}>
            Try again
          </Button>
        </>
      ) : !options.data[purpose] ? (
        <p>
          {options.data.google
            ? reset
              ? "Email and password recovery is unavailable."
              : "Email and password registration is closed."
            : reset
              ? "Password recovery is unavailable here. Ask the owner for help with private demo access."
              : "Registration is closed. You can explore the product tour without an account."}
        </p>
      ) : step === "done" ? (
        <p role="status">
          {reset
            ? "Your password has changed. Sign in again on each device."
            : "Email confirmed. Sign in to open your workspace. If you already had an account, use your existing password."}
        </p>
      ) : (
        <form className="workflow-form" onSubmit={submit} key={step}>
          <p role="status" className="workflow-muted">
            {verifying
              ? "Paste the latest code from your email. Each code expires after 15 minutes."
              : reset
                ? "If this address belongs to an eligible account, we will send a recovery code."
                : "Verify your email first. You will choose a password after receiving the code."}
          </p>
          <label htmlFor="account-email">Email</label>
          <Input
            id="account-email"
            name="email"
            value={email}
            type="email"
            maxLength={254}
            autoComplete="username"
            required
            readOnly={action.pending}
            onChange={(event) => setEmail(event.target.value)}
          />
          {verifying && (
            <>
              <label htmlFor="account-code">Email code</label>
              <Input
                id="account-code"
                name="code"
                type="password"
                autoComplete="one-time-code"
                minLength={43}
                maxLength={43}
                required
                readOnly={action.pending}
              />
              {!reset && (
                <>
                  <label htmlFor="account-name">Full name</label>
                  <Input
                    id="account-name"
                    name="full_name"
                    autoComplete="name"
                    required
                    maxLength={150}
                    readOnly={action.pending}
                  />
                </>
              )}
              <label htmlFor="account-password">New password</label>
              <Input
                id="account-password"
                name="password"
                autoComplete="new-password"
                type="password"
                required
                minLength={15}
                maxLength={128}
                aria-describedby="password-policy"
                readOnly={action.pending}
              />
              <p id="password-policy" className="workflow-muted">
                Use 15 to 128 characters. Choose a unique passphrase.
              </p>
            </>
          )}
          <ActionFeedback error={action.error} />
          <Button type="submit" disabled={action.pending}>
            {action.pending ? "Working..." : verifying ? heading : "Send email code"}
          </Button>
          <Button
            variant="ghost"
            disabled={action.pending}
            onClick={() => {
              void action.run(async () => setStep(verifying ? "request" : "verify"));
            }}
          >
            {verifying ? "Request another code" : "I have a code"}
          </Button>
        </form>
      )}
      <Link className="text-action" to="/?access=signin">
        Sign in
      </Link>
      <Link className="text-action" to="/">
        Explore Orchestrix
      </Link>
    </section>
  );
}
