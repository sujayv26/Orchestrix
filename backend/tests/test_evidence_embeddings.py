"""Test the embedding boundary independently from any model download."""

from threading import Event

import pytest

from app.evidence.embeddings import (
    DIMENSIONS,
    ChunkVector,
    EmbeddingModel,
    Embeddings,
    EmbeddingUnavailable,
    passage_ranges,
    unit_vector,
)

_VECTOR = (1.0,) + (0.0,) * (DIMENSIONS - 1)


class FakeProvider:
    model = EmbeddingModel("fake", "test-v1", "whole-note")

    def query(self, value: str) -> tuple[float, ...]:
        return _VECTOR

    def passages(self, value: str) -> list[ChunkVector]:
        return [ChunkVector(0, len(value), _VECTOR)]


@pytest.mark.parametrize("values", [(1.0,), (0.0,) * DIMENSIONS, (float("nan"),) * DIMENSIONS])
def test_invalid_dimensions_nonfinite_values_and_invalid_norm_are_rejected(
    values: tuple[float, ...],
) -> None:
    with pytest.raises(EmbeddingUnavailable):
        unit_vector(values)


def test_identity_and_exact_unicode_offsets() -> None:
    text = "🙂Café\r\n\r\n" + "x " * 401
    offset = text.index("x")
    spans = [(0, 1), (1, 5), *((i, i + 1) for i in range(offset, len(text), 2))]
    ranges = passage_ranges(text, spans)
    assert len(ranges) == 2
    assert ranges[0][0] == 0 and ranges[0][1] > ranges[1][0]
    assert ranges[-1][1] == len(text.rstrip())
    provider = Embeddings(FakeProvider())
    try:
        assert provider.provider.model.revision == "test-v1"
        assert provider.query(text) == _VECTOR
        assert provider.passages(text) == (ChunkVector(0, len(text), _VECTOR),)
    finally:
        provider.close()


def test_timeout_does_not_free_the_inference_slot_until_the_job_finishes() -> None:
    provider = Embeddings(FakeProvider())
    released = Event()
    try:
        with pytest.raises(EmbeddingUnavailable):
            provider._run(lambda: released.wait(3), seconds=0.01)
        with pytest.raises(EmbeddingUnavailable):
            provider.query("too soon")
    finally:
        released.set()
        provider.close()
