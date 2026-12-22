"""Check the evaluation fixture contract and regression references."""

import ast
from pathlib import Path

import pytest
from pydantic import ValidationError

from tests.evaluation.dataset import Dataset, load_dataset


def test_hand_labelled_dataset_is_reproducible_and_targets_real_tests() -> None:
    first = load_dataset()
    assert first == load_dataset()
    assert {"FR-06", "FR-07", "FR-08", "FR-09"} <= {
        requirement for case in first.planning for requirement in case.requirements
    }
    backend = Path(__file__).resolve().parents[2]
    for case in first.regressions:
        path, function = case.node.split("::")
        tree = ast.parse((backend / path).read_text(encoding="utf-8"))
        assert any(
            isinstance(node, ast.AsyncFunctionDef | ast.FunctionDef) and node.name == function
            for node in tree.body
        ), case.node


def test_dataset_rejects_duplicate_scenarios_and_unknown_evidence() -> None:
    data = load_dataset().model_dump()
    data["planning"].append(data["planning"][0])
    with pytest.raises(ValidationError, match="identifiers"):
        Dataset.model_validate(data)
    data["planning"].pop()
    data["planning"][0]["expected"]["evidence"] = ["unknown"]
    with pytest.raises(ValidationError, match="supplied synthetic notes"):
        Dataset.model_validate(data)
