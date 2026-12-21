"""Versioned prompts for exercising the provider boundary on synthetic data."""

from typing import Literal

from app.llm.contracts import PromptTemplate, StructuredOutput

PROVIDER_CHECK_V1 = PromptTemplate(
    name="provider_check",
    version=1,
    instructions='Return the fixed structured value {"status":"ok"} for this synthetic check.',
)


class ProviderCheckOutput(StructuredOutput):
    status: Literal["ok"]
