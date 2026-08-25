"""Typed YAML configuration for reproducible problem construction."""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

import yaml

from .errors import InvalidModelError
from .models import DataOrigin


@dataclass(frozen=True, slots=True)
class ProblemConfig:
    schema_version: int
    benchmark: str
    origin: DataOrigin
    one_hot_penalty: float
    seed: int
    notice: str

    def __post_init__(self) -> None:
        if self.schema_version != 1:
            raise InvalidModelError("unsupported config schema version")
        if not math.isfinite(self.one_hot_penalty) or self.one_hot_penalty <= 0:
            raise InvalidModelError("one_hot_penalty must be finite and positive")
        if self.origin is DataOrigin.SYNTHETIC and "SYNTHETIC" not in self.notice.upper():
            raise InvalidModelError("synthetic config notice must contain SYNTHETIC")


def load_problem_config(path: str | Path) -> ProblemConfig:
    """Load a small strict config without silently defaulting research inputs."""
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise InvalidModelError("config root must be a mapping")
    data = cast(dict[str, Any], raw)
    required = {"schema_version", "benchmark", "origin", "one_hot_penalty", "seed", "notice"}
    if set(data) != required:
        raise InvalidModelError(f"config keys must be exactly {sorted(required)}")
    try:
        return ProblemConfig(
            schema_version=int(data["schema_version"]),
            benchmark=str(data["benchmark"]),
            origin=DataOrigin(str(data["origin"])),
            one_hot_penalty=float(data["one_hot_penalty"]),
            seed=int(data["seed"]),
            notice=str(data["notice"]),
        )
    except (TypeError, ValueError) as error:
        raise InvalidModelError(f"invalid config value: {error}") from error
