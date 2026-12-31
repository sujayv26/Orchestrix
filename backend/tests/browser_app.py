"""Private test mailbox for the disposable Playwright server only."""

from os import environ
from pathlib import Path
from re import fullmatch

from fastapi import FastAPI

from app.core.config import Settings
from app.main import create_app as application


def create_app() -> FastAPI:
    settings = Settings()
    if settings.environment != "testing" or settings.database_name != "orchestrix_test":
        raise RuntimeError("The test inbox requires the dedicated test database")
    inbox = Path(environ["ORCHESTRIX_E2E_INBOX"]).resolve(strict=True)
    app = application(settings)

    def capture(email: str, purpose: str, code: str) -> None:
        local, domain = email.split("@")
        if domain != "example.test" or not fullmatch(r"[a-f0-9-]{36}", local):
            return
        with (inbox / f"{local}.{purpose}").open("x", encoding="ascii") as output:
            output.write(code)

    app.state.mailer = capture
    return app
