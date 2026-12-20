"""FastAPI application entry point."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.operational import router as operational_router
from app.api.router import business_router
from app.core.config import Settings


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    """Track completed startup for the readiness probe."""
    application.state.started = True
    try:
        yield
    finally:
        application.state.started = False


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the API from validated configuration."""
    config = settings if settings is not None else Settings()
    local_docs = config.environment == "local"
    application = FastAPI(
        title=config.app_name,
        lifespan=lifespan,
        docs_url="/docs" if local_docs else None,
        redoc_url="/redoc" if local_docs else None,
        openapi_url="/openapi.json" if local_docs else None,
    )
    application.state.started = False
    application.include_router(operational_router)
    application.include_router(business_router)
    return application
