import { useInbox } from "@/lib/use-inbox";
import { Invite, Closure } from "./beta";
import { useInfiniteQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, Users } from "lucide-react";
import { useId, useRef, useState, type FormEvent } from "react";
import { useNavigate } from "react-router";
import {
  changeMember,
  isResourceId,
  saveWorkspace,
  type Member,
  type MembershipChange,
  type Role,
  type Workspace,
} from "@/lib/api";
import { membersOptions, workspaceOptions, workspacesOptions } from "@/lib/queries";
import { workspacePath } from "@/lib/routes";
import { useAction } from "@/lib/use-action";
import { Button, Input } from "./ui/controls";
import { Dialog } from "./ui/dialog";
import { ActionFeedback, LoadingState, Status } from "./ui/state";

export function CreateWorkspace({ actorId }: { actorId: string }) {
  const navigate = useNavigate();
  return (
    <Dialog
      title="New workspace"
      description="Start a personal workspace. Only you have access until you add members. Next, create your first project."
      trigger={
        <Button>
          <Plus size={16} aria-hidden="true" /> New workspace
        </Button>
      }
    >
      <WorkspaceForm actorId={actorId} onCreate={(id) => void navigate(workspacePath(id))} />
    </Dialog>
  );
}

function WorkspaceForm({
  actorId,
  workspace,
  onCreate,
}: {
  actorId: string;
  workspace?: Workspace;
  onCreate?: (id: string) => void;
}) {
  const client = useQueryClient();
  const action = useAction(actorId, workspace?.id);
  const [validation, setValidation] = useState("");
  const base = useId();

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const name = String(data.get("name")).trim();
    if (!name) {
      setValidation("Enter a workspace name.");
      return;
    }
    setValidation("");
    const description = String(data.get("description")).trim() || null;
    void action.run(async () => {
      const saved = await saveWorkspace({ name, description }, workspace?.id);
      await Promise.all([
        client.invalidateQueries({ queryKey: workspacesOptions(actorId).queryKey }),
        client.invalidateQueries({
          queryKey: workspaceOptions(actorId, saved.id).queryKey,
          exact: true,
        }),
      ]);
      onCreate?.(saved.id);
    }, "Workspace settings saved.");
  }

  return (
    <form className="workflow-form" onSubmit={submit}>
      <label htmlFor={base + "-name"}>Workspace name</label>
      <Input
        id={base + "-name"}
        name="name"
        required
        maxLength={150}
        defaultValue={workspace?.name}
        readOnly={action.pending}
      />
      <label htmlFor={base + "-description"}>Description</label>
      <textarea
        className="input"
        id={base + "-description"}
        name="description"
        rows={3}
        maxLength={2000}
        defaultValue={workspace?.description ?? ""}
        readOnly={action.pending}
      />
      <ActionFeedback
        error={validation || action.error}
        success={validation ? "" : action.success}
      />
      <div className="workflow-actions">
        <Button type="submit" disabled={action.pending}>
          {action.pending ? "Saving…" : workspace ? "Save settings" : "Create workspace"}
        </Button>
      </div>
    </form>
  );
}

const roles: Role[] = ["manager", "contributor", "viewer"];

function RoleSelect({
  id,
  value,
  onChange,
  disabled,
}: {
  id: string;
  value: Role;
  onChange: (role: Role) => void;
  disabled: boolean;
}) {
  return (
    <select
      className="input"
      id={id}
      value={value}
      onChange={(event) => onChange(event.target.value as Role)}
      disabled={disabled}
    >
      {roles.map((role) => (
        <option value={role} key={role}>
          {role[0]?.toUpperCase()}
          {role.slice(1)}
        </option>
      ))}
    </select>
  );
}

export function WorkspaceSettings({
  actorId,
  workspace,
}: {
  actorId: string;
  workspace: Workspace;
}) {
  const inbox = useInbox(actorId);
  const members = useInfiniteQuery(membersOptions(actorId, workspace.id));
  const memberHeading = useRef<HTMLHeadingElement>(null);
  const [removed, setRemoved] = useState("");
  const list = members.data?.pages.flatMap((page) => page.items) ?? [];

  return (
    <div className="workflow-stack">
      <section className="surface workflow-panel">
        <h2>General</h2>
        <WorkspaceForm actorId={actorId} workspace={workspace} />
        {inbox.data && <Closure actor={actorId} space={workspace.id} />}
      </section>
      <section className="surface directory" aria-labelledby="members-title">
        <div className="directory-heading">
          <h2 id="members-title" ref={memberHeading} tabIndex={-1}>
            Members
          </h2>
          {inbox.data ? (
            <Invite actor={actorId} space={workspace.id} />
          ) : inbox.data === null ? (
            <MembershipDrawer actorId={actorId} workspaceId={workspace.id} />
          ) : null}
        </div>
        {removed && (
          <div className="directory-footer">
            <ActionFeedback success={removed} />
          </div>
        )}
        {members.isPending ? (
          <LoadingState label="Loading members…" />
        ) : members.isError && !members.isFetchNextPageError ? (
          <div className="directory-footer">
            <p role="alert">Could not load workspace members.</p>
            <Button variant="secondary" onClick={() => void members.refetch()}>
              Try again
            </Button>
          </div>
        ) : list.length ? (
          <ul className="directory-list member-list">
            {list.map((member) => (
              <li key={member.userId}>
                <div className="directory-icon">
                  <Users size={17} aria-hidden="true" />
                </div>
                <div className="member-identity">
                  <strong>
                    {member.fullName}
                    {member.userId === actorId ? " (you)" : ""}
                  </strong>
                  <div className="member-status">
                    <Status>
                      <span className="capitalize">{member.role}</span>
                    </Status>
                    {member.isAdmin && <Status tone="pending">Administrator</Status>}
                    {!member.isActive && <Status tone="attention">Inactive account</Status>}
                  </div>
                </div>
                <MembershipDrawer
                  actorId={actorId}
                  workspaceId={workspace.id}
                  member={member}
                  onRemove={() => {
                    setRemoved(`${member.fullName} was removed from the workspace.`);
                    requestAnimationFrame(() => memberHeading.current?.focus());
                  }}
                />
              </li>
            ))}
          </ul>
        ) : (
          <p className="directory-footer">No members to display.</p>
        )}
        {members.hasNextPage && (
          <div className="directory-footer">
            {members.isFetchNextPageError && <p role="alert">Unable to load the next page.</p>}
            <Button
              variant="secondary"
              disabled={members.isFetchingNextPage}
              onClick={() => void members.fetchNextPage()}
            >
              {members.isFetchingNextPage ? "Loading…" : "Load more members"}
            </Button>
          </div>
        )}
      </section>
    </div>
  );
}

function MembershipDrawer({
  actorId,
  workspaceId,
  member,
  onRemove,
}: {
  actorId: string;
  workspaceId: string;
  member?: Member;
  onRemove?: () => void;
}) {
  return (
    <Dialog
      placement="right"
      title={member ? member.fullName : "Add member"}
      description={
        member
          ? "Manage this member’s role and workspace access."
          : "Add an existing Orchestrix user by their account ID."
      }
      trigger={
        member ? (
          <Button variant="secondary" aria-label={`Manage ${member.fullName}`}>
            Manage
          </Button>
        ) : (
          <Button variant="secondary">
            <Plus size={16} aria-hidden="true" /> Add member
          </Button>
        )
      }
    >
      <MembershipForm
        actorId={actorId}
        workspaceId={workspaceId}
        member={member}
        onRemove={onRemove}
      />
    </Dialog>
  );
}

function MembershipForm({
  actorId,
  workspaceId,
  member,
  onRemove,
}: {
  actorId: string;
  workspaceId: string;
  member?: Member;
  onRemove?: () => void;
}) {
  const client = useQueryClient();
  const action = useAction(actorId, workspaceId);
  const [role, setRole] = useState<Role>(member?.role ?? "viewer");
  const [userId, setUserId] = useState("");
  const [validation, setValidation] = useState("");
  const [confirmRemoval, setConfirmRemoval] = useState(false);
  const base = useId();

  function change(update: MembershipChange, message: string) {
    setValidation("");
    void action.run(async () => {
      await changeMember(workspaceId, update);
      if (member?.userId === actorId) {
        await client.invalidateQueries({
          queryKey: workspaceOptions(actorId, workspaceId).queryKey,
          exact: true,
        });
        void client.invalidateQueries({ queryKey: workspacesOptions(actorId).queryKey });
      }
      await client.invalidateQueries({ queryKey: membersOptions(actorId, workspaceId).queryKey });
      if (update.action === "remove") onRemove?.();
      if (!member) setUserId("");
    }, message);
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const targetId = member?.userId ?? userId.trim();
    if (!isResourceId(targetId)) {
      setValidation("Enter a valid account ID (UUID).");
      return;
    }
    change(
      { action: member ? "role" : "add", userId: targetId, role },
      member ? "Member role saved." : "Member added.",
    );
  }

  return (
    <div className="workflow-stack">
      <form className="workflow-form" onSubmit={submit}>
        {!member && (
          <>
            <label htmlFor={base + "-account"}>Account ID</label>
            <Input
              id={base + "-account"}
              value={userId}
              onChange={(event) => setUserId(event.target.value)}
              required
              readOnly={action.pending}
              autoComplete="off"
            />
          </>
        )}
        <label htmlFor={base + "-role"}>Workspace role</label>
        <RoleSelect
          id={base + "-role"}
          value={role}
          onChange={setRole}
          disabled={action.pending || member?.isActive === false}
        />
        <div className="workflow-actions">
          <Button
            type="submit"
            disabled={action.pending || member?.role === role || member?.isActive === false}
          >
            {member ? "Save role" : "Add member"}
          </Button>
        </div>
      </form>
      {member && (
        <>
          {(member.isAdmin || (member.role === "manager" && member.isActive)) && (
            <Button
              variant="secondary"
              disabled={action.pending}
              onClick={() =>
                change(
                  { action: member.isAdmin ? "revoke" : "grant", userId: member.userId },
                  "Administrator access updated.",
                )
              }
            >
              {member.isAdmin ? "Revoke administrator access" : "Grant administrator access"}
            </Button>
          )}
          {confirmRemoval ? (
            <div className="workflow-stack">
              <p>Remove {member.fullName} from this workspace?</p>
              <div className="workflow-actions">
                <Button
                  disabled={action.pending}
                  onClick={() =>
                    change({ action: "remove", userId: member.userId }, "Membership removed.")
                  }
                >
                  Confirm removal
                </Button>
                <Button
                  variant="secondary"
                  disabled={action.pending}
                  onClick={() => setConfirmRemoval(false)}
                >
                  Cancel
                </Button>
              </div>
            </div>
          ) : (
            <Button
              variant="secondary"
              disabled={action.pending}
              onClick={() => setConfirmRemoval(true)}
            >
              Remove member
            </Button>
          )}
        </>
      )}
      {action.pending && <p role="status">Saving membership…</p>}
      <ActionFeedback
        error={validation || action.error}
        success={validation ? "" : action.success}
      />
    </div>
  );
}
