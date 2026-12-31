"""Portfolio mode is opt-in and cannot attach to live integrations."""

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import Settings
from app.main import create_app


def test_portfolio_requires_isolation() -> None:
    with pytest.raises(ValidationError):
        Settings(portfolio_demo=True, database_name="orchestrix_dev")
    with pytest.raises(ValidationError):
        Settings(
            portfolio_demo=True, database_name="orchestrix_demo", auth_registration_enabled=True
        )
    app = create_app(Settings(portfolio_demo=True, database_name="orchestrix_demo"))
    assert app.state.github.simulated
    assert len(app.state.github.grants) == 1


def test_platform_origin_and_secure_cookies(monkeypatch: pytest.MonkeyPatch) -> None:
    origin = "https://portfolio.invalid"
    monkeypatch.setenv("RENDER_EXTERNAL_URL", origin)
    monkeypatch.delenv("ORCHESTRIX_AUTH_TRUSTED_ORIGINS", raising=False)
    for name, value in {
        "ENVIRONMENT": "production",
        "PORTFOLIO_DEMO": "true",
        "DATABASE_NAME": "orchestrix_demo",
        "DATABASE_PASSWORD": uuid4().hex,
        "DATABASE_HOST": "db.invalid",
        "DATABASE_SSLMODE": "verify-full",
        "AUTH_CSRF_SECRET": uuid4().hex,
        "AUTH_ALLOW_INSECURE_LOCAL_COOKIES": "false",
        "AUTH_REGISTRATION_ENABLED": "false",
    }.items():
        monkeypatch.setenv("ORCHESTRIX_" + name, value)
    with TestClient(create_app(), base_url=origin) as client:
        path = "/api/v1/auth/csrf"
        assert client.get(path, headers={"Origin": "https://foreign.invalid"}).status_code == 403
        response = client.get(path, headers={"Origin": origin})
        assert response.status_code == 200
        assert "frame-ancestors 'none'" in response.headers["content-security-policy"]
        cookie = response.headers["set-cookie"].lower()
        assert all(flag in cookie for flag in ("__host-", "httponly", "secure", "samesite=strict"))
        assert client.post("/api/v1/auth/logout").status_code == 403
