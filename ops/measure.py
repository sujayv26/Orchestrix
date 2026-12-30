"""Short sequential and two-reader sample. Loopback Compose only."""

import asyncio
import os
from statistics import median
from time import perf_counter

import httpx

from app.core.config import Settings
from app.seed import _fixture_id

BASE = "http://127.0.0.1:8081"
ORIGIN = "http://127.0.0.1:18055"
ROOT = "/api/v1/projects/" + str(_fixture_id("project:ecommerce"))


async def measure():
    settings = Settings()
    if (
        settings.environment != "testing"
        or not settings.portfolio_demo
        or settings.database_host != "db"
    ):
        raise SystemExit("Use the local demo Compose stack.")
    async with httpx.AsyncClient(base_url=BASE, trust_env=False) as client:
        csrf = (await client.get("/api/v1/auth/csrf")).json()["csrf_token"]
        headers = {"Origin": ORIGIN, "X-CSRF-Token": csrf}
        (
            await client.post(
                "/api/v1/auth/login",
                headers=headers,
                json={
                    "email": "manager@orchestrix.invalid",
                    "password": os.environ["DEMO_OWNER_PASSWORD"],
                },
            )
        ).raise_for_status()
        headers["X-CSRF-Token"] = (await client.get("/api/v1/auth/csrf")).json()[
            "csrf_token"
        ]

        async def timed(path):
            start = perf_counter()
            if path.endswith("/search"):
                response = await client.post(
                    ROOT + path, headers=headers, json={"q": "OAuth"}
                )
            else:
                response = await client.get(ROOT + path)
            response.raise_for_status()
            data = response.json()["data"]
            if not data or (path == "/reports" and not data["evidence"]):
                raise RuntimeError("No fixture results")
            return (perf_counter() - start) * 1000

        for path, readers in [("/graph", 2), ("/evidence/search", 1), ("/reports", 1)]:
            if path == "/reports":
                # Respect the existing per-actor 30/minute integration verification limit.
                await asyncio.sleep(61)
            await timed(path)
            samples = []
            for _ in range(20 // readers):
                samples.extend(
                    await asyncio.gather(*(timed(path) for _ in range(readers)))
                )
            print(
                f"{path} n=20 readers={readers} median={median(samples):.1f} ms p95={sorted(samples)[18]:.1f} ms"
            )
        (await client.post("/api/v1/auth/logout", headers=headers)).raise_for_status()


asyncio.run(measure())
