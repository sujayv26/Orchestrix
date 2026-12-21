"""Exercise the provider contract with synthetic data outside the web application."""

import asyncio
import json

from pydantic import ValidationError

from app.core.logging import application_logging
from app.llm.config import LLMSettings
from app.llm.contracts import CompletionRequest, ProviderFailure
from app.llm.prompts import PROVIDER_CHECK_V1, ProviderCheckOutput
from app.llm.providers import open_llm


async def run() -> None:
    settings = LLMSettings()
    request = CompletionRequest(
        template=PROVIDER_CHECK_V1,
        user_input="Run the synthetic provider check.",
        project_context="Synthetic test data only.",
    )
    with application_logging("INFO"):
        async with open_llm(settings) as llm:
            result = await llm.generate(request, ProviderCheckOutput)
    print(
        json.dumps(
            {
                "status": result.value.status,
                "provider": result.provider,
                "model": result.model,
                "correlation_id": str(result.correlation_id),
                "usage": result.usage.model_dump() if result.usage is not None else None,
            }
        )
    )


def main() -> None:
    try:
        asyncio.run(run())
    except ProviderFailure as failure:
        raise SystemExit(f"Provider check failed ({failure.code.value}).") from None
    except ValidationError:
        raise SystemExit("Provider check failed (invalid_configuration).") from None


if __name__ == "__main__":
    main()
