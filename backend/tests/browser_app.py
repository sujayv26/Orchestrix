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


def google_app() -> FastAPI:
    """Only serve synthetic, locally signed identities against the disposable browser database."""
    from secrets import token_urlsafe
    from time import time
    from urllib.parse import parse_qs

    import httpx
    from pydantic import SecretStr

    from tests.google_provider import GoogleProvider

    settings = Settings()
    origin = "http://127.0.0.1:5178"
    if (
        settings.environment != "testing"
        or settings.database_name != "orchestrix_test"
        or settings.google_oauth_enabled
        or settings.auth_mail_key
        or settings.portfolio_demo
    ):
        raise RuntimeError("OAuth fixtures require a dedicated offline test server")
    app = application(
        settings.model_copy(
            update={
                "saas_enabled": True,
                "auth_registration_enabled": True,
                "auth_trusted_origins": (origin,),
                "auth_allow_insecure_local_cookies": True,
                "google_oauth_enabled": True,
                "google_oauth_client_id": "offline-browser",
                "google_oauth_client_secret": SecretStr(token_urlsafe(32)),
                "google_oauth_redirect_uri": origin + "/api/v1/auth/google/callback",
                "account_capacity": 500,
                "auth_login_limit": 100,
                "api_per_minute": 1000,
            }
        )
    )
    provider = GoogleProvider()

    def respond(request: httpx.Request) -> httpx.Response:
        if request.method == "GET":
            return provider.certificates(request)
        assert str(request.url) == "https://oauth2.googleapis.com/token"
        code = parse_qs(request.content.decode())["code"][0]
        subject, nonce = code.split(".", 1)
        assert fullmatch(r"[0-9a-f-]{36}", subject)
        return httpx.Response(
            200,
            json={
                "id_token": provider.sign(
                    {
                        "iss": "https://accounts.google.com",
                        "aud": "offline-browser",
                        "sub": subject,
                        "email": subject + "@example.test",
                        "email_verified": True,
                        "hd": "example.test",
                        "nonce": nonce,
                        "auth_time": int(time()),
                        "exp": int(time()) + 300,
                        "name": "Sample Reviewer",
                    }
                )
            },
        )

    app.state.google_oauth_transport = httpx.MockTransport(respond)
    return app
