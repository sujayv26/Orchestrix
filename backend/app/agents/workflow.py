"""One local graph. Only validated HTTP commands determine the capability boundary."""

from asyncio import timeout
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal, TypedDict
from uuid import UUID

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from langsmith import tracing_context
from sqlalchemy.orm import Session

from app.agents import budget
from app.agents.events import Execution, Route, capture, measure
from app.agents.limits import call, transaction_limits
from app.api.errors import APIError
from app.core.metrics import provider_failure
from app.evidence.embeddings import Embeddings
from app.evidence.schemas import EvidenceMode
from app.intelligence import provider
from app.intelligence import service as intelligence
from app.intelligence.schemas import Answer, Question, Report
from app.planning import service as planning
from app.planning.schemas import (
    BlockerOutput,
    BlockerRequest,
    BlockerRetry,
    BriefOutput,
    BriefRetry,
    PlanningResult,
)
from app.workspaces import WorkspaceChange


@dataclass(frozen=True, slots=True)
class Plan:
    data: planning.RequestData
    key: str
    mode: EvidenceMode
    embeddings: Embeddings | None


@dataclass(frozen=True, slots=True)
class Read:
    project_id: UUID
    question: Question | None = None


@dataclass(frozen=True, slots=True)
class Tools:
    db: Session
    actor: WorkspaceChange
    command: Read | Plan
    authorize: Callable[[UUID | None, UUID | None], None]
    recheck: Callable[[], None]
    live: budget.EvaluationGrant | None = None


_WORKFLOW_SECONDS = 75


class State(TypedDict, total=False):
    route: Route
    intent: provider.Intent
    run: planning.PreparedRun
    generated: BriefOutput | BlockerOutput | APIError
    result: PlanningResult | Answer | Report
    failure: APIError
    terminal: Literal["complete", "clarification", "recovery"]


def route_for(command: Read | Plan) -> Route:
    if isinstance(command, Read):
        return "report" if command.question is None else "question"
    return "blocker" if isinstance(command.data, (BlockerRequest, BlockerRetry)) else "brief"


async def dispatch(state: State, runtime: Runtime[Tools]) -> State:
    tools = runtime.context
    with measure("route"):
        command = tools.command
        if isinstance(command, Read):
            await call(intelligence.preflight, tools.db, command.project_id, tools.actor.actor_id)
        elif isinstance(command.data, BriefRetry):
            await call(tools.authorize, None, command.data.source_version_id)
        else:
            await call(tools.authorize, command.data.project_id, None)
        if "settings" in tools.db.info or tools.live:
            project_id = (
                command.project_id
                if isinstance(command, Read)
                else (
                    await call(source_project, tools.db, command.data.source_version_id)
                    if isinstance(command.data, BriefRetry)
                    else command.data.project_id
                )
            )
            await call(
                budget.reserve, tools.db, project_id, tools.actor, route_for(command), tools.live
            )
        return {"route": route_for(command)}


def source_project(db: Session, source: UUID) -> UUID:
    from app.proposal_models import DocumentVersion

    with db.begin():
        version = db.get(DocumentVersion, source)
        if version is None:
            raise APIError(404, "RESOURCE_NOT_FOUND")
        return version.project_id


def outcome(receipt: planning.Outcome) -> State:
    try:
        return {"result": receipt.reply()}
    except APIError as error:
        return {"failure": error}


async def prepare(state: State, runtime: Runtime[Tools]) -> State:
    tools = runtime.context
    command = tools.command
    assert isinstance(command, Plan)
    with measure("resume" if isinstance(command.data, BriefRetry) else "reserve") as event:
        reserved = await call(planning.reserve, tools.db, command.data, tools.actor, command.key)
        if isinstance(reserved, planning.Outcome):
            if reserved.error:
                event.status = "failed"
            else:
                event.tool = "replay"
            return outcome(reserved)
    mode = reserved.options.evidence_mode or command.mode
    if mode != "keyword" and command.embeddings is not None:
        with measure("search") as event:
            enriched = await call(
                planning.enrich_evidence, tools.db, reserved, tools.actor, mode, command.embeddings
            )
            if isinstance(enriched, APIError):
                event.status = "failed"
                return {"run": reserved, "generated": enriched}
            reserved = enriched
            event.count = len(enriched.context.evidence)
    return {"run": reserved}


async def generate(state: State, runtime: Runtime[Tools]) -> State:
    with measure("planner") as event:
        tools = runtime.context
        if tools.live:
            await call(tools.recheck)
            await call(tools.authorize, state["run"].key[0], None)
            await call(planning.recheck_context, tools.db, state["run"], tools.actor)
            generated = await planning.call_provider(
                state["run"], tools.actor.correlation_id, tools.live.model_settings
            )
        else:
            generated = await planning.call_provider(state["run"], tools.actor.correlation_id)
        if isinstance(generated, APIError):
            event.status = "failed"
        return {"generated": generated}


async def validate(state: State, runtime: Runtime[Tools]) -> State:
    tools = runtime.context
    run = state["run"]
    with measure("validate") as event:
        await call(tools.recheck)
        if tools.db.info.get("github_permit"):
            await call(tools.authorize, run.key[0], None)
        receipt = await call(planning.finish, tools.db, run, tools.actor, state["generated"])
        if receipt.error:
            event.status = "failed"
        return outcome(receipt)


async def interpret(state: State, runtime: Runtime[Tools]) -> State:
    tools = runtime.context
    command = tools.command
    assert isinstance(command, Read) and command.question
    with measure("question") as event:
        try:
            async with timeout(15):
                intent = await provider.interpret(
                    command.question.question, tools.actor.correlation_id
                )
        except TimeoutError:
            provider_failure("question")
            event.status = "failed"
            return {"failure": APIError(504, "QUESTION_TIMEOUT")}
        except APIError as error:
            event.status = "failed"
            return {"failure": error}
        return {"intent": intent}


async def evidence_access(state: State, runtime: Runtime[Tools]) -> State:
    """Recheck source grants only for questions that can return citations."""
    tools = runtime.context
    command = tools.command
    assert isinstance(command, Read)
    with measure("access"):
        await call(tools.authorize, command.project_id, None)
    return {}


def after_intent(state: State) -> str:
    if "failure" in state:
        return "recover"
    return (
        "answer" if state["intent"].kind in ("reviews", "changes", "unclear") else "evidence_access"
    )


async def answer(state: State, runtime: Runtime[Tools]) -> State:
    tools = runtime.context
    command = tools.command
    assert isinstance(command, Read) and command.question
    intent = state["intent"]
    with measure("answer"):
        await call(tools.recheck)
        return {
            "result": await call(
                intelligence.answer,
                tools.db,
                command.project_id,
                tools.actor.actor_id,
                intent,
                command.question.question,
            )
        }


async def report(state: State, runtime: Runtime[Tools]) -> State:
    tools = runtime.context
    command = tools.command
    assert isinstance(command, Read) and command.question is None
    with measure("report"):
        await call(tools.authorize, command.project_id, None)
        return {
            "result": await call(
                intelligence.report, tools.db, command.project_id, tools.actor.actor_id
            )
        }


def after_result(state: State) -> str:
    if "failure" in state:
        return "recover"
    result = state["result"]
    if (isinstance(result, PlanningResult) and result.status == "clarification_required") or (
        isinstance(result, Answer) and result.outcome == "clarify"
    ):
        return "clarify"
    return END


def after_prepare(state: State) -> str:
    if "run" not in state:
        return after_result(state)
    return "validate" if "generated" in state else "generate"


def clarify(state: State) -> State:
    with measure("clarify") as event:
        event.status = "attention"
        result = state["result"]
        if isinstance(result, PlanningResult):
            event.count = len(result.candidates)
        return {"terminal": "clarification"}


def recover(state: State) -> State:
    with measure("recover") as event:
        event.status = "attention"
        return {"terminal": "recovery"}


_builder = StateGraph(State, context_schema=Tools)
_builder.add_node("dispatch", dispatch)
_builder.add_node("prepare", prepare)
_builder.add_node("generate", generate)
_builder.add_node("validate", validate)
_builder.add_node("interpret", interpret)
_builder.add_node("evidence_access", evidence_access)
_builder.add_node("answer", answer)
_builder.add_node("report", report)
_builder.add_node("clarify", clarify)
_builder.add_node("recover", recover)
_builder.add_edge(START, "dispatch")
_builder.add_conditional_edges(
    "dispatch",
    lambda s: s["route"],
    {
        "brief": "prepare",
        "blocker": "prepare",
        "question": "interpret",
        "report": "report",
    },
)
_builder.add_conditional_edges(
    "prepare", after_prepare, ["generate", "validate", "recover", "clarify", END]
)
_builder.add_edge("generate", "validate")
_builder.add_conditional_edges("interpret", after_intent, ["recover", "answer", "evidence_access"])
_builder.add_edge("evidence_access", "answer")
for node in ("validate", "answer"):
    _builder.add_conditional_edges(node, after_result, ["recover", "clarify", END])
for node in ("report", "clarify", "recover"):
    _builder.add_edge(node, END)
GRAPH = _builder.compile()


async def execute(tools: Tools, execution: Execution) -> PlanningResult | Answer | Report:
    """Run one acyclic request. Disable ambient tracing even on a developer machine."""
    if tools.live:
        execution.provider = "openai"
    try:
        with capture(execution), tracing_context(enabled=False), transaction_limits(tools.db):
            async with timeout(_WORKFLOW_SECONDS):
                result = await GRAPH.ainvoke(
                    State(terminal="complete"), {"recursion_limit": 10}, context=tools
                )
    except TimeoutError:
        raise APIError(504, "WORKFLOW_TIMEOUT") from None
    if result["terminal"] == "recovery":
        raise result["failure"]
    value = result["result"]
    assert isinstance(value, (PlanningResult, Answer, Report))
    return value
