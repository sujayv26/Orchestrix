"""Request-local allowlisted telemetry. No request, tool arguments or source text."""

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from time import perf_counter
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

Tool = Literal[
    "access",
    "route",
    "reserve",
    "resume",
    "context",
    "resolve",
    "impact",
    "evidence",
    "search",
    "planner",
    "validate",
    "replay",
    "question",
    "report",
    "answer",
    "github",
    "clarify",
    "recover",
]
Status = Literal["ok", "failed", "attention"]
Route = Literal["brief", "blocker", "report", "question"]
HEADER = "X-Orchestrix-Workflow"


class Event(BaseModel):
    tool: Tool
    status: Status = "ok"
    ms: float = Field(default=0, ge=0)
    count: int | None = Field(default=None, ge=0)


class Execution(BaseModel):
    correlation_id: UUID
    route: Route
    provider: Literal["offline_mock", "deterministic", "openai"]
    events: list[Event] = Field(default_factory=list, max_length=20)
    ms: float = Field(default=0, ge=0)


_active: ContextVar[Execution | None] = ContextVar("workflow", default=None)


def elapsed(start: float) -> float:
    return round(1000 * (perf_counter() - start), 3)


@contextmanager
def capture(execution: Execution) -> Iterator[None]:
    token = _active.set(execution)
    started = perf_counter()
    try:
        yield
    finally:
        execution.ms = elapsed(started)
        _active.reset(token)


@contextmanager
def measure(tool: Tool) -> Iterator[Event]:
    """Record actual calls in start order, including nested deterministic work."""
    event = Event(tool=tool)
    execution = _active.get()
    if execution is not None and len(execution.events) < 20:
        execution.events.append(event)
    started = perf_counter()
    try:
        yield event
    except BaseException:
        event.status = "failed"
        raise
    finally:
        event.ms = elapsed(started)
