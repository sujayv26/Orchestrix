"""Constrain provider interpretations before they enter proposal validation."""

import re
from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from app.api.errors import APIError
from app.evidence.schemas import EvidenceMatch, EvidenceReference
from app.planning.context import matching_tasks
from app.planning.provider import block_wording
from app.planning.schemas import (
    BlockedTask,
    BlockerOutput,
    BriefOutput,
    GroundedOperation,
    PlanningOptions,
    PlanningResult,
    ReportedDelay,
)
from app.plans.dependency_schemas import GraphNode, ProjectGraph, TaskLabel
from app.plans.impact_service import describe_impact
from app.plans.scheduling import DurationUnit
from app.plans.schemas import PlanResult
from app.plans.task_schemas import TaskPatch, TaskStatus
from app.proposals.schemas import (
    AddDependency,
    ArchiveTask,
    CreateTask,
    ProposalContent,
    ProposalType,
    RemoveDependency,
    SourceInput,
    TaskReference,
    UpdateTask,
)

_NUMBERS = {
    word: index
    for index, word in enumerate(
        "one two three four five six seven eight nine ten eleven twelve".split(), 1
    )
}
_DELAY = re.compile(
    rf"\b([1-9][0-9]{{0,9}}|{'|'.join(_NUMBERS)})\s+(calendar days?|working days?|minutes?)\b",
    re.I,
)
_DELAY_LABEL = re.compile(r"\b(?:(?:delayed|blocked)\s+(?:by|for)|delay\s*(?:of|is|:))\s*$")
_DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}T[0-9:.]+(?:Z|[+-][0-9:]+)\b")


def report_delay(note: str, options: PlanningOptions) -> ReportedDelay | None:
    if options.reported_delay is not None:
        return ReportedDelay.model_validate(options.reported_delay.model_dump())
    normalized = note.casefold()
    durations = list(_DELAY.finditer(normalized))
    if len(durations) != 1 or not _DELAY_LABEL.search(normalized[: durations[0].start()]):
        return None
    amount, label = durations[0].groups()
    value = int(amount) if amount.isdecimal() else _NUMBERS[amount]
    if value > 2_147_483_647:
        return None
    unit = DurationUnit(label.rstrip("s").replace(" ", "_") + "s")
    return ReportedDelay(value=value, unit=unit, source="extracted_from_report")


def _ground_operation(
    item: GroundedOperation, raw: str, graph: ProjectGraph, new_titles: dict[str, str]
) -> None:
    quote = item.source_quote
    if quote not in raw or not quote.strip():
        raise APIError(422, "UNGROUNDED_OPERATION")
    change = item.change
    nodes = {node.id: node for node in graph.nodes}

    def labels(task_id: TaskReference) -> tuple[str, ...]:
        if isinstance(task_id, str) and task_id in new_titles:
            return (new_titles[task_id],)
        if isinstance(task_id, UUID) and task_id in nodes:
            title = nodes[task_id].title
            if (
                sum(candidate.title.casefold() == title.casefold() for candidate in nodes.values())
                > 1
            ):
                return (str(task_id),)
            return (title, str(task_id))
        raise APIError(422, "INVALID_TASK_REFERENCE")

    def pattern(names: tuple[str, ...]) -> str:
        return r"(?<!\w)(?:" + "|".join(re.escape(name) for name in names) + r")(?!\w)"

    def mentions(names: tuple[str, ...]) -> bool:
        return re.search(pattern(names), quote, re.I) is not None

    if isinstance(change, AddDependency):
        before = pattern(labels(change.prerequisite_task_id))
        after = pattern(labels(change.dependent_task_id))
        if not re.search(
            rf"{before}\s*(?:->|→|before)\s*{after}|{after}\s+(?:depends on|requires)\s+{before}",
            quote,
            re.I,
        ):
            raise APIError(422, "UNGROUNDED_OPERATION")
        return
    if isinstance(change, RemoveDependency):
        edge = next((edge for edge in graph.edges if edge.id == change.dependency_id), None)
        if edge is None:
            raise APIError(422, "INVALID_DEPENDENCY_REFERENCE")
        references_edge = mentions((str(edge.id),)) or (
            mentions(labels(edge.source)) and mentions(labels(edge.target))
        )
        if not re.search(r"\b(?:remove|delete|drop)\b", quote, re.I) or not references_edge:
            raise APIError(422, "UNGROUNDED_OPERATION")
        return
    if isinstance(change, ArchiveTask):
        if not mentions(labels(change.task_id)) or not re.search(r"\barchive\b", quote, re.I):
            raise APIError(422, "UNGROUNDED_OPERATION")
        return
    if isinstance(change, UpdateTask) and not mentions(labels(change.task_id)):
        raise APIError(422, "UNGROUNDED_OPERATION")

    fields = change.task if isinstance(change, CreateTask) else change.changes
    supplied = fields.model_dump(exclude_unset=True)
    if isinstance(change, UpdateTask) and any(value is None for value in supplied.values()):
        raise APIError(422, "UNGROUNDED_OPERATION")
    dates = set()
    for token in _DATE.findall(quote):
        try:
            dates.add(datetime.fromisoformat(token.replace("Z", "+00:00")))
        except ValueError:
            continue
    default_create_values = {"status": "todo", "priority": "medium"}
    for key, value in supplied.items():
        if value is None or (
            isinstance(change, CreateTask) and default_create_values.get(key) == value
        ):
            continue
        if key in {"start_at", "due_at"}:
            supported = value in dates
        elif key == "duration_minutes":
            supported = bool(re.search(rf"\b{value}\s+minutes?\b", quote, re.I))
        else:
            supported = mentions((str(value).replace("_", " "), str(value)))
        if not supported:
            raise APIError(422, "UNGROUNDED_OPERATION")


def _proposal_sources(
    result: PlanningResult,
    selected: list[UUID],
    returned: list[UUID],
    retrieved: Sequence[EvidenceMatch],
) -> list[SourceInput]:
    if len(returned) != len(set(returned)) or not set(returned).issubset(selected):
        raise APIError(422, "INVALID_SOURCE_REFERENCE")
    if not returned:
        result.missing_information.append(
            "No supporting project evidence was cited for this report."
        )
    matches = {match.document_version_id: match for match in retrieved}
    sources = [SourceInput(document_version_id=result.source_version_id)]
    for version_id in returned:
        match = matches.get(version_id)
        if match is None:
            sources.append(SourceInput(document_version_id=version_id))
        else:
            result.evidence.append(
                EvidenceReference.model_validate(match.model_dump(exclude={"excerpt"}))
            )
            sources.append(
                SourceInput(
                    document_version_id=version_id,
                    excerpt_start=match.excerpt_start,
                    excerpt_end=match.excerpt_end,
                )
            )
    return sources


def interpret_brief(
    output: BriefOutput,
    raw: str,
    graph: ProjectGraph,
    options: PlanningOptions,
    result: PlanningResult,
    *,
    retrieved: Sequence[EvidenceMatch] = (),
) -> ProposalContent | None:
    result.assumptions = output.assumptions
    result.missing_information = list(output.missing_information)
    sources = _proposal_sources(result, options.source_version_ids, output.evidence_ids, retrieved)
    if not output.operations:
        result.status = "clarification_required"
        result.message = "Supply more information in a new brief."
        return None
    new_titles = {
        item.change.temporary_id: item.change.task.title
        for item in output.operations
        if isinstance(item.change, CreateTask)
    }
    for item in output.operations:
        _ground_operation(item, raw, graph, new_titles)
    summary = "\n".join(
        ["Proposed changes from the saved brief."]
        + [f"Assumption: {item}" for item in output.assumptions]
        + [f"Missing information: {item}" for item in result.missing_information]
    )
    return ProposalContent(
        proposal_type=ProposalType.INITIAL_PROJECT_PLAN,
        title="AI project plan",
        summary=summary[:5000],
        operations=[item.change for item in output.operations],
        sources=sources,
    )


def _resolve_blocker(
    output: BlockerOutput, raw: str, nodes: list[GraphNode], task_id: UUID | None
) -> list[GraphNode]:
    if task_id is not None:
        candidates = [node for node in nodes if node.id == task_id]
    else:
        candidates = matching_tasks(raw, nodes)
    if output.task_reference is not None:
        reference = output.task_reference.strip().casefold()
        if not any(reference in (node.title.casefold(), str(node.id)) for node in candidates):
            raise APIError(422, "INVALID_TASK_REFERENCE")
    return candidates


def interpret_blocker(
    output: BlockerOutput,
    raw: str,
    project_id: UUID,
    graph: PlanResult[ProjectGraph],
    options: PlanningOptions,
    result: PlanningResult,
    *,
    retrieved: Sequence[EvidenceMatch] = (),
) -> ProposalContent | None:
    sources = _proposal_sources(result, options.source_version_ids, output.evidence_ids, retrieved)
    candidates = _resolve_blocker(output, raw, graph.data.nodes, options.task_id)
    result.event_type = output.event_type
    if len(candidates) != 1 or output.event_type == "unclear" or not block_wording(raw):
        result.status = "clarification_required"
        result.message = "Select the affected task and describe what is blocked or delayed."
        result.candidates = [TaskLabel(id=node.id, title=node.title) for node in candidates]
        return None
    if output.reason is not None and (not output.reason.strip() or output.reason not in raw):
        raise APIError(422, "INVALID_BLOCKER_REASON")
    task = candidates[0]
    for match in retrieved:
        if match.document_version_id in output.evidence_ids and not (
            task.title.casefold() in (match.excerpt or "").casefold()
            and block_wording(match.excerpt or "")
        ):
            result.missing_information.append(
                "A citation lacks the task title or a blocker statement. Verify relevance manually."
            )
            break
    # A recovery statement can require review, never authorize or apply a change.
    if any(
        task.title.casefold() in (match.excerpt or "").casefold()
        and re.search(
            r"\b(?:unblocked|recovered|resolved|no longer (?:blocked|delayed)|back online)\b",
            match.excerpt or "",
            re.I,
        )
        for match in retrieved
    ):
        result.status = "clarification_required"
        result.message = (
            "A matching source mentions recovery. Check the current status and reconcile "
            "the evidence before drafting or use manual review."
        )
        result.missing_information.append("Confirm whether the reported issue is still active.")
        return None
    impact = describe_impact(project_id, task.id, graph).data
    delay = report_delay(raw, options)
    result.blocked_task = BlockedTask(id=task.id, title=task.title, reported_delay=delay)
    result.affected_tasks = impact.affected_tasks
    result.assumptions = impact.assumptions
    result.reason = output.reason
    if delay is None:
        result.missing_information.append("An unambiguous delay value and unit were not supplied.")
    if not options.create_proposal:
        return None
    summary = f"Review the reported blocker for {task.title}."
    if result.reason:
        summary += f" Reported reason: {result.reason}"
    if delay is not None:
        summary += f" Reported delay: {delay.value} {delay.unit.replace('_', ' ')}."
    if not output.evidence_ids:
        summary += " No supporting project evidence was cited."
    return ProposalContent(
        proposal_type=ProposalType.BLOCKER_IMPACT,
        title=f"Review blocker for {task.title}"[:250],
        summary=summary,
        operations=[
            UpdateTask(
                operation="update_task",
                task_id=task.id,
                changes=TaskPatch(status=TaskStatus.BLOCKED),
            )
        ],
        sources=sources,
    )
