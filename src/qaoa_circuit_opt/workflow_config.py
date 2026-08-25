"""Strict YAML configuration for direct, scaling, and hybrid protocols."""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

import yaml

from .errors import InvalidModelError
from .models import DataOrigin
from .workflows import ProposalMethod


@dataclass(frozen=True, slots=True)
class WorkflowConfig:
    schema_version: int
    workflow: str
    benchmark: str
    origin: DataOrigin
    notice: str
    seed: int
    one_hot_penalty: float
    exact_max_variables: int
    sa_steps: int
    local_starts: int
    scaling_sizes: tuple[int, ...]
    hybrid_iterations: int
    hybrid_active_size: int
    hybrid_methods: tuple[ProposalMethod, ...]
    qaoa_reps: int
    qaoa_shots: int
    qaoa_maxiter: int

    def __post_init__(self) -> None:
        if self.schema_version != 1 or self.workflow not in {"direct", "scaling", "hybrid"}:
            raise InvalidModelError("unsupported workflow config schema or workflow")
        if not self.benchmark or not self.notice:
            raise InvalidModelError("workflow benchmark and notice must be non-empty")
        if self.origin is DataOrigin.SYNTHETIC and "SYNTHETIC" not in self.notice.upper():
            raise InvalidModelError("synthetic workflow config must be labeled SYNTHETIC")
        if not math.isfinite(self.one_hot_penalty) or self.one_hot_penalty <= 0:
            raise InvalidModelError("one_hot_penalty must be finite and positive")
        positive = (
            self.exact_max_variables,
            self.sa_steps,
            self.local_starts,
            self.hybrid_iterations,
            self.hybrid_active_size,
            self.qaoa_reps,
            self.qaoa_shots,
            self.qaoa_maxiter,
        )
        if any(value <= 0 for value in positive):
            raise InvalidModelError("workflow solver budgets must be positive")
        if len(set(self.scaling_sizes)) != len(self.scaling_sizes) or any(
            size <= 0 for size in self.scaling_sizes
        ):
            raise InvalidModelError("scaling_sizes must contain unique positive values")
        if self.workflow == "scaling" and not self.scaling_sizes:
            raise InvalidModelError("scaling workflow requires scaling_sizes")
        if self.workflow == "hybrid" and not self.hybrid_methods:
            raise InvalidModelError("hybrid workflow requires hybrid_methods")


_DEFAULTS: dict[str, object] = {
    "exact_max_variables": 24,
    "sa_steps": 500,
    "local_starts": 10,
    "scaling_sizes": (),
    "hybrid_iterations": 6,
    "hybrid_active_size": 4,
    "hybrid_methods": ("random", "exact", "sa"),
    "qaoa_reps": 1,
    "qaoa_shots": 128,
    "qaoa_maxiter": 12,
}
_REQUIRED = {
    "schema_version",
    "workflow",
    "benchmark",
    "origin",
    "notice",
    "seed",
    "one_hot_penalty",
}


def load_workflow_config(path: str | Path) -> WorkflowConfig:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise InvalidModelError("workflow config root must be a mapping")
    supplied = cast(dict[str, Any], raw)
    allowed = _REQUIRED | set(_DEFAULTS)
    if not _REQUIRED <= set(supplied) or not set(supplied) <= allowed:
        raise InvalidModelError("workflow config has missing or unknown keys")
    data = {**_DEFAULTS, **supplied}
    try:
        return WorkflowConfig(
            int(data["schema_version"]),
            str(data["workflow"]),
            str(data["benchmark"]),
            DataOrigin(str(data["origin"])),
            str(data["notice"]),
            int(data["seed"]),
            float(data["one_hot_penalty"]),
            int(data["exact_max_variables"]),
            int(data["sa_steps"]),
            int(data["local_starts"]),
            tuple(int(value) for value in data["scaling_sizes"]),
            int(data["hybrid_iterations"]),
            int(data["hybrid_active_size"]),
            tuple(ProposalMethod(str(value)) for value in data["hybrid_methods"]),
            int(data["qaoa_reps"]),
            int(data["qaoa_shots"]),
            int(data["qaoa_maxiter"]),
        )
    except (TypeError, ValueError) as error:
        raise InvalidModelError(f"invalid workflow config value: {error}") from error
