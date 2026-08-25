import os
from dataclasses import replace
from pathlib import Path

import pytest

from qaoa_circuit_opt.artifacts import (
    ArtifactBundle,
    build_run_bundle,
    load_bundle,
    load_prepared_bundle,
    load_preview_bundle,
    sample_payload,
)
from qaoa_circuit_opt.backends import FakeBackendAdapter
from qaoa_circuit_opt.errors import InvalidModelError, QcoError
from qaoa_circuit_opt.execution import PreparedBundle, transpile_preview
from qaoa_circuit_opt.ising import qubo_to_ising
from qaoa_circuit_opt.models import DataOrigin
from qaoa_circuit_opt.qaoa import build_qaoa_circuit
from qaoa_circuit_opt.qubo import SparseQubo
from qaoa_circuit_opt.solvers import SampleRecord, solve_exact
from qaoa_circuit_opt.workflows import build_synthetic_toy_qubo

NOTICE = "SYNTHETIC TOY artifact test — no physical data"


def complete_bundle() -> ArtifactBundle:
    qubo, _ = build_synthetic_toy_qubo()
    circuit = build_qaoa_circuit(qubo_to_ising(qubo), 1)
    prepared = PreparedBundle.create(qubo, circuit, (0.1, 0.2), shots=32)
    preview = transpile_preview(prepared, FakeBackendAdapter(7, seed=2), seed_transpiler=3)
    return build_run_bundle(
        workflow="direct",
        origin=DataOrigin.SYNTHETIC,
        notice=NOTICE,
        seed=9,
        config={"workflow": "direct", "seed": 9},
        qubo=qubo,
        result={"best": sample_payload(qubo_result(qubo))},
        prepared=prepared,
        preview=preview,
    )


def qubo_result(qubo: SparseQubo) -> SampleRecord:
    return solve_exact(qubo, max_variables=10).best


def test_bundle_contains_required_and_supported_qiskit_files_deterministically() -> None:
    first = complete_bundle()
    second = complete_bundle()

    names = {name for name, _ in first.files}
    assert {
        "config.json",
        "problem.json",
        "result.json",
        "run-manifest.json",
        "circuit.qpy",
        "prepared.json",
        "isa-circuit.qpy",
        "transpilation-preview.json",
    } <= names
    assert first.digest == second.digest
    assert first.checksums == second.checksums


def test_prepared_and_preview_objects_round_trip_from_verified_bundle(tmp_path: Path) -> None:
    directory = complete_bundle().write(tmp_path / "round-trip")
    _, qubo, prepared = load_prepared_bundle(directory)
    _, preview_qubo, preview_prepared, preview = load_preview_bundle(directory)
    assert qubo.digest == preview_qubo.digest
    assert prepared.digest == preview_prepared.digest == preview.prepared_digest


def test_written_bundle_verifies_and_detects_corruption(tmp_path: Path) -> None:
    bundle = complete_bundle()
    directory = bundle.write(tmp_path / "bundle")

    loaded = load_bundle(directory)
    assert loaded.digest == bundle.digest
    assert directory.stat().st_mode & 0o777 == 0o555
    result_path = directory / "result.json"
    os.chmod(result_path, 0o644)
    result_path.write_bytes(b"corrupt")
    with pytest.raises(QcoError, match="checksum mismatch"):
        load_bundle(directory)


def test_bundle_loader_rejects_unlisted_payloads(tmp_path: Path) -> None:
    directory = complete_bundle().write(tmp_path / "extra")
    directory.chmod(0o755)
    (directory / "unlisted.json").write_text("{}", encoding="utf-8")
    with pytest.raises(QcoError, match="payload set mismatch"):
        load_bundle(directory)


def test_bundle_loader_rejects_traversal_before_reading_payload(tmp_path: Path) -> None:
    directory = tmp_path / "bundle"
    directory.mkdir()
    (directory / "checksums.sha256").write_text(
        f"{'0' * 64}  ../outside.json\n",
        encoding="ascii",
    )
    with pytest.raises(QcoError, match="unsafe bundle file name"):
        load_bundle(directory)

    with pytest.raises(InvalidModelError, match="unsafe bundle file name"):
        ArtifactBundle.create(
            {
                "config.json": b"{}",
                "problem.json": b"{}",
                "result.json": b"{}",
                "run-manifest.json": b"{}",
                "checksums.sha256": b"reserved",
            }
        )


def test_in_memory_checksum_verification_detects_changed_bytes() -> None:
    bundle = complete_bundle()
    name, _ = bundle.files[0]
    changed = replace(bundle, files=((name, b"changed"), *bundle.files[1:]))
    with pytest.raises(QcoError, match="verification failed"):
        changed.verify()
