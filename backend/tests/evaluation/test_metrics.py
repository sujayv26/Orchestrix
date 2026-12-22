"""Check denominator, nearest-rank percentile and failure classification rules."""

from typing import Literal

from _pytest.reports import TestReport

from tests.evaluation.dataset import load_dataset
from tests.evaluation.metrics import latency, rate
from tests.evaluation.runner import EvaluationReport


def test_metrics_are_explicit_for_small_samples_and_empty_denominators() -> None:
    assert rate(0, 0) == {"passed": 0, "evaluated": 0, "rate": None}
    assert rate(2, 3)["rate"] == 0.6667
    assert latency([]) == {"samples": 0, "p50": None, "p95": None}
    assert latency([30, 10, 20, 40]) == {"samples": 4, "p50": 25, "p95": 40}


def test_report_separates_security_failures_guardrails_and_quality_misses() -> None:
    dataset = load_dataset()
    report = EvaluationReport(dataset)
    outcomes: tuple[Literal["failed", "passed"], ...] = ("failed", "passed")
    for case, outcome in zip(dataset.regressions[:2], outcomes, strict=True):
        report.pytest_runtest_logreport(
            TestReport(
                nodeid=f"{case.node}[asyncio]",
                location=(case.node, 0, case.id),
                keywords={},
                outcome=outcome,
                longrepr="secret response body",
                when="call",
            )
        )
    data = report.document(exit_code=1, duration_ms=12)
    assert data["summary"]["security_failures"] == ["human-approval-once"]
    assert data["summary"]["case_outcomes"]["guardrail"]["passed"] == 1
    assert data["summary"]["planning_quality"]["all_labels_match"]["rate"] is None
    assert data["scenarios"][0]["failure"]["phase"] == "call"
    assert "secret response body" not in str(data)
