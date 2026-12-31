"""Protect the boundary between React routing and API failures."""

from pathlib import Path

from fastapi.testclient import TestClient

from app.api.frontend import mount_frontend
from app.core.config import Settings
from app.main import create_app


def test_shell(tmp_path: Path) -> None:
    assets = tmp_path / "assets"
    assets.mkdir()
    (assets / "bundle.js").write_text("bundle")
    (tmp_path / "index.html").write_text("shell")
    app = create_app(Settings(environment="testing", database_password=None))
    mount_frontend(app, tmp_path)
    with TestClient(app) as client:
        assert client.get("/").text == "shell"
        assert client.get("/workspaces/x/projects/y/audit").text == "shell"
        assert client.get("/assets/bundle.js").text == "bundle"
        assert client.get("/app", follow_redirects=False).status_code == 303
        for path in ("/api/v1/unknown", "/assets/missing", "/.env", "/app/missing"):
            assert client.get(path).status_code == 404
        assert client.post("/workspaces/x").status_code == 405
