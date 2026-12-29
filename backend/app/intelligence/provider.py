"""Finite read-only intents through the existing offline typed provider."""

import re
from typing import Literal
from uuid import UUID

from app.api.errors import APIError
from app.llm.config import LLMSettings
from app.llm.contracts import (
    CompletionRequest,
    FailureCode,
    PromptTemplate,
    ProviderFailure,
    StructuredOutput,
)
from app.llm.providers import MockProvider
from app.llm.service import LLMService

Kind = Literal["blocked", "impact", "why", "github", "evidence", "reviews", "changes", "unclear"]


class Intent(StructuredOutput):
    kind: Kind
    task: str | None


_PATTERNS: tuple[tuple[Kind, str], ...] = (
    (
        "blocked",
        r"(?:(?:which|what) tasks are (?:currently )?blocked|"
        r"(?:show |list )?(?:current )?block(?:ed tasks|ers)|what is blocked)",
    ),
    (
        "reviews",
        r"(?:(?:what|which) proposals (?:require|need|are awaiting) review|pending proposals)",
    ),
    (
        "changes",
        r"(?:what (?:recent )?(?:project )?changes are visible(?: to my role)?|"
        r"what changed (?:recently|this week)|recent (?:project )?changes)",
    ),
    ("github", r"(?:which|what) github issues (?:support|mention|relate to) (.+)"),
    ("evidence", r"(?:what evidence supports|which sources support) (.+)"),
    ("why", r"why is (.+?) (?:potentially affected|affected|at risk)"),
    ("impact", r"what happens if (.+) (?:remains|stays|is) blocked"),
    (
        "impact",
        r"(?:what depends on|which tasks depend on|what is downstream of|what depends upon) (.+)",
    ),
)


def classify(raw: str) -> Intent:
    text = " ".join(raw.split()).rstrip("?.")
    for kind, pattern in _PATTERNS:
        if found := re.fullmatch(pattern, text, re.I):
            name = found[1] if found.groups() else None
            if (
                kind in ("github", "evidence")
                and name
                and name.casefold() in {"this assessment", "the blockers", "this"}
            ):
                name = None
            return Intent(kind=kind, task=name)
    return Intent(kind="unclear", task=None)


async def interpret(raw: str, correlation: UUID) -> Intent:
    # No project records or source content enter the provider. Never select a live adapter.
    expected = classify(raw)
    settings = LLMSettings.model_construct(
        max_input_tokens=8192, max_output_tokens=2048, max_calls=2, token_budget=10240
    )
    service = LLMService(MockProvider("question-mock-v1", fixture=expected), settings)
    request = CompletionRequest(
        template=PromptTemplate(
            name="project_question",
            version=1,
            instructions="Classify a read-only question. Copy only a task name from the input.",
        ),
        user_input=raw,
        correlation_id=correlation,
    )
    try:
        result = (await service.generate(request, Intent)).value
    except ProviderFailure as exc:
        if exc.code == FailureCode.TIMEOUT:
            raise APIError(504, "QUESTION_TIMEOUT") from None
        raise APIError(503, "QUESTION_UNAVAILABLE") from None
    if result != expected:
        raise APIError(502, "INVALID_QUESTION_INTERPRETATION")
    return result
