"""Guarded local exact and shot-based QAOA sampling."""

from __future__ import annotations

import heapq
import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from qiskit.primitives import StatevectorSampler
from qiskit.quantum_info import Statevector

from .bit_order import basis_index_to_bits, counts_to_bits
from .errors import InvalidModelError, QcoError
from .qaoa import QaoaCircuit
from .qubo import SparseQubo
from .solvers import SampleRecord, SolverResult


class StatevectorMemoryError(QcoError):
    """Statevector execution was blocked before allocating unsafe memory."""


@dataclass(frozen=True, slots=True)
class StatevectorEstimate:
    qubits: int
    base_bytes: int
    estimated_bytes: int
    memory_limit_bytes: int
    working_memory_multiplier: int
    retained_records: int
    record_bytes: int


def estimate_statevector_memory(
    qubits: int,
    *,
    memory_limit_bytes: int = 1 << 30,
    working_memory_multiplier: int = 4,
    retained_records: int = 0,
    record_bytes: int = 512,
) -> StatevectorEstimate:
    """Conservatively estimate native arrays plus retained Python sample records."""
    if (
        qubits < 0
        or memory_limit_bytes <= 0
        or working_memory_multiplier <= 0
        or retained_records < 0
        or record_bytes <= 0
    ):
        raise InvalidModelError("memory estimate inputs must be positive (qubits may be zero)")
    states = 1 << qubits
    base = 16 * states
    # Include simulator amplitude copies, one float64 probability array, and Python records.
    estimated = base * working_memory_multiplier + 8 * states + retained_records * record_bytes
    return StatevectorEstimate(
        qubits,
        base,
        estimated,
        memory_limit_bytes,
        working_memory_multiplier,
        retained_records,
        record_bytes,
    )


def guard_statevector_memory(estimate: StatevectorEstimate, *, force: bool = False) -> None:
    """Block before statevector allocation unless the caller explicitly forces it."""
    if estimate.estimated_bytes > estimate.memory_limit_bytes and not force:
        raise StatevectorMemoryError(
            "statevector blocked: "
            f"qubits={estimate.qubits}, estimated_bytes={estimate.estimated_bytes}, "
            f"limit_bytes={estimate.memory_limit_bytes}; pass force=True only after review"
        )


def _validate_problem(circuit: QaoaCircuit, qubo: SparseQubo) -> None:
    if circuit.qubit_count != qubo.size:
        raise InvalidModelError("QAOA circuit and QUBO variable counts differ")


def _statevector_probabilities(circuit: QaoaCircuit, parameters: Sequence[float]) -> np.ndarray:
    state = Statevector.from_instruction(circuit.bind(parameters))
    return np.abs(np.asarray(state.data)) ** 2


def statevector_expected_energy(
    circuit: QaoaCircuit,
    parameters: Sequence[float],
    qubo: SparseQubo,
    *,
    memory_limit_bytes: int = 1 << 30,
    working_memory_multiplier: int = 4,
    force: bool = False,
) -> float:
    """Calculate the full exact expectation without retaining every basis-state record."""
    _validate_problem(circuit, qubo)
    estimate = estimate_statevector_memory(
        circuit.qubit_count,
        memory_limit_bytes=memory_limit_bytes,
        working_memory_multiplier=working_memory_multiplier,
    )
    guard_statevector_memory(estimate, force=force)
    probabilities = _statevector_probabilities(circuit, parameters)
    return float(
        sum(
            float(probability) * qubo.evaluate(basis_index_to_bits(index, qubo.size))
            for index, probability in enumerate(probabilities)
        )
    )


def sample_statevector_exact(
    circuit: QaoaCircuit,
    parameters: Sequence[float],
    qubo: SparseQubo,
    *,
    top_k: int = 10,
    memory_limit_bytes: int = 1 << 30,
    working_memory_multiplier: int = 4,
    force: bool = False,
    probability_tolerance: float = 1e-15,
) -> SolverResult:
    """Return the most probable exact outcomes, not a minimum-energy support oracle."""
    _validate_problem(circuit, qubo)
    if top_k <= 0 or not math.isfinite(probability_tolerance) or probability_tolerance < 0:
        raise InvalidModelError("top_k must be positive and tolerance finite and non-negative")
    retained = min(top_k, 1 << circuit.qubit_count)
    estimate = estimate_statevector_memory(
        circuit.qubit_count,
        memory_limit_bytes=memory_limit_bytes,
        working_memory_multiplier=working_memory_multiplier,
        retained_records=retained,
    )
    guard_statevector_memory(estimate, force=force)
    probabilities = _statevector_probabilities(circuit, parameters)
    heap: list[tuple[tuple[float, float, tuple[int, ...]], int, SampleRecord]] = []
    for index, probability_value in enumerate(probabilities):
        probability = float(probability_value)
        if probability <= probability_tolerance:
            continue
        bits = basis_index_to_bits(index, qubo.size)
        record = SampleRecord(bits, qubo.evaluate(bits), count=0, probability=probability)
        quality = (probability, -record.energy, tuple(-bit for bit in bits))
        entry = (quality, index, record)
        if len(heap) < top_k:
            heapq.heappush(heap, entry)
        elif quality > heap[0][0]:
            heapq.heapreplace(heap, entry)
    ranked = tuple(
        sorted(
            (entry[2] for entry in heap),
            key=lambda item: (-float(item.probability or 0.0), item.energy, item.bits),
        )
    )
    if not ranked:
        raise QcoError("statevector produced no probabilities above tolerance")
    return SolverResult(
        "qaoa_statevector_mode",
        ranked[0],
        ranked,
        1,
        None,
        (
            ("estimated_bytes", str(estimate.estimated_bytes)),
            ("selection", "highest_probability"),
        ),
    )


def sample_local_shots(
    circuit: QaoaCircuit,
    parameters: Sequence[float],
    qubo: SparseQubo,
    *,
    shots: int,
    seed: int,
    top_k: int = 10,
    memory_limit_bytes: int = 1 << 30,
    working_memory_multiplier: int = 4,
    force: bool = False,
) -> SolverResult:
    """Sample locally and return observed outcomes ranked by count/probability."""
    _validate_problem(circuit, qubo)
    if shots <= 0 or top_k <= 0:
        raise InvalidModelError("shots and top_k must be positive")
    estimate = estimate_statevector_memory(
        circuit.qubit_count,
        memory_limit_bytes=memory_limit_bytes,
        working_memory_multiplier=working_memory_multiplier,
        retained_records=min(shots, 1 << circuit.qubit_count),
    )
    guard_statevector_memory(estimate, force=force)
    measured = circuit.bind(parameters, measured=True)
    pub_result = StatevectorSampler(seed=seed).run([(measured,)], shots=shots).result()[0]
    normalized = counts_to_bits(pub_result.data.meas.get_counts(), qubo.size)
    records = tuple(
        SampleRecord(bits, qubo.evaluate(bits), count, count / shots)
        for bits, count in normalized.items()
    )
    ranked = tuple(sorted(records, key=lambda item: (-item.count, item.energy, item.bits))[:top_k])
    if not ranked:
        raise QcoError("local shot sampler produced no counts")
    return SolverResult(
        "qaoa_shots_mode",
        ranked[0],
        ranked,
        shots,
        seed,
        (
            ("estimated_bytes", str(estimate.estimated_bytes)),
            ("selection", "highest_count"),
        ),
    )


def expected_energy(result: SolverResult) -> float:
    """Calculate expectation from all probability-bearing records in a result."""
    optional_weights = tuple(record.probability for record in result.samples)
    if any(probability is None for probability in optional_weights):
        raise InvalidModelError("all sample records must contain probabilities")
    weights = tuple(
        float(probability) for probability in optional_weights if probability is not None
    )
    total = sum(weights)
    if total <= 0:
        raise InvalidModelError("sample probabilities must have positive mass")
    return (
        sum(
            record.energy * probability
            for record, probability in zip(result.samples, weights, strict=True)
        )
        / total
    )
