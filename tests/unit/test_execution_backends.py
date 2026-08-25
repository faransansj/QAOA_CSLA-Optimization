from dataclasses import replace

import pytest
from qiskit.providers.fake_provider import GenericBackendV2

from qaoa_circuit_opt.backends import (
    BackendDescriptor,
    FakeBackendAdapter,
    IBMRuntimeAdapter,
    describe_backend,
    discover_ibm_backends,
)
from qaoa_circuit_opt.errors import InvalidModelError, QcoError
from qaoa_circuit_opt.execution import PreparedBundle, submit_preview, transpile_preview
from qaoa_circuit_opt.ising import qubo_to_ising
from qaoa_circuit_opt.qaoa import build_qaoa_circuit
from qaoa_circuit_opt.qubo import SparseQubo


def prepared_problem() -> PreparedBundle:
    qubo = SparseQubo.from_terms(("a", "b"), ((0, 0, -1.0), (0, 1, 2.0)))
    circuit = build_qaoa_circuit(qubo_to_ising(qubo), reps=1)
    return PreparedBundle.create(qubo, circuit, (0.2, 0.3), shots=32)


class SpyAdapter:
    def __init__(self) -> None:
        self._backend = GenericBackendV2(3, seed=4)
        self.calls = 0

    @property
    def compiler_backend(self) -> GenericBackendV2:
        return self._backend

    @property
    def descriptor(self) -> BackendDescriptor:
        return describe_backend(
            self._backend,
            provider="spy",
            simulator=False,
            hardware=True,
        )

    def submit(self, circuit: object, *, shots: int) -> str:
        self.calls += 1
        assert shots == 32
        return "spy-job-id"


def test_prepared_bundle_rejects_same_size_circuit_for_another_qubo() -> None:
    qubo_a = SparseQubo.from_terms(("a", "b"), ((0, 0, 1.0),))
    qubo_b = SparseQubo.from_terms(("a", "b"), ((1, 1, -2.0),))
    wrong_circuit = build_qaoa_circuit(qubo_to_ising(qubo_b), reps=1)
    with pytest.raises(InvalidModelError, match="does not encode"):
        PreparedBundle.create(qubo_a, wrong_circuit, (0.1, 0.2), shots=1)


def test_prepared_bundle_rejects_non_finite_parameters() -> None:
    qubo = SparseQubo.from_terms(("a",), ((0, 0, 1.0),))
    circuit = build_qaoa_circuit(qubo_to_ising(qubo), reps=1)
    with pytest.raises(InvalidModelError, match="finite"):
        PreparedBundle.create(qubo, circuit, (float("nan"), 0.1), shots=1)


def test_backend_descriptor_rejects_ambiguous_target_identity() -> None:
    with pytest.raises(InvalidModelError, match="unique and sorted"):
        BackendDescriptor("backend", "provider", 2, ("x", "cx", "x"), True, False, "0" * 64)
    with pytest.raises(InvalidModelError, match="both simulator and hardware"):
        BackendDescriptor("backend", "provider", 2, ("cx", "x"), True, True, "0" * 64)


def test_backend_target_digest_changes_with_seeded_instruction_properties() -> None:
    first = describe_backend(
        GenericBackendV2(3, seed=1), provider="fake", simulator=True, hardware=False
    )
    second = describe_backend(
        GenericBackendV2(3, seed=2), provider="fake", simulator=True, hardware=False
    )
    assert first.target_digest != second.target_digest
    assert first.digest != second.digest


def test_transpilation_preview_reports_target_metrics_and_stable_identity() -> None:
    prepared = prepared_problem()
    assert prepared.digest == prepared_problem().digest
    adapter = FakeBackendAdapter(3, seed=4)
    first = transpile_preview(prepared, adapter, optimization_level=1, seed_transpiler=12)
    second = transpile_preview(prepared, adapter, optimization_level=1, seed_transpiler=12)

    assert first.backend.digest == adapter.descriptor.digest
    assert first.metrics.depth > 0
    assert first.metrics.size > 0
    assert first.metrics.two_qubit_operations >= 1
    assert first.metrics.final_layout
    assert first.metrics == second.metrics
    assert first.digest == second.digest


def test_submission_is_dry_run_and_never_calls_adapter_without_confirmation() -> None:
    prepared = prepared_problem()
    adapter = SpyAdapter()
    preview = transpile_preview(prepared, adapter)

    receipt = submit_preview(prepared, preview, adapter)

    assert receipt.dry_run
    assert not receipt.submitted
    assert adapter.calls == 0
    assert "--confirm-hardware" in receipt.message

    with pytest.raises(QcoError, match="exact reviewed"):
        submit_preview(
            prepared,
            preview,
            adapter,
            confirm_hardware=True,
            reviewed_preview_digest="0" * 64,
        )
    assert adapter.calls == 0

    confirmed = submit_preview(
        prepared,
        preview,
        adapter,
        confirm_hardware=True,
        reviewed_preview_digest=preview.digest,
    )
    assert confirmed.job_id == "spy-job-id"
    assert adapter.calls == 1


def test_post_preview_input_change_invalidates_submission() -> None:
    prepared = prepared_problem()
    adapter = SpyAdapter()
    preview = transpile_preview(prepared, adapter)

    with pytest.raises(QcoError, match="bundle hash"):
        submit_preview(replace(prepared, shots=99), preview, adapter, confirm_hardware=True)
    assert adapter.calls == 0


class MockRuntimeService:
    def __init__(self) -> None:
        self.backends_called = 0
        self.items = [GenericBackendV2(3, seed=1), GenericBackendV2(2, seed=2)]

    def backend(self, name: str) -> GenericBackendV2:
        return next(item for item in self.items if item.name == name)

    def backends(self) -> list[GenericBackendV2]:
        self.backends_called += 1
        return list(self.items)


def test_ibm_discovery_and_runtime_submission_are_explicit_and_mocked(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service = MockRuntimeService()
    discovered = discover_ibm_backends(service)
    adapter = IBMRuntimeAdapter(service, "generic_backend_3q")
    prepared = prepared_problem()
    preview = transpile_preview(prepared, adapter)
    sampler_calls = 0

    class FakeJob:
        def job_id(self) -> str:
            return "mock-runtime-job"

    class FakeRuntimeSampler:
        def __init__(self, *, mode: object) -> None:
            assert mode is adapter.compiler_backend

        def run(self, pubs: object, *, shots: int) -> FakeJob:
            nonlocal sampler_calls
            sampler_calls += 1
            assert shots == 32
            return FakeJob()

    monkeypatch.setattr("qaoa_circuit_opt.backends.SamplerV2", FakeRuntimeSampler)

    assert [item.name for item in discovered] == ["generic_backend_2q", "generic_backend_3q"]
    assert service.backends_called == 1
    assert adapter.descriptor.hardware
    dry_run = submit_preview(prepared, preview, adapter)
    assert dry_run.dry_run
    assert sampler_calls == 0
    confirmed = submit_preview(
        prepared,
        preview,
        adapter,
        confirm_hardware=True,
        reviewed_preview_digest=preview.digest,
    )
    assert confirmed.job_id == "mock-runtime-job"
    assert sampler_calls == 1
