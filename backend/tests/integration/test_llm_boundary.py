"""Provider output cannot write to an authorized project."""

from typing import Literal

import pytest
from sqlalchemy.engine import Engine

from app.core.config import Settings
from app.llm.config import LLMSettings
from app.llm.contracts import CompletionRequest, FailureCode, ProviderFailure, StructuredOutput
from app.llm.prompts import PROVIDER_CHECK_V1, ProviderCheckOutput
from app.llm.providers import MockProvider
from app.llm.service import LLMService
from tests.integration.api_helpers import browser, register_and_login, write
from tests.integration.test_approval import counts, official
from tests.integration.test_proposals import make_plan


class UntrustedMutation(StructuredOutput):
    status: Literal["ok"]
    operation: Literal["apply"]
    project_id: str
    task_id: str


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.mark.anyio
async def test_untrusted_output_cannot_apply_project_changes(
    plan_database: Settings, plan_engine: Engine
) -> None:
    async with browser(plan_database) as manager:
        await register_and_login(manager)
        plan = await make_plan(manager)
        current = await official(manager, plan)
        task_id = plan.tasks["Authentication"]
        provider = MockProvider(
            fixture=UntrustedMutation(
                status="ok", operation="apply", project_id=plan.project, task_id=task_id
            )
        )
        llm = LLMService(provider, LLMSettings(_env_file=None))
        with pytest.raises(ProviderFailure) as error:
            await llm.generate(
                CompletionRequest(template=PROVIDER_CHECK_V1, user_input="Synthetic check."),
                ProviderCheckOutput,
            )
        assert error.value.code == FailureCode.INVALID_RESPONSE
        assert current == await official(manager, plan)
        proposals = await manager.get(f"/api/v1{plan.path}/proposals")
        assert proposals.status_code == 200 and proposals.json()["data"] == []
        assert counts(plan_engine, plan) == (0, 0)

        edit = await write(
            manager,
            "PATCH",
            f"{plan.path}/tasks/{task_id}",
            {"priority": "high"},
            version=plan.version,
        )
        assert (
            edit.status_code == 200 and int(edit.headers["X-Project-Version"]) == plan.version + 1
        )
