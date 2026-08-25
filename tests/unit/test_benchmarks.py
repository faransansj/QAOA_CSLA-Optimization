from collections import Counter
from dataclasses import replace

import pytest

from qaoa_circuit_opt import (
    DataOrigin,
    MissingBenchmarkDataError,
    VariableRegistry,
    production_csla_manifest,
    require_production_data,
    synthetic_toy_benchmark,
)
from qaoa_circuit_opt.benchmarks import validate_production_structure
from qaoa_circuit_opt.errors import InvalidModelError


def test_production_manifest_has_exact_documented_109_variable_structure() -> None:
    manifest = production_csla_manifest()
    registry = VariableRegistry.from_manifest(manifest)

    assert Counter(gate.kind for gate in manifest.gates) == {
        "XOR": 16,
        "AND": 8,
        "OR": 8,
        "MUX": 5,
        "BUFFER_CELL": 3,
    }
    assert Counter(
        variable.group.split("_")[0] for variable in registry.variables if variable.is_insertion
    ) == {"buffer": 10}
    assert len(manifest.gates) == 40
    assert len(registry.variables) == 109
    assert len(registry.one_hot_blocks) == 40


def test_production_validator_rejects_a_synthetic_origin() -> None:
    manifest = replace(
        production_csla_manifest(),
        origin=DataOrigin.SYNTHETIC,
        description="SYNTHETIC structure with the same shape",
    )

    with pytest.raises(InvalidModelError, match="PRODUCTION origin"):
        validate_production_structure(manifest)


def test_production_validator_rejects_renamed_structural_identity() -> None:
    manifest = production_csla_manifest()
    renamed_gate = replace(manifest.gates[0], name="renamed_xor")
    renamed = replace(manifest, gates=(renamed_gate, *manifest.gates[1:]))
    with pytest.raises(InvalidModelError, match="identity"):
        validate_production_structure(renamed)
    with pytest.raises(InvalidModelError, match="identity"):
        validate_production_structure(replace(manifest, benchmark_id="other-production"))


def test_production_loading_never_fills_missing_physical_data() -> None:
    manifest = production_csla_manifest()

    with pytest.raises(MissingBenchmarkDataError, match="real NanGate"):
        require_production_data(manifest, None)
    with pytest.raises(MissingBenchmarkDataError, match="PhysicalMetrics"):
        require_production_data(manifest, {("xor_00", "option_00"): object()})  # type: ignore[dict-item]
    all_fake_values = {
        (gate.name, option): object() for gate in manifest.gates for option in gate.options
    }
    with pytest.raises(MissingBenchmarkDataError, match="PhysicalMetrics"):
        require_production_data(manifest, all_fake_values)  # type: ignore[arg-type]


def test_toy_fixture_is_labeled_synthetic_at_every_data_boundary() -> None:
    benchmark = synthetic_toy_benchmark()

    assert benchmark.manifest.origin is DataOrigin.SYNTHETIC
    assert "SYNTHETIC" in benchmark.manifest.benchmark_id
    assert "SYNTHETIC" in benchmark.manifest.description
    assert all("SYNTHETIC" in item.cell_name for item in benchmark.characterization.values())
    assert all("SYNTHETIC" in item.source for item in benchmark.characterization.values())
