"""Small, explicit aggregations shared by the evaluation profiles."""

from collections.abc import Sequence
from math import ceil
from statistics import median
from time import perf_counter


def elapsed_ms(started: float) -> float:
    return round((perf_counter() - started) * 1000, 3)


def latency(samples: Sequence[float]) -> dict[str, int | float | None]:
    if not samples:
        return {"samples": 0, "p50": None, "p95": None}
    return {
        "samples": len(samples),
        "p50": round(median(samples), 3),
        "p95": round(sorted(samples)[ceil(0.95 * len(samples)) - 1], 3),
    }


def rate(passed: int, evaluated: int) -> dict[str, int | float | None]:
    return {
        "passed": passed,
        "evaluated": evaluated,
        "rate": round(passed / evaluated, 4) if evaluated else None,
    }
