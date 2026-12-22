"""Measure authenticated retrieval against a fixed, labelled synthetic corpus."""

import json
from math import ceil
from os import environ
from pathlib import Path
from statistics import mean, median
from time import perf_counter
from typing import Literal
from uuid import UUID

import pytest
from httpx import AsyncClient
from pydantic import BaseModel

from app.core.config import Settings
from app.evidence.schemas import EvidenceMode, IndexResult, NoteView, SearchResponse
from tests.integration.api_helpers import (
    browser,
    create_project,
    create_workspace,
    csrf_headers,
    register_and_login,
    write,
)

_FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "retrieval_v1.json"
_K = 5
_REPETITIONS = 3


class LabelledNote(BaseModel):
    id: str
    scope: Literal["project", "sibling", "workspace"]
    title: str
    text: str


class LabelledQuery(BaseModel):
    id: str
    kind: Literal["exact", "paraphrased", "mixed", "ambiguous", "irrelevant", "isolation"]
    text: str
    relevant: set[str]


class Corpus(BaseModel):
    version: str
    notes: list[LabelledNote]
    queries: list[LabelledQuery]


def _rank_metrics(queries: list[LabelledQuery], rankings: dict[str, list[str]]) -> dict[str, float]:
    positions = [
        [rank for rank, note in enumerate(rankings[query.id], 1) if note in query.relevant]
        for query in queries
    ]
    return {
        "precision@5": round(mean(len(ranks) / _K for ranks in positions), 4),
        "recall@5": round(
            mean(
                len(ranks) / len(query.relevant)
                for ranks, query in zip(positions, queries, strict=True)
            ),
            4,
        ),
        "mrr@5": round(mean(1 / ranks[0] if ranks else 0 for ranks in positions), 4),
    }


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.mark.anyio
@pytest.mark.parametrize("real_model", [False, True], ids=["keyword", "real-model"])
async def test_retrieval_comparison(request: pytest.FixtureRequest, real_model: bool) -> None:
    settings: Settings
    if real_model:
        model = environ.get("ORCHESTRIX_REAL_EMBEDDING_DIR")
        if not model:
            pytest.skip("Set ORCHESTRIX_REAL_EMBEDDING_DIR to run the pinned BGE comparison.")
        settings = request.getfixturevalue("semantic_database")
        settings = settings.model_copy(update={"semantic_model_dir": Path(model)})
    else:
        settings = request.getfixturevalue("plan_database")
    corpus = Corpus.model_validate_json(_FIXTURE.read_text(encoding="utf-8"))
    visible = {note.id for note in corpus.notes if note.scope == "project"}
    assert len({note.id for note in corpus.notes}) == len(corpus.notes)
    assert len({query.id for query in corpus.queries}) == len(corpus.queries)
    assert all(query.relevant <= visible for query in corpus.queries)

    async with (
        browser(settings, log_level="WARNING") as actor,
        browser(settings, log_level="WARNING") as outsider,
    ):
        await register_and_login(actor)
        await register_and_login(outsider)
        workspace = await create_workspace(actor, "Retrieval benchmark workspace")
        private_workspace = await create_workspace(outsider, "Restricted benchmark workspace")
        projects = {
            "project": (await create_project(actor, workspace, "Visible retrieval corpus")).json()[
                "data"
            ]["id"],
            "sibling": (await create_project(actor, workspace, "Sibling retrieval corpus")).json()[
                "data"
            ]["id"],
            "workspace": (
                await create_project(outsider, private_workspace, "Restricted retrieval corpus")
            ).json()["data"]["id"],
        }
        note_labels: dict[UUID, str] = {}
        indexing_ms: list[float] = []
        chunk_total = 0
        for note in corpus.notes:
            client = outsider if note.scope == "workspace" else actor
            path = f"/projects/{projects[note.scope]}/documents"
            response = await write(
                client,
                "POST",
                path,
                {"title": note.title, "content": note.text},
            )
            assert response.status_code == 201, response.text
            record = NoteView.model_validate(response.json()["data"])
            note_labels[record.id] = note.id
            if real_model:
                started = perf_counter()
                indexed = await write(
                    client, "POST", f"{path}/{record.id}/versions/{record.current.id}/embeddings"
                )
                indexing_ms.append((perf_counter() - started) * 1000)
                assert indexed.status_code == 201, indexed.text
                chunk_total += IndexResult.model_validate(indexed.json()["data"]).chunks

        denied = await write(
            actor, "POST", f"/projects/{projects['workspace']}/evidence/search", {"q": "PKCE"}
        )
        assert denied.status_code == 404
        endpoint = f"/api/v1/projects/{projects['project']}/evidence/search"
        modes: tuple[EvidenceMode, ...] = (
            ("keyword", "semantic", "hybrid") if real_model else ("keyword",)
        )
        report = {
            mode: await _measure(actor, endpoint, corpus, visible, note_labels, mode)
            for mode in modes
        }
        print(
            json.dumps(
                {
                    "dataset": corpus.version,
                    "modes": report,
                    "indexing": {
                        "chunks": chunk_total,
                        "total_ms": round(sum(indexing_ms), 1),
                        "median_request_ms": round(median(indexing_ms), 1),
                    }
                    if indexing_ms
                    else None,
                },
                indent=2,
                sort_keys=True,
            )
        )


async def _measure(
    actor: AsyncClient,
    endpoint: str,
    corpus: Corpus,
    visible: set[str],
    note_labels: dict[UUID, str],
    mode: EvidenceMode,
) -> dict[str, object]:
    headers = await csrf_headers(actor)
    rankings: dict[str, list[str]] = {}
    samples: list[float] = []
    for repetition in range(_REPETITIONS + 1):
        for query in corpus.queries:
            started = perf_counter()
            response = await actor.post(
                endpoint, json={"q": query.text, "limit": _K, "mode": mode}, headers=headers
            )
            elapsed_ms = (perf_counter() - started) * 1000
            assert response.status_code == 200, response.text
            assert response.headers["X-Evidence-Retrieval"] == mode
            matches = SearchResponse.model_validate(response.json()).data
            ranking = [note_labels[match.document_id] for match in matches]
            assert set(ranking) <= visible and len(ranking) == len(set(ranking))
            assert ranking == rankings.setdefault(query.id, ranking)
            if repetition:
                samples.append(elapsed_ms)

    exact_hits = sum(
        bool(rankings[query.id] and rankings[query.id][0] in query.relevant)
        for query in corpus.queries
        if query.kind == "exact"
    )
    if mode == "keyword":
        assert exact_hits == sum(query.kind == "exact" for query in corpus.queries)
        assert all(not rankings[query.id] for query in corpus.queries if query.kind == "isolation")
    if mode == "semantic":
        assert any(
            query.relevant.intersection(rankings[query.id])
            for query in corpus.queries
            if query.kind == "paraphrased"
        )
    answerable = [query for query in corpus.queries if query.relevant]
    groups = sorted({query.kind for query in answerable})
    return {
        "answerable": len(answerable),
        "exact_top1": exact_hits,
        "overall": _rank_metrics(answerable, rankings),
        "by_kind": {
            kind: _rank_metrics([query for query in answerable if query.kind == kind], rankings)
            for kind in groups
        },
        "no_match_cases_with_results": [
            query.id for query in corpus.queries if not query.relevant and rankings[query.id]
        ],
        "rankings": rankings,
        "latency_ms": {
            "samples": len(samples),
            "p50": round(median(samples), 2),
            "p95": round(sorted(samples)[ceil(0.95 * len(samples)) - 1], 2),
        },
    }
