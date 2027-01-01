import { Analytics } from "./analytics";
import { useInbox } from "@/lib/use-inbox";
import { apiWrite, id, decodeEmpty } from "@/lib/api";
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
  const label = space ? "Delete workspace" : "Delete account";
  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const data = new FormData(e.currentTarget);
    void action.run(async () => {
      await apiWrite(space ? "/beta/spaces/" + id(space) : "/beta/account", "DELETE", decodeEmpty, {
        password: data.get("password"),
      });
      window.location.replace("/");
    });
  }
  return (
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
        <label>
          Current password
          <Input name="password" type="password" autoComplete="current-password" required />
        </label>
        <label>
          <input type="checkbox" required /> I understand this cannot be undone in the app.
        </label>
        <ActionFeedback error={action.error} />
        <Button type="submit" disabled={action.pending}>
          Confirm deletion
        </Button>
      </form>
    </Dialog>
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
      <details>
        <summary>Account and privacy</summary>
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
