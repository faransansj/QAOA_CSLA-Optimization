import math

import pytest

from qaoa_circuit_opt.bit_order import (
    basis_index_to_bits,
    bits_to_displayed,
    counts_to_bits,
    displayed_to_bits,
)
from qaoa_circuit_opt.errors import InvalidModelError
from qaoa_circuit_opt.ising import qubo_to_ising
from qaoa_circuit_opt.optimization import OptimizationMode, optimize_qaoa
from qaoa_circuit_opt.qaoa import QaoaCircuit, build_qaoa_circuit
from qaoa_circuit_opt.qubo import SparseQubo
from qaoa_circuit_opt.sampling import (
    StatevectorMemoryError,
    estimate_statevector_memory,
    expected_energy,
    guard_statevector_memory,
    sample_local_shots,
    sample_statevector_exact,
)


def small_problem() -> tuple[SparseQubo, QaoaCircuit]:
    qubo = SparseQubo.from_terms(("a", "b"), ((0, 0, -1.0), (1, 1, 0.5), (0, 1, 2.0)))
    return qubo, build_qaoa_circuit(qubo_to_ising(qubo), reps=1)


def test_constant_hamiltonian_binds_and_zero_qubit_qaoa_is_rejected() -> None:
    constant = SparseQubo.from_terms(("a", "b"), (), offset=3.0)
    qaoa = build_qaoa_circuit(qubo_to_ising(constant), reps=1)
    bound = qaoa.bind((123.0, 0.2))
    assert not bound.parameters
    with pytest.raises(InvalidModelError, match="at least one"):
        build_qaoa_circuit(qubo_to_ising(SparseQubo.from_terms((), ())), reps=1)


def test_parameter_order_cost_mixer_angles_and_measurement_isolation() -> None:
    qubo = SparseQubo.from_terms(("a", "b"), ((0, 0, 2.0), (0, 1, 4.0)))
    qaoa = build_qaoa_circuit(qubo_to_ising(qubo), reps=2)

    assert qaoa.parameter_names == ("gamma_0", "beta_0", "gamma_1", "beta_1")
    unmeasured = qaoa.circuit()
    measured = qaoa.circuit(measured=True)
    assert unmeasured.num_clbits == 0
    assert measured.num_clbits == 2
    assert unmeasured.count_ops()["rz"] == 4
    assert unmeasured.count_ops()["rzz"] == 2
    assert unmeasured.count_ops()["rx"] == 4
    assert any(
        instruction.operation.params and "gamma_0" in str(instruction.operation.params[0])
        for instruction in unmeasured.data
    )
    bound = qaoa.bind((0.3, 0.4, 0.0, 0.0))
    rz_angles = [
        float(item.operation.params[0]) for item in bound.data if item.operation.name == "rz"
    ]
    rzz_angles = [
        float(item.operation.params[0]) for item in bound.data if item.operation.name == "rzz"
    ]
    rx_angles = [
        float(item.operation.params[0]) for item in bound.data if item.operation.name == "rx"
    ]
    assert rz_angles[:2] == pytest.approx([-1.2, -0.6])
    assert rzz_angles[0] == pytest.approx(0.6)
    assert rx_angles[:2] == pytest.approx([0.8, 0.8])


def test_endianness_round_trips_counts_and_basis_indices() -> None:
    bits = (1, 0, 1, 1)
    assert bits_to_displayed(bits) == "1101"
    assert displayed_to_bits("1101", 4) == bits
    assert basis_index_to_bits(13, 4) == bits
    assert counts_to_bits({"1 101": 2, "1101": 3}, 4) == {bits: 5}
    with pytest.raises(InvalidModelError, match="non-negative"):
        counts_to_bits({"1101": -1}, 4)


def test_exact_statevector_proposal_selects_probability_mode_not_energy_oracle() -> None:
    qubo = SparseQubo.from_terms(
        ("a", "b", "c"),
        ((0, 0, -3.0), (1, 1, 0.7), (2, 2, 1.2), (0, 1, 2.1)),
    )
    qaoa = build_qaoa_circuit(qubo_to_ising(qubo), reps=1)
    result = sample_statevector_exact(qaoa, (0.37, 0.81), qubo, top_k=8)
    assert result.best.probability == max(sample.probability or 0.0 for sample in result.samples)
    assert dict(result.metadata)["selection"] == "highest_probability"


def test_exact_and_seeded_shot_samplers_share_energy_records() -> None:
    qubo, qaoa = small_problem()
    exact = sample_statevector_exact(qaoa, (0.0, 0.0), qubo, top_k=4)
    shot_first = sample_local_shots(
        qaoa,
        (0.0, 0.0),
        qubo,
        shots=256,
        seed=22,
        top_k=256,
    )
    shot_second = sample_local_shots(
        qaoa,
        (0.0, 0.0),
        qubo,
        shots=256,
        seed=22,
        top_k=256,
    )

    expected_uniform = sum(qubo.evaluate(bits) for bits in ((0, 0), (1, 0), (0, 1), (1, 1))) / 4
    assert expected_energy(exact) == pytest.approx(expected_uniform)
    assert shot_first == shot_second
    assert sum(item.count for item in shot_first.samples) == 256


def test_statevector_guard_blocks_oversized_runs_before_allocation() -> None:
    estimate = estimate_statevector_memory(30, memory_limit_bytes=1 << 30)
    assert estimate.base_bytes == 16 * (1 << 30)
    with pytest.raises(StatevectorMemoryError, match="force=True"):
        guard_statevector_memory(estimate)
    guard_statevector_memory(estimate, force=True)
    assert estimate_statevector_memory(24).estimated_bytes > 1 << 30
    assert estimate_statevector_memory(109).estimated_bytes > 1 << 100

    production_sized = SparseQubo.from_terms(tuple(f"x_{index}" for index in range(109)), ())
    circuit = build_qaoa_circuit(qubo_to_ising(production_sized), reps=1)
    with pytest.raises(StatevectorMemoryError, match="qubits=109"):
        sample_statevector_exact(circuit, (0.0, 0.0), production_sized)
    with pytest.raises(StatevectorMemoryError, match="qubits=109"):
        sample_local_shots(
            circuit,
            (0.0, 0.0),
            production_sized,
            shots=1,
            seed=0,
        )


def test_scale_sensitive_gamma_is_not_clipped_to_two_pi() -> None:
    qubo = SparseQubo.from_terms(("x",), ((0, 0, 0.001),))
    qaoa = build_qaoa_circuit(qubo_to_ising(qubo), reps=1)
    gamma = math.pi / 0.002
    result = optimize_qaoa(
        qaoa,
        qubo,
        seed=1,
        maxiter=4,
        initial_points=((gamma, 3.0 * math.pi / 4.0),),
        top_k=2,
    )
    assert result.history[0].parameters[0] > 2.0 * math.pi
    assert result.history[0].objective == pytest.approx(0.0, abs=1e-12)


def test_optimizer_rejects_ambiguous_modes_and_invalid_restart_points() -> None:
    qubo, qaoa = small_problem()
    with pytest.raises(InvalidModelError, match="mode must be"):
        optimize_qaoa(qaoa, qubo, mode="exact", seed=1)  # type: ignore[arg-type]
    with pytest.raises(InvalidModelError, match="finite and in bounds"):
        optimize_qaoa(
            qaoa,
            qubo,
            seed=1,
            initial_points=((float("nan"), 0.2),),
        )


def test_scipy_exact_and_shot_modes_record_deterministic_histories() -> None:
    qubo, qaoa = small_problem()
    exact = optimize_qaoa(
        qaoa,
        qubo,
        mode=OptimizationMode.EXACT,
        seed=5,
        maxiter=5,
        initial_points=((0.1, 0.2),),
        top_k=4,
    )
    shot_first = optimize_qaoa(
        qaoa,
        qubo,
        mode=OptimizationMode.SHOTS,
        seed=8,
        maxiter=4,
        shots=64,
        initial_points=((0.1, 0.2),),
    )
    shot_second = optimize_qaoa(
        qaoa,
        qubo,
        mode=OptimizationMode.SHOTS,
        seed=8,
        maxiter=4,
        shots=64,
        initial_points=((0.1, 0.2),),
    )

    assert exact.history
    assert math.isfinite(exact.objective)
    assert exact.parameters == exact.history[-1].parameters or len(exact.history) > 1
    assert shot_first.history == shot_second.history
    assert shot_first.parameters == shot_second.parameters
    assert shot_first.optimization_estimate == shot_second.optimization_estimate
    assert shot_first.final_sample_expectation == expected_energy(shot_first.sample_result)
    assert all(item.sampling_seed is not None for item in shot_first.history)
