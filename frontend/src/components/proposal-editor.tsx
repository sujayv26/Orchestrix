import { useInfiniteQuery } from "@tanstack/react-query";
import { Plus, Trash2 } from "lucide-react";
import { useRef, useState, type FormEvent } from "react";
import { documentsOptions } from "@/lib/evidence-queries";
import { readDependencies } from "@/lib/dependency-api";
import {
  defaultTaskFilters,
  priorityLabels,
  readTasks,
  statusLabels,
  taskPriorities,
  taskStatuses,
  type TaskFields,
} from "@/lib/project-api";
import { assigneesOptions, projectKey, type ProjectScope } from "@/lib/project-queries";
import {
  operationKinds,
  operationLabels,
  proposalTypeLabels,
  proposalTypes,
  saveProposal,
  type OperationKind,
  type Proposal,
  type ProposalContent,
  type ProposalOperation,
  type SourcePin,
} from "@/lib/proposal-api";
import { useAction } from "@/lib/use-action";
import { Button, Input } from "./ui/controls";
import { ActionFeedback } from "./ui/state";

const taskFields = {
  title: "Task title",
  description: "Task description",
  status: "Task status",
  priority: "Priority",
  assigned_to: "Assignee",
  start_at: "Start time",
  due_at: "Due time",
  duration_minutes: "Duration in minutes",
} satisfies Record<keyof TaskFields, string>;
type TaskField = keyof typeof taskFields;
type EditorMode = "create" | "edit" | "revision" | "fork";
type Choice = { id: string; label: string };

function initialOperation(type: OperationKind, token: string): ProposalOperation {
  switch (type) {
    case "create_task":
      return { operation: type, temporary_id: "temp:task-" + token, task: { title: "" } };
    case "update_task":
      return { operation: type, task_id: "", changes: {} };
    case "archive_task":
      return { operation: type, task_id: "" };
    case "add_dependency":
      return { operation: type, prerequisite_task_id: "", dependent_task_id: "" };
    case "remove_dependency":
      return { operation: type, dependency_id: "" };
  }
}

function pinSource(source: Proposal["sources"][number]): SourcePin {
  return {
    document_version_id: source.versionId,
    is_required: source.required,
    ...(source.start !== null && source.end !== null
      ? { excerpt_start: source.start, excerpt_end: source.end }
      : {}),
  };
}

function validOperation(operation: ProposalOperation) {
  switch (operation.operation) {
    case "create_task":
      return Boolean(operation.task.title.trim());
    case "update_task":
      return Boolean(
        operation.task_id &&
        Object.keys(operation.changes).length &&
        (operation.changes.title === undefined || operation.changes.title.trim()),
      );
    case "archive_task":
      return Boolean(operation.task_id);
    case "add_dependency":
      return Boolean(
        operation.prerequisite_task_id &&
        operation.dependent_task_id &&
        operation.prerequisite_task_id !== operation.dependent_task_id,
      );
    case "remove_dependency":
      return Boolean(operation.dependency_id);
  }
}

export function ProposalEditor({
  scope,
  proposal,
  onSaved,
  mode,
}: {
  scope: ProjectScope;
  proposal?: Proposal;
  mode: EditorMode;
  onSaved: (proposal: Proposal) => void;
}) {
  const [title, setTitle] = useState(proposal?.title ?? "");
  const [summary, setSummary] = useState(proposal?.summary ?? "");
  const [type, setType] = useState<ProposalContent["proposal_type"]>(
    proposal?.type ?? "task_update",
  );
  const [rows, setRows] = useState(() =>
    (proposal?.operations ?? [initialOperation("create_task", "initial")]).map(
      (operation, index) => ({ operation, key: String(index) }),
    ),
  );
  const nextRow = useRef(rows.length);
  const [pins, setPins] = useState(
    () =>
      proposal?.sources.map((source) => ({
        pin: pinSource(source),
        label: source.title + " · v" + source.version,
      })) ?? [],
  );
  const [note, setNote] = useState("");
  const [replaceSources, setReplaceSources] = useState(false);
  const [formError, setFormError] = useState("");
  const receipt = useRef<{ signature: string; key: string } | null>(null);
  const action = useAction(scope.actorId, scope.project.workspaceId);
  const queryKey = [...projectKey(scope), "proposal-editor"];
  const { project } = scope;
  const taskQuery = useInfiniteQuery({
    queryKey: [...queryKey, "tasks"],
    queryFn: ({ signal, pageParam }) =>
      readTasks(project.workspaceId, project.id, defaultTaskFilters, pageParam, 100, signal),
    initialPageParam: null as string | null,
    getNextPageParam: (page) => page.next ?? undefined,
  });
  const needsEdges = rows.some(({ operation }) => operation.operation === "remove_dependency");
  const edgeQuery = useInfiniteQuery({
    queryKey: [...queryKey, "dependencies"],
    queryFn: ({ signal, pageParam }) => readDependencies(project.id, pageParam, signal),
    initialPageParam: null as string | null,
    getNextPageParam: (page) => page.next ?? undefined,
    enabled: needsEdges,
  });
  const assignees = useInfiniteQuery(assigneesOptions(scope));
  const notes = useInfiniteQuery(documentsOptions(scope));
  const tasks = taskQuery.data?.pages.flatMap((page) => page.items) ?? [];
  const taskChoices = tasks.map((task) => ({ id: task.id, label: task.title }));
  const labels = new Map(taskChoices.map(({ id, label }) => [id, label]));
  const dependencyChoices =
    edgeQuery.data?.pages
      .flatMap((page) => page.items)
      .map((edge) => ({
        id: edge.id,
        label:
          (labels.get(edge.source) ?? edge.source) +
          " → " +
          (labels.get(edge.target) ?? edge.target),
      })) ?? [];
  const proposed = rows.flatMap(({ operation }) =>
    operation.operation === "create_task"
      ? [
          {
            id: operation.temporary_id,
            label: (operation.task.title || "Untitled task") + " (proposed)",
          },
        ]
      : [],
  );
  const noteChoices =
    notes.data?.pages
      .flatMap((page) => page.items)
      .filter((item) => !pins.some(({ pin }) => pin.document_version_id === item.current.id)) ?? [];
  const assignmentChoices =
    assignees.data?.pages
      .flatMap((page) => page.items)
      .map((item) => ({ id: item.id, label: item.fullName })) ?? [];

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const operations = rows.map((row) => row.operation);
    if (!operations.length || !operations.every(validOperation)) {
      setFormError("Complete each operation and select different tasks for a dependency.");
      return;
    }
    setFormError("");
    const body: ProposalContent = {
      title: title.trim(),
      summary: summary.trim(),
      proposal_type: type,
      schema_version: 1,
      operations,
      sources: pins.map(({ pin }) => pin),
    };
    const signature = JSON.stringify({ body, replaceSources });
    const key =
      receipt.current?.signature === signature ? receipt.current.key : crypto.randomUUID();
    receipt.current = { signature, key };
    void action.run(async () =>
      onSaved(await saveProposal(project.id, body, key, mode, proposal?.id, replaceSources)),
    );
  }

  return (
    <form onSubmit={submit} className="workflow-stack review-form">
      <fieldset disabled={action.pending}>
        <label>
          Proposal title
          <Input
            value={title}
            onChange={(event) => setTitle(event.target.value)}
            maxLength={250}
            required
          />
        </label>
        {mode !== "edit" && (
          <label>
            Proposal type
            <select
              className="input"
              value={type}
              onChange={(event) => setType(event.target.value as ProposalContent["proposal_type"])}
            >
              {type === "schedule_adjustment" && (
                <option value={type} disabled>
                  {proposalTypeLabels[type]}
                </option>
              )}
              {proposalTypes.map((item) => (
                <option key={item} value={item}>
                  {proposalTypeLabels[item]}
                </option>
              ))}
            </select>
          </label>
        )}
        <label>
          Proposal rationale
          <textarea
            className="input"
            value={summary}
            onChange={(event) => setSummary(event.target.value)}
            maxLength={5000}
            required
          />
        </label>
      </fieldset>
      <fieldset disabled={action.pending}>
        <legend>Operations</legend>
        {type === "blocker_impact" && (
          <p className="workflow-muted">
            A blocker proposal needs one task status change to Blocked and at least one required
            source.
          </p>
        )}
        {rows.map(({ operation, key }, index) => (
          <div
            className="review-operation-edit"
            key={key}
            role="group"
            aria-label={"Operation " + (index + 1)}
          >
            <div className="workflow-heading">
              <label>
                Operation {index + 1}
                <select
                  className="input"
                  value={operation.operation}
                  onChange={(event) => {
                    const selected = event.target.value as OperationKind;
                    const token = crypto.randomUUID().slice(0, 8);
                    setRows(
                      rows.map((row) =>
                        row.key === key
                          ? { key, operation: initialOperation(selected, token) }
                          : row,
                      ),
                    );
                  }}
                >
                  {operationKinds.map((kind) => (
                    <option key={kind} value={kind}>
                      {operationLabels[kind]}
                    </option>
                  ))}
                </select>
              </label>
              <Button
                variant="ghost"
                size="icon"
                aria-label={"Remove operation " + (index + 1)}
                onClick={() => setRows(rows.filter((row) => row.key !== key))}
              >
                <Trash2 size={17} aria-hidden="true" />
              </Button>
            </div>
            <OperationFields
              operation={operation}
              tasks={taskChoices}
              proposed={proposed}
              assignments={assignmentChoices}
              dependencies={dependencyChoices}
              onChange={(updated) =>
                setRows(rows.map((row) => (row.key === key ? { key, operation: updated } : row)))
              }
            />
          </div>
        ))}
        <div className="task-actions">
          <Button
            variant="secondary"
            disabled={rows.length >= 100}
            onClick={() => {
              const key = String(nextRow.current++);
              const operation = initialOperation("create_task", crypto.randomUUID().slice(0, 8));
              setRows([...rows, { key, operation }]);
            }}
          >
            <Plus size={16} aria-hidden="true" /> Add operation
          </Button>
          <MoreOptions query={taskQuery} label="task options" />
          <MoreOptions query={assignees} label="assignees" />
          {needsEdges && <MoreOptions query={edgeQuery} label="dependencies" />}
        </div>
      </fieldset>
      <fieldset disabled={action.pending}>
        <legend>Pinned evidence</legend>
        {!!proposal?.unavailable && (
          <ActionFeedback error="Some required evidence is unavailable. Saving changes to the evidence list replaces the unavailable pins. Add a permitted source if the proposal requires one." />
        )}
        {!pins.length && <p className="workflow-muted">No evidence selected.</p>}
        {pins.map(({ pin, label }, index) => (
          <div className="review-pin" key={pin.document_version_id + "/" + pin.excerpt_start}>
            <span>
              {label}
              {pin.excerpt_start !== undefined && <small> · exact excerpt</small>}
            </span>
            <label className="review-check">
              <input
                type="checkbox"
                aria-label={"Require " + label}
                checked={pin.is_required}
                onChange={(event) => {
                  setReplaceSources(true);
                  setPins(
                    pins.map((entry, at) =>
                      at === index
                        ? { ...entry, pin: { ...entry.pin, is_required: event.target.checked } }
                        : entry,
                    ),
                  );
                }}
              />
              Required
            </label>
            <Button
              variant="ghost"
              size="icon"
              aria-label={"Remove " + label}
              onClick={() => {
                setReplaceSources(true);
                setPins(pins.filter((_, at) => at !== index));
              }}
            >
              <Trash2 size={16} aria-hidden="true" />
            </Button>
          </div>
        ))}
        <div className="task-actions">
          <label>
            Add current note
            <select
              className="input"
              value={note}
              onChange={(event) => setNote(event.target.value)}
            >
              <option value="">Choose a note</option>
              {noteChoices.map((item) => (
                <option key={item.current.id} value={item.current.id}>
                  {item.title} · v{item.current.number}
                </option>
              ))}
            </select>
          </label>
          <Button
            variant="secondary"
            disabled={!note || pins.length >= 20}
            onClick={() => {
              const item = noteChoices.find(({ current }) => current.id === note);
              if (!item) return;
              setPins([
                ...pins,
                {
                  label: item.title + " · v" + item.current.number,
                  pin: { document_version_id: note, is_required: true },
                },
              ]);
              setNote("");
              setReplaceSources(true);
            }}
          >
            Pin version
          </Button>
          <MoreOptions query={notes} label="notes" />
        </div>
      </fieldset>
      <ActionFeedback error={formError || action.error} />
      <Button type="submit" disabled={action.pending || type === "schedule_adjustment"}>
        {action.pending ? "Saving…" : mode === "edit" ? "Save changes" : "Create draft"}
      </Button>
    </form>
  );
}

function MoreOptions({
  query,
  label,
}: {
  query: {
    isError: boolean;
    isFetching: boolean;
    hasNextPage: boolean;
    refetch: () => unknown;
    fetchNextPage: () => unknown;
  };
  label: string;
}) {
  if (!query.isError && !query.hasNextPage) return null;
  return (
    <Button
      variant="secondary"
      disabled={query.isFetching}
      onClick={() => {
        if (query.hasNextPage) void query.fetchNextPage();
        else void query.refetch();
      }}
    >
      {query.isError ? "Retry " : "Load more "}
      {label}
    </Button>
  );
}

function ChoiceField({
  label,
  choices,
  value,
  onChange,
  optional = false,
}: {
  label: string;
  choices: Choice[];
  value: string;
  onChange: (value: string) => void;
  optional?: boolean;
}) {
  return (
    <label>
      {label}
      <select
        className="input"
        required={!optional}
        value={value}
        onChange={(event) => onChange(event.target.value)}
      >
        <option value="">{optional ? "Unassigned" : "Choose an option"}</option>
        {value && !choices.some((choice) => choice.id === value) && (
          <option value={value}>{value}</option>
        )}
        {choices.map((choice) => (
          <option key={choice.id} value={choice.id}>
            {choice.label}
          </option>
        ))}
      </select>
    </label>
  );
}

function OperationFields({
  operation,
  tasks,
  proposed,
  assignments,
  dependencies,
  onChange,
}: {
  operation: ProposalOperation;
  tasks: Choice[];
  proposed: Choice[];
  assignments: Choice[];
  dependencies: Choice[];
  onChange: (operation: ProposalOperation) => void;
}) {
  switch (operation.operation) {
    case "archive_task":
      return (
        <ChoiceField
          label="Task to archive"
          choices={tasks}
          value={operation.task_id}
          onChange={(task_id) => onChange({ ...operation, task_id })}
        />
      );
    case "remove_dependency":
      return (
        <ChoiceField
          label="Dependency to remove"
          choices={dependencies}
          value={operation.dependency_id}
          onChange={(dependency_id) => onChange({ ...operation, dependency_id })}
        />
      );
    case "add_dependency":
      return (
        <div className="task-field-pair">
          <ChoiceField
            label="Prerequisite task"
            choices={[...tasks, ...proposed]}
            value={operation.prerequisite_task_id}
            onChange={(prerequisite_task_id) => onChange({ ...operation, prerequisite_task_id })}
          />
          <ChoiceField
            label="Dependent task"
            choices={[...tasks, ...proposed]}
            value={operation.dependent_task_id}
            onChange={(dependent_task_id) => onChange({ ...operation, dependent_task_id })}
          />
        </div>
      );
    case "create_task":
      return (
        <TaskInputs
          fields={operation.task}
          assignments={assignments}
          create
          onChange={(fields) =>
            onChange({ ...operation, task: { ...fields, title: fields.title ?? "" } })
          }
        />
      );
    case "update_task":
      return (
        <>
          <ChoiceField
            label="Task to update"
            choices={tasks}
            value={operation.task_id}
            onChange={(task_id) => onChange({ ...operation, task_id })}
          />
          <TaskInputs
            fields={operation.changes}
            assignments={assignments}
            onChange={(changes) => onChange({ ...operation, changes })}
          />
        </>
      );
  }
}

const initialFields: TaskFields = {
  title: "",
  description: null,
  status: "todo",
  priority: "medium",
  assigned_to: null,
  start_at: null,
  due_at: null,
  duration_minutes: null,
};

function TaskInputs({
  fields,
  assignments,
  create = false,
  onChange,
}: {
  fields: Partial<TaskFields>;
  assignments: Choice[];
  create?: boolean;
  onChange: (fields: Partial<TaskFields>) => void;
}) {
  return (
    <div className="review-field-grid">
      {(Object.keys(taskFields) as TaskField[]).map((field) => {
        const enabled = Object.hasOwn(fields, field);
        return (
          <div className={field === "description" ? "review-field-wide" : undefined} key={field}>
            {!create && (
              <label className="review-check">
                <input
                  type="checkbox"
                  checked={enabled}
                  onChange={(event) => {
                    if (event.target.checked)
                      onChange({ ...fields, [field]: initialFields[field] });
                    else {
                      const remaining = { ...fields };
                      delete remaining[field];
                      onChange(remaining);
                    }
                  }}
                />
                Change {taskFields[field].toLowerCase()}
              </label>
            )}
            {(create || enabled) && (
              <TaskInput
                field={field}
                fields={fields}
                assignments={assignments}
                onChange={(value) => onChange({ ...fields, [field]: value })}
              />
            )}
          </div>
        );
      })}
    </div>
  );
}

function TaskInput({
  field,
  fields,
  assignments,
  onChange,
}: {
  field: TaskField;
  fields: Partial<TaskFields>;
  assignments: Choice[];
  onChange: (value: string | number | null) => void;
}) {
  const label = taskFields[field];
  switch (field) {
    case "title":
      return (
        <label>
          {label}
          <Input
            required
            maxLength={250}
            value={fields.title ?? ""}
            onChange={(event) => onChange(event.target.value)}
          />
        </label>
      );
    case "description":
      return (
        <label>
          {label}
          <textarea
            className="input"
            maxLength={10000}
            value={fields.description ?? ""}
            onChange={(event) => onChange(event.target.value || null)}
          />
        </label>
      );
    case "status":
      return (
        <ChoiceField
          label={label}
          choices={taskStatuses.map((id) => ({ id, label: statusLabels[id] }))}
          value={fields.status ?? "todo"}
          onChange={onChange}
        />
      );
    case "priority":
      return (
        <ChoiceField
          label={label}
          choices={taskPriorities.map((id) => ({ id, label: priorityLabels[id] }))}
          value={fields.priority ?? "medium"}
          onChange={onChange}
        />
      );
    case "assigned_to":
      return (
        <ChoiceField
          label={label}
          choices={assignments}
          value={fields.assigned_to ?? ""}
          optional
          onChange={(value) => onChange(value || null)}
        />
      );
    case "start_at":
    case "due_at":
      return (
        <label>
          {label} (UTC)
          <Input
            type="datetime-local"
            value={fields[field]?.slice(0, 16) ?? ""}
            onChange={(event) => onChange(event.target.value ? event.target.value + ":00Z" : null)}
          />
        </label>
      );
    case "duration_minutes":
      return (
        <label>
          {label}
          <Input
            type="number"
            min={1}
            max={2147483647}
            value={fields.duration_minutes ?? ""}
            onChange={(event) => onChange(event.target.value ? event.target.valueAsNumber : null)}
          />
        </label>
      );
  }
}
