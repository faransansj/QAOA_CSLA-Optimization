"""Structural production manifest and explicitly synthetic fixtures."""

from __future__ import annotations

from collections import Counter

from .errors import InvalidModelError
from .models import (
    CharacterizedCircuit,
    CircuitManifest,
    DataOrigin,
    GateSpec,
    PhysicalMetrics,
)
from .registry import VariableRegistry

PRODUCTION_CATEGORY_COUNTS = {
    "XOR": (16, 2),
    "AND": (8, 3),
    "OR": (8, 3),
    "MUX": (5, 2),
    "BUFFER_CELL": (3, 3),
}
PRODUCTION_INSERTION_COUNT = 10
PRODUCTION_VARIABLE_COUNT = 109


def production_csla_manifest() -> CircuitManifest:
    """Return structure only; no unavailable NanGate values are invented."""
    gates: list[GateSpec] = []
    for kind, (gate_count, option_count) in PRODUCTION_CATEGORY_COUNTS.items():
        options = tuple(f"option_{number:02d}" for number in range(option_count))
        gates.extend(
            GateSpec(f"{kind.lower()}_{number:02d}", kind, options) for number in range(gate_count)
        )
    manifest = CircuitManifest(
        benchmark_id="csla4-nangate45-production",
        origin=DataOrigin.PRODUCTION,
        gates=tuple(gates),
        insertion_sites=tuple(f"buffer_site_{number:02d}" for number in range(10)),
        description=(
            "4-bit CSLA structural manifest. Physical NanGate/timing/power/area data is absent."
        ),
    )
    validate_production_structure(manifest)
    return manifest


def validate_production_structure(manifest: CircuitManifest) -> None:
    """Reject any drift from the documented 109-variable production structure."""
    if manifest.origin is not DataOrigin.PRODUCTION:
        raise InvalidModelError("production CSLA manifest must have PRODUCTION origin")
    expected_gates = tuple(
        GateSpec(
            f"{kind.lower()}_{number:02d}",
            kind,
            tuple(f"option_{option:02d}" for option in range(option_count)),
        )
        for kind, (gate_count, option_count) in PRODUCTION_CATEGORY_COUNTS.items()
        for number in range(gate_count)
    )
    expected_sites = tuple(
        f"buffer_site_{number:02d}" for number in range(PRODUCTION_INSERTION_COUNT)
    )
    if (
        manifest.benchmark_id != "csla4-nangate45-production"
        or manifest.gates != expected_gates
        or manifest.insertion_sites != expected_sites
    ):
        raise InvalidModelError(
            "production CSLA manifest identity does not match the specification"
        )
    gate_counts = Counter(gate.kind for gate in manifest.gates)
    option_counts = Counter((gate.kind, len(gate.options)) for gate in manifest.gates)
    expected_gate_counts = {kind: count for kind, (count, _) in PRODUCTION_CATEGORY_COUNTS.items()}
    expected_option_counts = {
        (kind, options): count for kind, (count, options) in PRODUCTION_CATEGORY_COUNTS.items()
    }
    if dict(gate_counts) != expected_gate_counts or dict(option_counts) != expected_option_counts:
        raise InvalidModelError("production CSLA gate/option category counts do not match manifest")
    if len(manifest.insertion_sites) != PRODUCTION_INSERTION_COUNT:
        raise InvalidModelError("production CSLA must have exactly 10 insertion variables")
    if manifest.variable_count != PRODUCTION_VARIABLE_COUNT:
        raise InvalidModelError("production CSLA must have exactly 109 variables")
    registry = VariableRegistry.from_manifest(manifest)
    if len(registry.variables) != PRODUCTION_VARIABLE_COUNT:
        raise InvalidModelError("production registry must have exactly 109 variables")


def synthetic_toy_benchmark() -> CharacterizedCircuit:
    """Return a tiny fixture with conspicuous non-physical synthetic values."""
    manifest = CircuitManifest(
        benchmark_id="SYNTHETIC-toy-3gate",
        origin=DataOrigin.SYNTHETIC,
        gates=(
            GateSpec("xor_00", "XOR", ("toy_slow", "toy_fast")),
            GateSpec("and_00", "AND", ("toy_small", "toy_large")),
            GateSpec("or_00", "OR", ("toy_low", "toy_high")),
        ),
        insertion_sites=("toy_buffer_site_00",),
        description="SYNTHETIC TOY fixture; values are invented for software tests only.",
    )
    units = (
        ("delay", "synthetic-unit"),
        ("dynamic_power", "synthetic-unit"),
        ("leakage_power", "synthetic-unit"),
        ("area", "synthetic-unit"),
    )
    data = {
        (gate.name, option): PhysicalMetrics(
            cell_name=f"SYNTHETIC::{gate.name}::{option}",
            delay=float(gate_index + option_index + 1),
            dynamic_power=float(option_index + 1),
            leakage_power=float(gate_index + 1) / 10,
            area=float(option_index + 1),
            source="SYNTHETIC GENERATED FIXTURE — NOT NANGATE DATA",
            units=units,
        )
        for gate_index, gate in enumerate(manifest.gates)
        for option_index, option in enumerate(gate.options)
    }
    return CharacterizedCircuit(manifest, data)
