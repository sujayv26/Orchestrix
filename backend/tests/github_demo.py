"""Optional local test server. Use only with a seeded disposable PostgreSQL instance."""

from fastapi import FastAPI

from app.core.config import Settings
from app.main import create_app
from app.portfolio import synthetic_integration


def create_demo() -> FastAPI:
    settings = Settings()
    if (
        settings.environment != "testing"
        or settings.database_name != "orchestrix_test"
        or settings.github_token
        or settings.github_grants
    ):
        raise RuntimeError("Use only the disposable testing profile without GitHub settings")
    app = create_app(settings)
    app.state.github = synthetic_integration()
    return app
