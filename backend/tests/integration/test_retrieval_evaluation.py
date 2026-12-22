"""Evaluate the additive retrieval corpus with lifecycle and citation checks."""

import sys
from collections.abc import Callable
from dataclasses import asdict
from os import environ
from pathlib import Path
from uuid import uuid4

import pytest
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.engine import Engine

from app.core.config import Settings
from app.evidence.embeddings import LocalBGE
from app.evidence.schemas import EvidenceMatch
from tests.evaluation.dataset import FIXTURES
from tests.integration.test_retrieval_baseline import (
    CitationChecks,
    Corpus,
    LabelledNote,
    LabelledQuery,
    NoteRecord,
    _rank_metrics,
    assert_retrieval_guarantees,
    baseline_corpus,
    compare,
)


class Extension(Corpus):
    base_version: str


def extended_corpus() -> Corpus:
    base = baseline_corpus()
    delta = Extension.model_validate_json(
        (FIXTURES / "retrieval_v2_extension.json").read_text(encoding="utf-8")
    )
    if delta.base_version != base.version:
        raise ValueError("The retrieval extension targets a different frozen baseline")
    return Corpus(
        version=delta.version,
        notes=[*base.notes, *delta.notes],
        queries=[*base.queries, *delta.queries],
    )


def test_extension_preserves_historical_labels_and_marks_held_out_queries() -> None:
    baseline, extended = baseline_corpus(), extended_corpus()
    assert extended.notes[: len(baseline.notes)] == baseline.notes
    assert extended.queries[: len(baseline.queries)] == baseline.queries
    assert len(extended.notes) == len({note.id for note in extended.notes}) == 20
    assert len(extended.queries) == len({query.id for query in extended.queries}) == 30
    assert sum(query.split == "held_out" for query in extended.queries) == 10


def test_ranking_uses_fixed_k_and_citations_distinguish_lifecycle_and_scope() -> None:
    label = LabelledQuery(id="q", kind="exact", text="café", relevant={"note", "other"})
    assert _rank_metrics([label], {"q": ["unrelated", "note"]}) == {
        "precision@5": 0.2,
        "recall@5": 0.5,
        "mrr@5": 0.5,
        "hit_rate@5": 1.0,
    }
    source = LabelledNote(id="note", title="Unicode", scope="project", text="🧪 café")
    document, version, project = uuid4(), uuid4(), uuid4()
    current = NoteRecord(source, version, 2)
    match = EvidenceMatch(
        project_id=project,
        document_id=document,
        document_title=source.title,
        document_version_id=version,
        version=2,
        excerpt_start=2,
        excerpt_end=6,
        excerpt="café",
    )
    checks = CitationChecks()
    assert checks.observe(match, current, project) == "note"
    assert (
        checks.observe(match.model_copy(update={"version": 1}), current, project)
        == "<stale version>"
    )
    checks.observe(match.model_copy(update={"excerpt_start": 1}), current, project)
    checks.observe(
        match, NoteRecord(source.model_copy(update={"archived": True}), version, 2), project
    )
    checks.observe(match, current, uuid4())
    result = checks.metrics()
    assert result["version_accuracy"]["passed"] == result["offset_accuracy"]["passed"] == 2
    assert result["citation_validity"]["passed"] == 1
    assert result["archived_hits"] == result["unauthorized_hits"] == 1


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


class EmbeddingResources(BaseModel):
    artifact_bytes: int
    linux_process_peak_rss_mib: float | None


def embedding_resources(directory: Path) -> EmbeddingResources:
    peak = None
    if sys.platform == "linux":
        import resource

        peak = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)
    return EmbeddingResources(
        artifact_bytes=sum(
            (directory / name).stat().st_size for name in ("model.onnx", "tokenizer.json")
        ),
        linux_process_peak_rss_mib=peak,
    )


@pytest.mark.anyio
@pytest.mark.parametrize("real_model", [False, True], ids=["keyword", "real-model"])
async def test_extended_retrieval(
    request: pytest.FixtureRequest,
    record_property: Callable[[str, object], None],
    real_model: bool,
) -> None:
    directory = None
    settings: Settings
    if real_model:
        model = environ.get("ORCHESTRIX_REAL_EMBEDDING_DIR")
        if not model:
            message = "Set ORCHESTRIX_REAL_EMBEDDING_DIR to the pinned local BGE model directory."
            if environ.get("ORCHESTRIX_REQUIRE_SEMANTIC_TESTS") == "1":
                pytest.fail(message)
            pytest.skip(message)
        directory = Path(model)
        settings = request.getfixturevalue("semantic_database")
        settings = settings.model_copy(update={"semantic_model_dir": directory})
    else:
        settings = request.getfixturevalue("plan_database")
    engine: Engine = request.getfixturevalue("plan_engine")
    with engine.connect() as db:
        postgres = db.scalar(text("SHOW server_version"))
        vector = db.scalar(text("SELECT extversion FROM pg_extension WHERE extname='vector'"))
    result = await compare(settings, real_model, extended_corpus())
    result["postgresql"] = postgres
    result["pgvector"] = vector
    result["embedding"] = (
        {"model": asdict(LocalBGE.model), "resources": embedding_resources(directory).model_dump()}
        if directory is not None
        else None
    )
    record_property("retrieval", result)
    assert_retrieval_guarantees(result)
