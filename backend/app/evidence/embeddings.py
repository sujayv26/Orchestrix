"""Local inference contract, bounds, and the approved CPU adapter."""

import re
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from hashlib import file_digest, sha256
from importlib import import_module
from math import isclose, isfinite, sqrt
from pathlib import Path
from threading import BoundedSemaphore
from typing import Protocol, TypeVar

from app.core.logging import logger

DIMENSIONS = 384
MODEL_ID = "BAAI/bge-small-en-v1.5"
MODEL_REVISION = "5c38ec7c405ec4b44b94cc5a9bb96e735b38267a"
_MODEL_DIGEST = "828e1496d7fabb79cfa4dcd84fa38625c0d3d21da474a00f08db0f559940cf35"
_TOKENIZER_DIGEST = "d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66"
_QUERY_PREFIX = "Represent this sentence for searching relevant passages: "
_MAX_TOKENS = 512
_CHUNK_TOKENS = 400
_OVERLAP_TOKENS = 60
_MAX_CHUNKS = 64
_PARAGRAPH = re.compile(r"\n[\t \r]*\n")
_T = TypeVar("_T")


class EmbeddingUnavailable(Exception):
    """Inference is unavailable, saturated, invalid, or over its deadline."""


@dataclass(frozen=True, slots=True)
class EmbeddingModel:
    name: str
    revision: str
    preprocessing: str


@dataclass(frozen=True, slots=True)
class ChunkVector:
    start: int
    end: int
    vector: tuple[float, ...] = field(repr=False)


class EmbeddingProvider(Protocol):
    @property
    def model(self) -> EmbeddingModel: ...

    def query(self, value: str) -> Sequence[float]: ...

    def passages(self, value: str) -> Sequence[ChunkVector]: ...


def unit_vector(values: Sequence[float]) -> tuple[float, ...]:
    """Reject malformed and incompatible vectors at the provider boundary."""
    if len(values) != DIMENSIONS or not all(isfinite(value) for value in values):
        raise EmbeddingUnavailable()
    if not isclose(sum(value * value for value in values), 1.0, abs_tol=1e-4):
        raise EmbeddingUnavailable()
    return tuple(values)


def passage_ranges(text: str, offsets: Sequence[tuple[int, int]]) -> list[tuple[int, int]]:
    """Split the original at model-token boundaries, preferring paragraph ends."""
    if any(not 0 <= start < end <= len(text) for start, end in offsets):
        raise EmbeddingUnavailable()
    ranges: list[tuple[int, int]] = []
    begin = 0
    while begin < len(offsets):
        stop = min(begin + _CHUNK_TOKENS, len(offsets))
        if stop < len(offsets):
            for boundary in range(stop, stop - _OVERLAP_TOKENS, -1):
                if _PARAGRAPH.search(text, offsets[boundary - 1][1], offsets[boundary][0]):
                    stop = boundary
                    break
        ranges.append((offsets[begin][0], offsets[stop - 1][1]))
        if len(ranges) > _MAX_CHUNKS:
            raise EmbeddingUnavailable()
        if stop == len(offsets):
            break
        begin = stop - _OVERLAP_TOKENS
    return ranges


class Embeddings:
    """Run one bounded inference job at a time and keep slow jobs out of DB transactions."""

    def __init__(self, provider: EmbeddingProvider) -> None:
        self.provider = provider
        self._slot = BoundedSemaphore(1)
        self._pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="orchestrix-embedding")

    def _run(self, operation: Callable[[], _T], seconds: float) -> _T:
        if not self._slot.acquire(blocking=False):
            raise EmbeddingUnavailable()
        try:
            job = self._pool.submit(operation)
        except RuntimeError:
            self._slot.release()
            raise EmbeddingUnavailable() from None
        job.add_done_callback(lambda _: self._slot.release())
        try:
            return job.result(timeout=seconds)
        except Exception as error:
            logger.warning("embedding.failed", extra={"exception_type": type(error).__name__})
            raise EmbeddingUnavailable() from None

    def query(self, value: str) -> tuple[float, ...]:
        return self._run(lambda: unit_vector(self.provider.query(value)), 5)

    def passages(self, value: str) -> tuple[ChunkVector, ...]:
        def compute() -> tuple[ChunkVector, ...]:
            chunks = self.provider.passages(value)
            if not 1 <= len(chunks) <= _MAX_CHUNKS:
                raise EmbeddingUnavailable()
            previous = -1
            for chunk in chunks:
                if not previous < chunk.start < chunk.end <= len(value):
                    raise EmbeddingUnavailable()
                unit_vector(chunk.vector)
                previous = chunk.start
            return tuple(chunks)

        return self._run(compute, 40)

    def close(self) -> None:
        self._pool.shutdown(wait=False, cancel_futures=True)


class LocalBGE:
    """Load the pinned graph and tokenizer from local files using CPU only."""

    model = EmbeddingModel(MODEL_ID, MODEL_REVISION, "bge-cls-v1-400-60")

    def __init__(self, directory: Path) -> None:
        self.directory = directory
        self._encode: Callable[[str, bool], tuple[float, ...]] | None = None
        self._offsets: Callable[[str], list[tuple[int, int]]] | None = None

    def _load(self) -> None:
        if self._encode is not None:
            return
        model_path = self.directory / "model.onnx"
        tokenizer_path = self.directory / "tokenizer.json"
        with model_path.open("rb") as graph:
            if file_digest(graph, "sha256").hexdigest() != _MODEL_DIGEST:
                raise EmbeddingUnavailable()
        tokenizer_bytes = tokenizer_path.read_bytes()
        if sha256(tokenizer_bytes).hexdigest() != _TOKENIZER_DIGEST:
            raise EmbeddingUnavailable()

        ort = import_module("onnxruntime")
        numpy = import_module("numpy")
        tokenizer = import_module("tokenizers").Tokenizer.from_str(tokenizer_bytes.decode())
        session_options = ort.SessionOptions()
        session_options.intra_op_num_threads = 2
        session_options.inter_op_num_threads = 1
        session = ort.InferenceSession(
            str(model_path), sess_options=session_options, providers=["CPUExecutionProvider"]
        )
        inputs = {item.name for item in session.get_inputs()}

        def offsets(value: str) -> list[tuple[int, int]]:
            tokenizer.no_truncation()
            return list(tokenizer.encode(value, add_special_tokens=False).offsets)

        def encode(value: str, is_query: bool) -> tuple[float, ...]:
            tokenizer.enable_truncation(max_length=_MAX_TOKENS)
            encoded = tokenizer.encode(f"{_QUERY_PREFIX}{value}" if is_query else value)
            feed = {
                name: numpy.asarray([values], dtype=numpy.int64)
                for name, values in (
                    ("input_ids", encoded.ids),
                    ("attention_mask", encoded.attention_mask),
                    ("token_type_ids", encoded.type_ids),
                )
                if name in inputs
            }
            raw = tuple(float(value) for value in session.run(None, feed)[0][0, 0])
            norm = sqrt(sum(value * value for value in raw))
            if norm <= 0 or not isfinite(norm):
                raise EmbeddingUnavailable()
            return tuple(value / norm for value in raw)

        self._offsets = offsets
        self._encode = encode

    def query(self, value: str) -> tuple[float, ...]:
        self._load()
        assert self._encode is not None
        return self._encode(value, True)

    def passages(self, value: str) -> list[ChunkVector]:
        self._load()
        assert self._encode is not None and self._offsets is not None
        return [
            ChunkVector(start, end, self._encode(value[start:end], False))
            for start, end in passage_ranges(value, self._offsets(value))
        ]
