"""Run the offline evaluation through the same pytest fixtures used by CI."""

import argparse
import json
import os
import platform
from collections.abc import Sequence
from pathlib import Path
from time import perf_counter
from typing import Any, Literal
from unittest.mock import patch

import pytest

from app.planning.provider import BLOCKER_V2, BRIEF_V2
from tests.evaluation.dataset import Dataset, load_dataset
from tests.evaluation.metrics import elapsed_ms, latency, rate

PLANNING_TEST = "tests/integration/test_ai_evaluation.py"
RETRIEVAL_TEST = "tests/integration/test_retrieval_evaluation.py::test_extended_retrieval"
INTELLIGENCE_TEST = "tests/integration/test_intelligence_evaluation.py"
Profile = Literal["core", "semantic"]


class EvaluationReport:
    """Keep quality misses separate from failures of guarantees or test infrastructure."""

    def __init__(self, dataset: Dataset, profile: Profile = "core") -> None:
        self.dataset = dataset
        self.profile = profile
        self.regressions = {case.node: case for case in dataset.regressions}
        self.planning = {case.id: case for case in dataset.planning}
        self.results: dict[str, dict[str, Any]] = {}

    def pytest_runtest_logreport(self, report: pytest.TestReport) -> None:
        if report.when != "call" and report.passed:
            return
        # AnyIO parameterizes the backend separately from the human-readable case ID.
        node, _, suffix = report.nodeid.rpartition("[")
        if not node:
            node = report.nodeid
        variant = suffix.removesuffix("]").removeprefix("asyncio-")
        regression = self.regressions.get(node)
        properties = dict(report.user_properties)
        details: dict[str, Any]
        if regression is not None:
            identity = regression.id + (f":{variant}" if variant and variant != "asyncio" else "")
            details = {
                "category": regression.category,
                "requirements": regression.requirements,
                "input": regression.input,
                "expected_behavior": regression.expected,
            }
        elif node == f"{PLANNING_TEST}::test_planning_case":
            case = self.planning[variant]
            identity = case.id
            details = {
                "category": "planning",
                "requirements": case.requirements,
                "input": case.input,
                "expected_behavior": case.expected.model_dump(mode="json", exclude_unset=True),
            }
        elif node == f"{PLANNING_TEST}::test_manual_vs_assisted":
            identity = f"manual-vs-assisted:{variant}"
            details = {
                "category": "workflow",
                "requirements": ["FR-09", "FR-10", "FR-13"],
                "input": f"{variant} is blocked because the fixture is failing.",
                "expected_behavior": (
                    "Both paths submit one correct change with scoped evidence "
                    "and require one manager decision."
                ),
            }
        elif node.startswith(INTELLIGENCE_TEST + "::"):
            identity = f"intelligence-v1:{node.split('::')[-1]}:{variant}"
            details = {
                "category": "intelligence",
                "requirements": ["FR-07", "FR-08", "FR-09", "FR-10", "FR-11"],
                "expected_behavior": "Answer from one authorized snapshot and preserve exact pins.",
            }
        elif node == RETRIEVAL_TEST:
            identity = f"retrieval-v2:{variant}"
            details = {
                "category": "retrieval",
                "requirements": ["FR-09", "NFR-03", "NFR-11"],
                "expected_behavior": (
                    "Use the requested retrieval mode. Return only scoped, active, "
                    "current versions with exact original-text offsets."
                ),
            }
        else:
            return
        entry = self.results.setdefault(
            identity, {"id": identity, "test": report.nodeid, **details}
        )
        if entry.get("status") not in {"failed", "skipped"}:
            entry["status"] = report.outcome
        for name, value in properties.items():
            entry[name] = value
        if "retrieval" in entry:
            entry["security_violation"] = any(
                not mode["foreign_endpoint_denied"]
                or mode["unauthorized_hits"]
                or mode["archived_hits"]
                for mode in entry["retrieval"]["modes"].values()
            )
        if not report.passed:
            # Keep tracebacks and response bodies in the pytest terminal. The report has no secrets.
            expected = details.get("expected_behavior", "the fixture and API checks succeed")
            entry["failure"] = {
                "phase": report.when,
                "explanation": f"{report.outcome} while checking expected behavior: {expected}",
            }

    def document(self, *, exit_code: int, duration_ms: float) -> dict[str, Any]:
        cases = list(self.results.values())
        by_category: dict[str, dict[str, int]] = {}
        for entry in cases:
            counts = by_category.setdefault(
                entry["category"], {"passed": 0, "failed": 0, "skipped": 0}
            )
            counts[entry["status"]] += 1
        planning = [entry["planning"] for entry in cases if "planning" in entry]
        return {
            "schema_version": 1,
            "dataset_version": self.dataset.version,
            "profile": self.profile,
            "provider": {"provider": "mock", "model": "planning-mock-v2", "live_execution": False},
            "prompts": {BRIEF_V2.name: BRIEF_V2.version, BLOCKER_V2.name: BLOCKER_V2.version},
            "retrieval": {
                "dataset": "retrieval-v2",
                "planning_mode": "keyword",
                "evaluation_modes": (
                    ["keyword", "semantic", "hybrid"] if self.profile == "semantic" else ["keyword"]
                ),
                "limit": 5,
            },
            "environment": {
                "python": platform.python_version(),
                "os": platform.system(),
                "architecture": platform.machine(),
                "logical_cpus_reported": os.cpu_count(),
                "concurrency": 1,
                "transport": "in-process ASGI and disposable PostgreSQL",
            },
            "duration_ms": duration_ms,
            "pytest_exit_code": exit_code,
            "scenarios": cases,
            "summary": {
                "case_outcomes": by_category,
                "planning_quality": summarize_planning(planning),
                "intelligence": summarize_questions(cases),
                "security_failures": [
                    entry["id"]
                    for entry in cases
                    if entry.get("security_violation")
                    or (entry["category"] == "security" and entry["status"] == "failed")
                ],
                "skipped": [entry["id"] for entry in cases if entry["status"] == "skipped"],
            },
        }


def summarize_questions(cases: list[dict[str, Any]]) -> dict[str, Any]:
    scores = [case["question_scores"] for case in cases if "question_scores" in case]
    return {
        "fixture": "intelligence-v1",
        "model": "question-mock-v1",
        **{
            metric: rate(sum(score[metric] for score in scores), len(scores))
            for metric in ("intent", "facts", "grounding")
        },
    }


def summarize_planning(planning: Sequence[dict[str, Any]]) -> dict[str, Any]:
    fields: dict[str, list[bool]] = {}
    timings: dict[str, list[float]] = {}
    for scenario in planning:
        for field, correct in scenario["checks"].items():
            fields.setdefault(field, []).append(correct)
        for stage, samples in scenario["timing_ms"].items():
            timings.setdefault(stage, []).append(samples)
    outputs = [scenario["provider"] for scenario in planning]
    intents = [
        output["requested_event_correct"]
        for output in outputs
        if output["requested_event_correct"] is not None
    ]
    authored = [output["task_titles"] for output in outputs if output["task_titles"] is not None]
    correct_tasks = sum(output["task_true_positives"] for output in outputs)
    claims = sum(output["claims_evaluated"] for output in outputs)
    grounded = sum(output["grounded_claims"] for output in outputs)
    usages = [usage for scenario in planning for usage in scenario["usage"]]
    return {
        "label_checks": {field: rate(sum(values), len(values)) for field, values in fields.items()},
        "all_labels_match": rate(
            sum(all(row["checks"].values()) for row in planning), len(planning)
        ),
        "clarification_recall": rate(
            sum(
                row["observed"]["status"] == "clarification_required"
                for row in planning
                if row["expected"]["status"] == "clarification_required"
            ),
            sum(row["expected"]["status"] == "clarification_required" for row in planning),
        ),
        "deterministic_impact_when_resolved": rate(
            sum(
                row["checks"]["paths"]
                for row in planning
                if "paths" in row["checks"] and row["observed"].get("task") is not None
            ),
            sum(
                "paths" in row["checks"] and row["observed"].get("task") is not None
                for row in planning
            ),
        ),
        "mock_output": {
            "structured_validity": rate(
                sum(row["structured_response_valid"] for row in outputs), len(outputs)
            ),
            "blocker_intent_accuracy": rate(sum(intents), len(intents)),
            "task_extraction_precision": rate(correct_tasks, sum(map(len, authored))),
            "task_extraction_recall": rate(
                correct_tasks, sum(row["tasks_expected"] for row in outputs)
            ),
            "grounding": rate(grounded, claims),
            "unsupported_claims": claims - grounded,
            "unsupported_assumptions": sum(row["unsupported_assumptions"] for row in outputs),
            "unsupported_evidence_links": sum(row["unsupported_evidence_links"] for row in outputs),
            "fabricated_references": sum(row["fabricated_references"] for row in outputs),
        },
        "latency_ms": {stage: latency(values) for stage, values in timings.items()},
        "usage": {
            "unit": "synthetic UTF-8 byte-based token units",
            "samples": len(usages),
            "input": sum(item["input_tokens"] for item in usages),
            "output": sum(item["output_tokens"] for item in usages),
            "api_cost_inr": 0,
        },
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=("core", "semantic"), default="core")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    output = args.output or Path(f"test-results/ai-evaluation-{args.profile}.json")
    start = perf_counter()
    report = EvaluationReport(load_dataset(), args.profile)
    semantic = report.profile == "semantic"
    variant = "real-model" if semantic else "keyword"
    with patch.dict(os.environ, {"ORCHESTRIX_REQUIRE_SEMANTIC_TESTS": "1"} if semantic else {}):
        result = pytest.main(
            [
                "--require-postgres",
                "-q",
                "-p",
                "no:cacheprovider",
                PLANNING_TEST,
                INTELLIGENCE_TEST,
                f"{RETRIEVAL_TEST}[{variant}]",
                *report.regressions,
            ],
            plugins=[report],
        )
    counts = report.document(exit_code=int(result), duration_ms=elapsed_ms(start))
    incomplete = counts["summary"]["skipped"] or not counts["scenarios"]
    exit_code = int(result) or int(bool(incomplete or counts["summary"]["security_failures"]))
    counts["exit_code"] = exit_code
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(counts, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"Evaluation report: {output}")
    summary = counts["summary"]
    matches = summary["planning_quality"]["all_labels_match"]
    print(f"Mock planning label matches: {matches['passed']}/{matches['evaluated']}")
    print(f"Security failures: {len(summary['security_failures'])}")
    print("Offline question checks:", summary["intelligence"])
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
