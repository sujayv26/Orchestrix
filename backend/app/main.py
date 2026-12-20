"""FastAPI application entry point."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.errors import register_error_handlers
from app.api.operational import router as operational_router
from app.api.request_logging import log_request
from app.api.router import business_router
from app.core.config import Settings
from app.core.logging import application_logging, logger


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the API from validated configuration."""
    config = settings if settings is not None else Settings()
    local_docs = config.environment == "local"

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        """Configure application logging and track completed startup."""
        with application_logging(config.log_level):
            application.state.started = True
            logger.info("application.started")
            try:
                yield
            finally:
                application.state.started = False
                logger.info("application.stopped")

    application = FastAPI(
        title=config.app_name,
        lifespan=lifespan,
        docs_url="/docs" if local_docs else None,
        redoc_url="/redoc" if local_docs else None,
        openapi_url="/openapi.json" if local_docs else None,
    )
    application.state.started = False
    register_error_handlers(application)
    application.middleware("http")(log_request)
    application.include_router(operational_router)
    application.include_router(business_router)
    return application
