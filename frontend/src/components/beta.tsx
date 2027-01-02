import { Analytics } from "./analytics";
import { useInbox } from "@/lib/use-inbox";
import { apiWrite, id, decodeEmpty, object, name, invalid } from "@/lib/api";
import { type FormEvent } from "react";
import { useAction } from "@/lib/use-action";
import { Button, Input } from "./ui/controls";
import { Dialog } from "./ui/dialog";
import { ActionFeedback } from "./ui/state";

export function Invite({ actor, space }: { actor: string; space: string }) {
  const action = useAction(actor, space);
  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    const cancel = (e.nativeEvent as SubmitEvent).submitter?.getAttribute("value") === "cancel";
    void action.run(
      () =>
        apiWrite(
          "/beta/spaces/" + id(space) + (cancel ? "/cancel" : "/invite"),
          "POST",
          decodeEmpty,
          { email: form.get("email"), role: form.get("role") },
        ),
      cancel
        ? "Any pending invitation was cancelled."
        : "Invitation saved. Ask your teammate to sign in and open Workspaces.",
    );
  }
  return (
    <Dialog
      title="Invite a teammate"
      description="Invitations appear in Orchestrix for seven days. Share the app address privately. No invitation email is sent."
      trigger={<Button>Invite teammate</Button>}
    >
      <form className="workflow-form" onSubmit={submit}>
        <label>
          Teammate email
          <Input type="email" name="email" required maxLength={254} />
        </label>
        <label>
          Workspace role
          <select className="input" name="role">
            <option value="viewer">Viewer</option>
            <option value="contributor">Contributor</option>
            <option value="manager">Manager</option>
          </select>
        </label>
        <ActionFeedback error={action.error} success={action.success} />
        <Button type="submit" disabled={action.pending}>
          Save invitation
        </Button>
        <Button type="submit" value="cancel" variant="secondary" disabled={action.pending}>
          Cancel invitation for this email
        </Button>
      </form>
    </Dialog>
  );
}

export function Closure({ actor, space }: { actor: string; space?: string }) {
  const action = useAction(actor, space);
  const inbox = useInbox(actor);
  const google = inbox.data?.google;
  const verified = inbox.data?.confirmed === (space ?? "account");
  const reauthFailed = new URLSearchParams(window.location.search).get("reauth") === "failed";
  function verify() {
    void action.run(async () => {
      const url = await apiWrite(
        "/auth/google/reauth",
        "POST",
        (value) => {
          const result = new URL(name(object(value).url));
          if (
            result.origin !== "https://accounts.google.com" ||
            result.pathname !== "/o/oauth2/v2/auth"
          )
            return invalid();
          return result.href;
        },
        { space },
      );
      window.location.assign(url);
    });
  }
  const label = space ? "Delete workspace" : "Delete account";
  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const data = new FormData(e.currentTarget);
    void action.run(async () => {
      await apiWrite(
        space ? "/beta/spaces/" + id(space) : "/beta/account",
        "DELETE",
        decodeEmpty,
        google ? { google: true } : { password: data.get("password") },
      );
      window.location.replace("/");
    });
  }
  return (
    <>
      {google && reauthFailed && (
        <p role="alert">
          Google could not confirm your identity. Verify again with the same account.
        </p>
      )}
      {google && verified && (
        <p role="status">Google verified. Open {label} to confirm within three minutes.</p>
      )}
      <Dialog
        title={label}
        description={
          space
            ? "Everyone loses access immediately. Project content and audit history remain archived."
            : "This removes your sign-in identity and memberships. Assign another administrator or close any workspace where you are the only admin. Shared contributions and audit history remain."
        }
        trigger={<Button variant="secondary">{label}</Button>}
      >
        <form onSubmit={submit} className="workflow-form">
          {google ? (
            <>
              <p>
                {verified
                  ? "Identity verified. Confirm within three minutes or verify again."
                  : "Verify your Google account, then return here to confirm deletion."}
              </p>
              <Button type="button" variant="secondary" onClick={verify} disabled={action.pending}>
                {verified ? "Verify again" : "Verify with Google"}
              </Button>
            </>
          ) : (
            <label>
              Current password
              <Input name="password" type="password" autoComplete="current-password" required />
            </label>
          )}
          <label>
            <input type="checkbox" required /> I understand this cannot be undone in the app.
          </label>
          <ActionFeedback error={action.error} />
          <Button type="submit" disabled={action.pending || (google && !verified)}>
            Confirm deletion
          </Button>
        </form>
      </Dialog>
    </>
  );
}

export function Inbox({ actor }: { actor: string }) {
  const inbox = useInbox(actor);
  const action = useAction(actor);
  if (inbox.isError)
    return (
      <p role="alert">
        Invitations unavailable. <button onClick={() => void inbox.refetch()}>Retry</button>
      </p>
    );
  if (!inbox.data) return null;
  return (
    <section className="surface workflow-panel">
      {inbox.data.platform && <Analytics actor={actor} />}
      {inbox.data.invites.map((i) => (
        <div className="directory-heading" key={i.id}>
          <strong>
            {i.name} &middot; {i.role}
          </strong>
          <Button
            disabled={action.pending}
            onClick={() =>
              void action.run(async () => {
                await apiWrite("/beta/join/" + i.id, "POST", decodeEmpty, {});
                window.location.reload();
              })
            }
          >
            Accept invitation
          </Button>
        </div>
      ))}
      <ActionFeedback error={action.error} />
      <details open={new URLSearchParams(window.location.search).has("reauth") || undefined}>
        <summary>Account and privacy</summary>
        {inbox.data.google && (
          <p>
            Use{" "}
            <a
              className="text-action"
              href="https://accounts.google.com/signin/recovery"
              rel="noreferrer"
            >
              Google account recovery
            </a>{" "}
            if you lose access. This account has no Orchestrix password.
          </p>
        )}
        <p>
          Verified email, membership, project history and product activity are stored. Workspace
          administrators manage access. Platform administrators see aggregated usage. Deleting your
          account removes sign-in details, not shared project history.
        </p>
        <Closure actor={actor} />
      </details>
    </section>
  );
}
