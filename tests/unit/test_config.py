from pathlib import Path

import pytest

from qaoa_circuit_opt.config import load_problem_config
from qaoa_circuit_opt.errors import InvalidModelError
from qaoa_circuit_opt.models import DataOrigin
from qaoa_circuit_opt.workflow_config import load_workflow_config

ROOT = Path(__file__).parents[2]


def test_typed_config_loads_without_hidden_defaults() -> None:
    config = load_problem_config(ROOT / "configs" / "toy-synthetic.yaml")
    assert config.origin is DataOrigin.SYNTHETIC
    assert config.seed == 7
    assert config.one_hot_penalty == 30.0


@pytest.mark.parametrize("penalty", [".nan", ".inf", "-.inf", "0"])
def test_config_rejects_non_finite_or_non_positive_penalty(tmp_path: Path, penalty: str) -> None:
    path = tmp_path / "bad-penalty.yaml"
    path.write_text(
        "schema_version: 1\nbenchmark: x\norigin: SYNTHETIC\n"
        f"one_hot_penalty: {penalty}\nseed: 1\nnotice: SYNTHETIC\n",
        encoding="utf-8",
    )
    with pytest.raises(InvalidModelError, match="finite and positive"):
        load_problem_config(path)


def test_workflow_config_is_typed_and_rejects_invalid_budgets(tmp_path: Path) -> None:
    valid = load_workflow_config(ROOT / "configs" / "scaling-synthetic.yaml")
    assert valid.origin is DataOrigin.SYNTHETIC
    assert valid.scaling_sizes == (2, 4, 6, 7)

    path = tmp_path / "invalid-workflow.yaml"
    path.write_text(
        "schema_version: 1\nworkflow: scaling\nbenchmark: SYNTHETIC-x\n"
        "origin: SYNTHETIC\nnotice: SYNTHETIC invalid fixture\nseed: 1\n"
        "one_hot_penalty: .nan\nscaling_sizes: [2, 2]\n",
        encoding="utf-8",
    )
    with pytest.raises(InvalidModelError, match="finite and positive"):
        load_workflow_config(path)


def test_config_rejects_unknown_keys(tmp_path: Path) -> None:
    path = tmp_path / "bad.yaml"
    path.write_text(
        "schema_version: 1\nbenchmark: x\norigin: SYNTHETIC\n"
        "one_hot_penalty: 1\nseed: 1\nnotice: SYNTHETIC\nextra: no\n",
        encoding="utf-8",
    )
    with pytest.raises(InvalidModelError, match="keys must be exactly"):
        load_problem_config(path)
