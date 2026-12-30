"""Serve only the compiled React shell and public build outputs."""

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles


def mount_frontend(application: FastAPI, directory: Path) -> None:
    """Keep API misses, probes and retired bookmarks outside the SPA fallback."""
    application.mount("/assets", StaticFiles(directory=directory / "assets"), name="assets")

    @application.get("/orchestrix.svg", include_in_schema=False)
    def icon() -> FileResponse:
        return FileResponse(directory / "orchestrix.svg")

    @application.api_route("/", methods=["GET", "HEAD"], include_in_schema=False)
    @application.api_route(
        "/workspaces/{path:path}", methods=["GET", "HEAD"], include_in_schema=False
    )
    def shell() -> FileResponse:
        return FileResponse(directory / "index.html", headers={"Cache-Control": "no-cache"})
