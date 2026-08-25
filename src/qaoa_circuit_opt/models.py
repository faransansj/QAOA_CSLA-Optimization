"""Immutable circuit and benchmark domain models."""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType

from .errors import InvalidModelError, MissingBenchmarkDataError


class DataOrigin(StrEnum):
    """Origin of benchmark data."""

    SYNTHETIC = "SYNTHETIC"
    PRODUCTION = "PRODUCTION"


@dataclass(frozen=True, slots=True)
class GateSpec:
    """A circuit decision site and its legal option labels."""

    name: str
    kind: str
    options: tuple[str, ...]

    def __post_init__(self) -> None:
        if not self.name or not self.kind or not self.options:
            raise InvalidModelError("gate name, kind, and options must be non-empty")
        if len(set(self.options)) != len(self.options):
            raise InvalidModelError(f"duplicate options for gate {self.name}")


@dataclass(frozen=True, slots=True)
class CircuitManifest:
    """Structural circuit description; it contains no fabricated physical values."""

    benchmark_id: str
    origin: DataOrigin
    gates: tuple[GateSpec, ...]
    insertion_sites: tuple[str, ...]
    description: str

    def __post_init__(self) -> None:
        names = tuple(gate.name for gate in self.gates)
        if len(set(names)) != len(names):
            raise InvalidModelError("gate names must be unique")
        if len(set(self.insertion_sites)) != len(self.insertion_sites):
            raise InvalidModelError("insertion site names must be unique")
        if self.origin is DataOrigin.SYNTHETIC and "SYNTHETIC" not in self.description.upper():
            raise InvalidModelError("synthetic manifests must be unmistakably labeled SYNTHETIC")

    @property
    def variable_count(self) -> int:
        return sum(len(gate.options) for gate in self.gates) + len(self.insertion_sites)


@dataclass(frozen=True, slots=True)
class PhysicalMetrics:
    """Measured or extracted values for one concrete production cell choice."""

    cell_name: str
    delay: float
    dynamic_power: float
    leakage_power: float
    area: float
    source: str
    units: tuple[tuple[str, str], ...]

    def __post_init__(self) -> None:
        values = (self.delay, self.dynamic_power, self.leakage_power, self.area)
        if not self.cell_name or not self.source:
            raise MissingBenchmarkDataError("cell_name and source are required")
        if any(not math.isfinite(value) or value < 0 for value in values):
            raise MissingBenchmarkDataError("physical metrics must be finite and non-negative")
        unit_keys = {key for key, value in self.units if value}
        required = {"delay", "dynamic_power", "leakage_power", "area"}
        if unit_keys != required:
            raise MissingBenchmarkDataError(
                f"physical metric units must be exactly {sorted(required)}"
            )


@dataclass(frozen=True, slots=True)
class CharacterizedCircuit:
    """A manifest paired with a complete, immutable characterization."""

    manifest: CircuitManifest
    characterization: Mapping[tuple[str, str], PhysicalMetrics]

    def __post_init__(self) -> None:
        copied = dict(self.characterization)
        if any(not isinstance(value, PhysicalMetrics) for value in copied.values()):
            raise MissingBenchmarkDataError(
                "every characterization value must be a validated PhysicalMetrics record"
            )
        expected = {(gate.name, option) for gate in self.manifest.gates for option in gate.options}
        missing = expected - copied.keys()
        extra = copied.keys() - expected
        if missing or extra:
            raise MissingBenchmarkDataError(
                f"characterization mismatch: missing={len(missing)}, extra={len(extra)}"
            )
        object.__setattr__(self, "characterization", MappingProxyType(copied))


def require_production_data(
    manifest: CircuitManifest,
    characterization: Mapping[tuple[str, str], PhysicalMetrics] | None,
) -> CharacterizedCircuit:
    """Construct a production benchmark only from complete real characterization."""
    if manifest.origin is not DataOrigin.PRODUCTION:
        raise InvalidModelError("require_production_data accepts only production manifests")
    if not characterization:
        raise MissingBenchmarkDataError(
            "production CSLA requires real NanGate cell, timing, power, area, "
            "units, and source data"
        )
    return CharacterizedCircuit(manifest, characterization)
