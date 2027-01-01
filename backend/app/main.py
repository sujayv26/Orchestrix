"""FastAPI application entry point."""

from asyncio import Semaphore
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from os import getenv
from pathlib import Path

from fastapi import FastAPI
from starlette.middleware.cors import CORSMiddleware

from app.account_access import mailer
from app.api.bookmarks import router as bookmark_router
from app.api.browser_security import AttemptLimiter, BrowserSecurity
from app.api.errors import register_error_handlers
from app.api.frontend import mount_frontend
from app.api.operational import router as operational_router
from app.api.request_logging import log_request
from app.api.router import business_router
from app.core.config import Settings
from app.core.database import Database
from app.core.logging import application_logging, logger
from app.core.metrics import Metrics
from app.evidence.embeddings import Embeddings, LocalBGE
from app.github.service import Integration
from app.portfolio import synthetic_integration


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the API from validated configuration."""
    if settings is not None:
        config = settings
    elif (origin := getenv("RENDER_EXTERNAL_URL")) and not getenv(
        "ORCHESTRIX_AUTH_TRUSTED_ORIGINS"
    ):
        # Use the platform-owned value, never a client-supplied Host or Forwarded header.
        config = Settings(auth_trusted_origins=(origin,))
    else:
        config = Settings()
    local_docs = config.environment == "local"

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        """Configure logging and own the database connection lifecycle."""
        with application_logging(config.log_level):
            database = Database(config) if config.database_password is not None else None
            application.state.database = database
            embeddings = (
                Embeddings(LocalBGE(config.semantic_model_dir))
                if config.semantic_model_dir is not None
                else None
            )
            application.state.evidence_embeddings = embeddings
            application.state.started = True
            logger.info("application.started")
            try:
                yield
            finally:
                application.state.started = False
                application.state.database = None
                application.state.evidence_embeddings = None
                if embeddings is not None:
                    embeddings.close()
                if database is not None:
                    database.dispose()
                logger.info("application.stopped")

    application = FastAPI(
        title=config.app_name,
        lifespan=lifespan,
        docs_url="/docs" if local_docs else None,
        redoc_url="/redoc" if local_docs else None,
        openapi_url="/openapi.json" if local_docs else None,
    )
    application.state.started = False
    application.state.database = None
    application.state.evidence_embeddings = None
    application.state.browser_security = BrowserSecurity(config)
    application.state.mailer = mailer(config)
    application.state.metrics = Metrics()
    application.state.admission = Semaphore(config.max_concurrent)
    application.state.api_limit = AttemptLimiter(60)
    application.state.github = (
        synthetic_integration() if config.portfolio_demo else Integration.configure(config)
    )
    register_error_handlers(application)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=config.auth_trusted_origins,
        allow_credentials=True,
        allow_methods=("GET", "HEAD", "POST", "PATCH", "PUT", "DELETE"),
        allow_headers=("Content-Type", "X-CSRF-Token", "X-Expected-Project-Version"),
        expose_headers=(
            "X-Correlation-ID",
            "Retry-After",
            "X-Project-Version",
            "X-Evidence-Retrieval",
        ),
    )
    application.middleware("http")(log_request)
    application.include_router(operational_router)
    application.include_router(business_router)
    application.include_router(bookmark_router)
    bundle = Path(__file__).resolve().parents[1] / "web"
    if (bundle / "index.html").is_file():
        mount_frontend(application, bundle)
    return application
