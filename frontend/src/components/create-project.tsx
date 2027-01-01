import { useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router";
import { createProject } from "@/lib/api";
import { projectsOptions } from "@/lib/queries";
import { projectPath } from "@/lib/routes";
import { useAction } from "@/lib/use-action";
import { Button, Input } from "./ui/controls";
import { Dialog } from "./ui/dialog";
import { ActionFeedback } from "./ui/state";

export default function CreateProject({
  actorId,
  workspaceId,
}: {
  actorId: string;
  workspaceId: string;
}) {
  const client = useQueryClient();
  const navigate = useNavigate();
  const action = useAction(actorId, workspaceId);
  const [sample, setSample] = useState(false);
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    void action.run(async () => {
      const project = await createProject(
        workspaceId,
        sample ? "Sample - Checkout release" : String(data.get("name")).trim(),
        sample,
      );
      void client.invalidateQueries({ queryKey: projectsOptions(actorId, workspaceId).queryKey });
      void navigate(projectPath(workspaceId, project.id, sample ? "dependencies" : "overview"));
    });
  }
  return (
    <Dialog
      title="New project"
      description="Start with an empty project or explore a synthetic example in this workspace."
      trigger={
        <Button>
          <Plus size={16} />
          New project
        </Button>
      }
    >
      <form className="workflow-form" onSubmit={submit}>
        <label className="password-option">
          <input
            type="checkbox"
            checked={sample}
            disabled={action.pending}
            onChange={(e) => setSample(e.target.checked)}
          />
          Use a sample project
        </label>
        {sample ? (
          <p>
            Sample - Checkout release adds five synthetic tasks and four dependencies. Everyone with
            access to this workspace can see the project.
          </p>
        ) : (
          <>
            <label htmlFor="new-project-name">Project name</label>
            <Input
              id="new-project-name"
              name="name"
              required
              maxLength={200}
              pattern=".*\S.*"
              readOnly={action.pending}
            />
          </>
        )}
        <ActionFeedback error={action.error} />
        <Button disabled={action.pending} type="submit">
          {action.pending ? "Creating..." : sample ? "Create sample project" : "Create project"}
        </Button>
      </form>
    </Dialog>
  );
}
