"""Single-worker Prometheus exposition with a closed set of low-cardinality dimensions."""

from collections import defaultdict
from contextvars import ContextVar
from threading import Lock
from typing import Literal

from app.agents.events import Execution

request_metrics: ContextVar["Metrics | None"] = ContextVar("metrics", default=None)


class Metrics:
    """Store process-local counters and latest probe results, never raw request data."""

    def __init__(self) -> None:
        self._samples: defaultdict[str, float] = defaultdict(float)
        self._lock = Lock()

    def _observe(self, name: str, seconds: float, labels: str = "") -> None:
        self._samples[name + "_count" + labels] += 1
        self._samples[name + "_sum" + labels] += seconds

    def http(self, api: bool, status: int, seconds: float) -> None:
        scope = "api" if api else "other"
        with self._lock:
            self._samples[f'http_requests_total{{scope="{scope}",status="{status // 100}xx"}}'] += 1
            self._observe("http_seconds", seconds, f'{{scope="{scope}"}}')

    def probe(self, started: bool, connected: bool) -> None:
        with self._lock:
            self._samples["database_up"] = int(connected)
            self._samples["ready"] = int(started and connected)

    def graph(self, trace: Execution, retry: bool, failed: bool) -> None:
        with self._lock:
            self._observe("workflow_seconds", trace.ms / 1000, f'{{route="{trace.route}"}}')
            self._samples["workflow_retries_total"] += int(retry)
            self._samples["workflow_failures_total"] += int(failed)
            for event in trace.events:
                self._samples[f'tool_total{{tool="{event.tool}",status="{event.status}"}}'] += 1

    def failure(self, source: Literal["provider", "question"]) -> None:
        with self._lock:
            self._samples[f'provider_failures_total{{source="{source}"}}'] += 1

    def render(self) -> str:
        with self._lock:
            return "".join(
                f"orchestrix_{key} {value}\n" for key, value in sorted(self._samples.items())
            )


def provider_failure(source: Literal["provider", "question"]) -> None:
    if metrics := request_metrics.get():
        metrics.failure(source)
