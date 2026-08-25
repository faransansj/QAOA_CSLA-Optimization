"""Seeded SciPy optimization for exact and shot-based QAOA objectives."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum

import numpy as np
from scipy.optimize import minimize

from .errors import InvalidModelError
from .qaoa import QaoaCircuit
from .qubo import SparseQubo
from .sampling import (
    expected_energy,
    sample_local_shots,
    sample_statevector_exact,
    statevector_expected_energy,
)
from .solvers import SolverResult


class OptimizationMode(StrEnum):
    EXACT = "exact"
    SHOTS = "shots"


@dataclass(frozen=True, slots=True)
class OptimizationEvaluation:
    index: int
    restart: int
    parameters: tuple[float, ...]
    objective: float
    sampling_seed: int | None


@dataclass(frozen=True, slots=True)
class QaoaOptimizationResult:
    mode: OptimizationMode
    parameters: tuple[float, ...]
    optimization_estimate: float
    final_sample_expectation: float
    history: tuple[OptimizationEvaluation, ...]
    sample_result: SolverResult
    seed: int
    restarts: int

    @property
    def objective(self) -> float:
        """Backward-compatible name for the optimizer's estimate, not the final sample."""
        return self.optimization_estimate


Bound = tuple[float | None, float | None]


def _bounds(circuit: QaoaCircuit, gamma_bounds: Bound | None) -> tuple[Bound, ...]:
    gamma = (None, None) if gamma_bounds is None else gamma_bounds
    return tuple(gamma if index % 2 == 0 else (0.0, math.pi) for index in range(2 * circuit.reps))


def _initialization_ranges(
    circuit: QaoaCircuit, qubo: SparseQubo
) -> tuple[tuple[float, float], ...]:
    scale = max((abs(term.coefficient) for term in qubo.terms), default=1.0)
    gamma_high = 2.0 * math.pi / scale if scale > 0.0 else 2.0 * math.pi
    return tuple(
        (0.0, gamma_high) if index % 2 == 0 else (0.0, math.pi) for index in range(2 * circuit.reps)
    )


def _within(value: float, bound: Bound) -> bool:
    low, high = bound
    return (low is None or value >= low) and (high is None or value <= high)


def _truncate(result: SolverResult, top_k: int) -> SolverResult:
    samples = result.samples[:top_k]
    return SolverResult(
        result.solver,
        samples[0],
        samples,
        result.evaluations,
        result.seed,
        result.metadata,
    )


def optimize_qaoa(
    circuit: QaoaCircuit,
    qubo: SparseQubo,
    *,
    mode: OptimizationMode = OptimizationMode.EXACT,
    seed: int,
    restarts: int = 1,
    maxiter: int = 50,
    shots: int = 1_024,
    method: str = "COBYLA",
    initial_points: Sequence[Sequence[float]] | None = None,
    gamma_bounds: Bound | None = None,
    memory_limit_bytes: int = 1 << 30,
    force_statevector: bool = False,
    top_k: int = 10,
) -> QaoaOptimizationResult:
    """Optimize with unbounded gamma by default and separate final-sample evidence."""
    if not isinstance(mode, OptimizationMode):
        raise InvalidModelError("mode must be OptimizationMode.EXACT or OptimizationMode.SHOTS")
    if circuit.qubit_count != qubo.size:
        raise InvalidModelError("QAOA circuit and QUBO variable counts differ")
    if restarts <= 0 or maxiter <= 0 or shots <= 0 or top_k <= 0:
        raise InvalidModelError("restarts, maxiter, shots, and top_k must be positive")
    if initial_points is not None and len(initial_points) != restarts:
        raise InvalidModelError("initial_points must contain exactly one point per restart")
    if gamma_bounds is not None:
        low, high = gamma_bounds
        if (
            (low is not None and not math.isfinite(low))
            or (high is not None and not math.isfinite(high))
            or (low is not None and high is not None and low >= high)
        ):
            raise InvalidModelError("gamma_bounds must be finite ordered values or None")
    bounds = _bounds(circuit, gamma_bounds)
    initialization_ranges = _initialization_ranges(circuit, qubo)
    rng = np.random.default_rng(seed)
    history: list[OptimizationEvaluation] = []
    candidates: list[tuple[float, tuple[float, ...]]] = []

    for restart in range(restarts):
        if initial_points is None:
            initial = np.asarray(
                [rng.uniform(low, high) for low, high in initialization_ranges], dtype=float
            )
        else:
            initial = np.asarray(initial_points[restart], dtype=float)
        if initial.shape != (len(bounds),):
            raise InvalidModelError(f"restart {restart} must have {len(bounds)} parameters")
        if not np.all(np.isfinite(initial)) or any(
            not _within(float(value), bound) for value, bound in zip(initial, bounds, strict=True)
        ):
            raise InvalidModelError(f"restart {restart} parameters must be finite and in bounds")

        def objective(values: np.ndarray, restart_number: int = restart) -> float:
            parameters = tuple(float(value) for value in values)
            evaluation_index = len(history)
            sampling_seed = seed + evaluation_index if mode is OptimizationMode.SHOTS else None
            if mode is OptimizationMode.EXACT:
                value = statevector_expected_energy(
                    circuit,
                    parameters,
                    qubo,
                    memory_limit_bytes=memory_limit_bytes,
                    force=force_statevector,
                )
            else:
                sampled = sample_local_shots(
                    circuit,
                    parameters,
                    qubo,
                    shots=shots,
                    seed=seed + evaluation_index,
                    top_k=shots,
                    memory_limit_bytes=memory_limit_bytes,
                    force=force_statevector,
                )
                value = expected_energy(sampled)
            history.append(
                OptimizationEvaluation(
                    evaluation_index,
                    restart_number,
                    parameters,
                    value,
                    sampling_seed,
                )
            )
            return value

        optimized = minimize(
            objective,
            initial,
            method=method,
            bounds=bounds,
            options={"maxiter": maxiter},
        )
        parameters = tuple(float(value) for value in optimized.x)
        objective_value = float(optimized.fun)
        if not math.isfinite(objective_value) or any(
            not math.isfinite(value) for value in parameters
        ):
            raise InvalidModelError(f"restart {restart} produced a non-finite result")
        candidates.append((objective_value, parameters))

    best_objective, best_parameters = min(candidates, key=lambda item: (item[0], item[1]))
    if mode is OptimizationMode.EXACT:
        final_expectation = statevector_expected_energy(
            circuit,
            best_parameters,
            qubo,
            memory_limit_bytes=memory_limit_bytes,
            force=force_statevector,
        )
        final_sample = sample_statevector_exact(
            circuit,
            best_parameters,
            qubo,
            top_k=top_k,
            memory_limit_bytes=memory_limit_bytes,
            force=force_statevector,
        )
    else:
        full_final_sample = sample_local_shots(
            circuit,
            best_parameters,
            qubo,
            shots=shots,
            seed=seed + len(history),
            top_k=shots,
            memory_limit_bytes=memory_limit_bytes,
            force=force_statevector,
        )
        final_expectation = expected_energy(full_final_sample)
        final_sample = _truncate(full_final_sample, top_k)
    return QaoaOptimizationResult(
        mode,
        best_parameters,
        best_objective,
        final_expectation,
        tuple(history),
        final_sample,
        seed,
        restarts,
    )
