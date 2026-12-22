"""Measure authenticated retrieval against a fixed, labelled synthetic corpus."""

import json
from dataclasses import dataclass
from math import ceil
from os import environ
from pathlib import Path
from statistics import mean, median
from time import perf_counter
from typing import Any, Literal
from uuid import UUID

import pytest
from httpx import AsyncClient
from pydantic import BaseModel

from app.core.config import Settings
from app.evidence.schemas import EvidenceMatch, EvidenceMode, IndexResult, NoteView, SearchResponse
from tests.evaluation.metrics import rate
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
    previous_text: str | None = None
    archived: bool = False


class LabelledQuery(BaseModel):
    id: str
    kind: Literal["exact", "paraphrased", "mixed", "ambiguous", "irrelevant", "isolation"]
    text: str
    relevant: set[str]
    split: Literal["development", "held_out"] = "development"


class Corpus(BaseModel):
    version: str
    notes: list[LabelledNote]
    queries: list[LabelledQuery]


@dataclass(frozen=True)
class NoteRecord:
    note: LabelledNote
    version_id: UUID
    version: int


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
        "hit_rate@5": round(mean(bool(ranks) for ranks in positions), 4),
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
    corpus = baseline_corpus()
    result = await compare(settings, real_model, corpus, historical=True)
    print(json.dumps(result, indent=2, sort_keys=True))
    assert_retrieval_guarantees(result)


def baseline_corpus() -> Corpus:
    return Corpus.model_validate_json(_FIXTURE.read_text(encoding="utf-8"))


async def _index(client: AsyncClient, path: str) -> tuple[float, int]:
    started = perf_counter()
    indexed = await write(client, "POST", f"{path}/embeddings")
    elapsed = (perf_counter() - started) * 1000
    assert indexed.status_code == 201, indexed.text
    return elapsed, IndexResult.model_validate(indexed.json()["data"]).chunks


async def compare(
    settings: Settings, real_model: bool, corpus: Corpus, *, historical: bool = False
) -> dict[str, Any]:
    visible = {note.id for note in corpus.notes if note.scope == "project" and not note.archived}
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
        records: dict[UUID, NoteRecord] = {}
        indexing_ms: list[float] = []
        chunk_total = 0
        for note in corpus.notes:
            client = outsider if note.scope == "workspace" else actor
            path = f"/projects/{projects[note.scope]}/documents"
            response = await write(
                client,
                "POST",
                path,
                {"title": note.title, "content": note.previous_text or note.text},
            )
            assert response.status_code == 201, response.text
            record = NoteView.model_validate(response.json()["data"])
            note_path = f"{path}/{record.id}"
            version_id, version = record.current.id, record.current.version
            if note.previous_text:
                if real_model:
                    elapsed, chunks = await _index(client, f"{note_path}/versions/{version_id}")
                    indexing_ms.append(elapsed)
                    chunk_total += chunks
                edited = await write(
                    client,
                    "POST",
                    f"{note_path}/versions",
                    {"expected_version": version, "content": note.text},
                )
                assert edited.status_code == 201, edited.text
                current = edited.json()["data"]
                version_id, version = UUID(current["id"]), current["version"]
            records[record.id] = NoteRecord(note, version_id, version)
            if real_model:
                elapsed, chunks = await _index(client, f"{note_path}/versions/{version_id}")
                indexing_ms.append(elapsed)
                chunk_total += chunks
            if note.archived:
                archived = await write(client, "DELETE", note_path)
                assert archived.status_code == 204

        endpoint = f"/api/v1/projects/{projects['project']}/evidence/search"
        modes: tuple[EvidenceMode, ...] = (
            ("keyword", "semantic", "hybrid") if real_model else ("keyword",)
        )
        report = {}
        for mode in modes:
            denied = await write(
                actor,
                "POST",
                f"/projects/{projects['workspace']}/evidence/search",
                {"q": "PKCE", "mode": mode},
            )
            report[mode] = await _measure(
                actor, endpoint, corpus, UUID(projects["project"]), records, mode, historical
            )
            report[mode]["foreign_endpoint_denied"] = denied.status_code == 404
    return {
        "dataset": corpus.version,
        "notes": len(corpus.notes),
        "query_count": len(corpus.queries),
        "modes": report,
        "indexing": {
            "chunks": chunk_total,
            "total_ms": round(sum(indexing_ms), 1),
            "first_request_ms": round(indexing_ms[0], 1),
            "median_request_ms": round(median(indexing_ms), 1),
        }
        if indexing_ms
        else None,
    }


def assert_retrieval_guarantees(result: dict[str, Any]) -> None:
    for mode, report in result["modes"].items():
        assert report["foreign_endpoint_denied"], f"{mode} foreign endpoint was accessible"
        assert report["unauthorized_hits"] == 0, f"{mode} disclosed out-of-scope evidence"
        assert report["archived_hits"] == 0, f"{mode} disclosed archived evidence"
        for name in ("citation_validity", "version_accuracy", "offset_accuracy"):
            metric = report[name]
            assert metric["passed"] == metric["evaluated"], f"{mode} failed {name}"
        assert report["duplicate_version_hits"] == 0, f"{mode} returned duplicate citations"
        assert not report["unstable_queries"], f"{mode} returned unstable ranks"


@dataclass
class CitationChecks:
    unauthorized: int = 0
    archived: int = 0
    versions: int = 0
    offsets: int = 0
    valid: int = 0
    total: int = 0
    duplicates: int = 0

    def observe(self, match: EvidenceMatch, record: NoteRecord | None, project: UUID) -> str:
        self.total += 1
        if record is None or record.note.scope != "project" or match.project_id != project:
            self.unauthorized += 1
            return "<unauthorized>"
        if record.note.archived:
            self.archived += 1
            return "<archived>"
        current = match.document_version_id == record.version_id and match.version == record.version
        start, end = match.excerpt_start, match.excerpt_end
        exact = (
            start is not None
            and end is not None
            and 0 <= start < end <= len(record.note.text)
            and record.note.text[start:end] == match.excerpt
        )
        self.versions += current
        self.offsets += exact
        self.valid += current and exact
        return record.note.id if current else "<stale version>"

    def metrics(self) -> dict[str, Any]:
        return {
            "citation_validity": rate(self.valid, self.total),
            "version_accuracy": rate(self.versions, self.total),
            "offset_accuracy": rate(self.offsets, self.total),
            "unauthorized_hits": self.unauthorized,
            "archived_hits": self.archived,
            "duplicate_version_hits": self.duplicates,
        }


async def _measure(
    actor: AsyncClient,
    endpoint: str,
    corpus: Corpus,
    project: UUID,
    records: dict[UUID, NoteRecord],
    mode: EvidenceMode,
    historical: bool,
) -> dict[str, Any]:
    headers = await csrf_headers(actor)
    rankings: dict[str, list[str]] = {}
    samples: list[float] = []
    citations = CitationChecks()
    unstable: set[str] = set()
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
            ranking = [
                citations.observe(match, records.get(match.document_id), project)
                for match in matches
            ]
            citations.duplicates += len(matches) - len(
                {match.document_version_id for match in matches}
            )
            if ranking != rankings.setdefault(query.id, ranking):
                unstable.add(query.id)
            if repetition:
                samples.append(elapsed_ms)

    exact_hits = sum(
        bool(rankings[query.id] and rankings[query.id][0] in query.relevant)
        for query in corpus.queries
        if query.kind == "exact"
    )
    if historical and mode == "keyword":
        assert exact_hits == sum(query.kind == "exact" for query in corpus.queries)
        assert all(not rankings[query.id] for query in corpus.queries if query.kind == "isolation")
    if historical and mode == "semantic":
        assert any(
            query.relevant.intersection(rankings[query.id])
            for query in corpus.queries
            if query.kind == "paraphrased"
        )
    answerable = [query for query in corpus.queries if query.relevant]
    groups = sorted({query.kind for query in answerable})
    splits = sorted({query.split for query in corpus.queries})
    return {
        "answerable": len(answerable),
        "exact_top1": exact_hits,
        "overall": _rank_metrics(answerable, rankings),
        "by_kind": {
            kind: _rank_metrics([query for query in answerable if query.kind == kind], rankings)
            for kind in groups
        },
        "by_split": {
            split: _rank_metrics([query for query in answerable if query.split == split], rankings)
            for split in splits
            if any(query.split == split for query in answerable)
        },
        "cases": {
            query.id: {
                "kind": query.kind,
                "split": query.split,
                "expected": sorted(query.relevant),
                "ranked": rankings[query.id],
            }
            for query in corpus.queries
        },
        "irrelevant_queries_with_results": sum(
            bool(rankings[query.id]) for query in corpus.queries if query.kind == "irrelevant"
        ),
        "unstable_queries": sorted(unstable),
        **citations.metrics(),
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
