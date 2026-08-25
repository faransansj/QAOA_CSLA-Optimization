"""Deterministic classical baselines with a shared result interface."""

from __future__ import annotations

import math
import random
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from .errors import InvalidModelError, QcoError
from .qubo import SparseQubo
from .registry import VariableRegistry


class ExactSolveSizeError(QcoError):
    """Exact enumeration was blocked before allocating an oversized search."""


@dataclass(frozen=True, slots=True)
class SampleRecord:
    """One immutable evaluated assignment with optional sampling statistics."""

    bits: tuple[int, ...]
    energy: float
    count: int = 1
    probability: float | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "bits", tuple(self.bits))
        if any(bit not in (0, 1) for bit in self.bits):
            raise InvalidModelError("sample bits must be binary")
        if not math.isfinite(self.energy):
            raise InvalidModelError("sample energy must be finite")
        if self.count < 0:
            raise InvalidModelError("sample count must be non-negative")
        if self.probability is not None and (
            not math.isfinite(self.probability) or not 0.0 <= self.probability <= 1.0
        ):
            raise InvalidModelError("sample probability must be finite and between zero and one")


@dataclass(frozen=True, slots=True)
class SolverResult:
    """Common immutable result returned by classical and quantum solvers."""

    solver: str
    best: SampleRecord
    samples: tuple[SampleRecord, ...]
    evaluations: int
    seed: int | None
    metadata: tuple[tuple[str, str], ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "samples", tuple(self.samples))
        object.__setattr__(
            self,
            "metadata",
            tuple((str(key), str(value)) for key, value in self.metadata),
        )
        if not self.solver:
            raise InvalidModelError("solver name must be non-empty")
        if not self.samples or self.best not in self.samples:
            raise InvalidModelError("solver samples must contain the best sample")
        if self.evaluations <= 0:
            raise InvalidModelError("solver evaluations must be positive")
        if len({key for key, _ in self.metadata}) != len(self.metadata):
            raise InvalidModelError("solver metadata keys must be unique")


def _rank(records: Iterable[SampleRecord], top_k: int) -> tuple[SampleRecord, ...]:
    if top_k <= 0:
        raise InvalidModelError("top_k must be positive")
    best_by_bits: dict[tuple[int, ...], SampleRecord] = {}
    for record in records:
        previous = best_by_bits.get(record.bits)
        if previous is None or (record.energy, record.bits) < (previous.energy, previous.bits):
            best_by_bits[record.bits] = record
    return tuple(sorted(best_by_bits.values(), key=lambda item: (item.energy, item.bits))[:top_k])


def solve_exact(qubo: SparseQubo, *, max_variables: int = 24, top_k: int = 1) -> SolverResult:
    """Enumerate all assignments after checking an explicit variable limit."""
    if max_variables < 0 or top_k <= 0:
        raise InvalidModelError("max_variables must be non-negative and top_k must be positive")
    if qubo.size > max_variables:
        raise ExactSolveSizeError(
            f"exact solve blocked for {qubo.size} variables; limit is {max_variables}"
        )
    records = (
        SampleRecord(bits, qubo.evaluate(bits))
        for integer in range(1 << qubo.size)
        for bits in (tuple((integer >> index) & 1 for index in range(qubo.size)),)
    )
    ranked = _rank(records, top_k)
    return SolverResult("exact", ranked[0], ranked, 1 << qubo.size, None)


def _validate_registry(qubo: SparseQubo, registry: VariableRegistry) -> None:
    if qubo.variable_names != registry.names:
        raise InvalidModelError("QUBO variables must exactly match the registry")


def _default_feasible(registry: VariableRegistry) -> tuple[int, ...]:
    bits = [0] * len(registry.variables)
    for block in registry.one_hot_blocks:
        bits[block.indices[0]] = 1
    return tuple(bits)


def _random_feasible(registry: VariableRegistry, rng: random.Random) -> tuple[int, ...]:
    bits = [0] * len(registry.variables)
    blocked = {index for block in registry.one_hot_blocks for index in block.indices}
    for block in registry.one_hot_blocks:
        bits[rng.choice(block.indices)] = 1
    for index in range(len(bits)):
        if index not in blocked:
            bits[index] = rng.randrange(2)
    return tuple(bits)


def is_registry_feasible(bits: Sequence[int], registry: VariableRegistry) -> bool:
    """Check one-hot blocks and binary insertion variables."""
    return (
        len(bits) == len(registry.variables)
        and all(bit in (0, 1) for bit in bits)
        and all(
            sum(bits[index] for index in block.indices) == 1 for block in registry.one_hot_blocks
        )
    )


def structured_neighbors(
    bits: Sequence[int], registry: VariableRegistry
) -> tuple[tuple[int, ...], ...]:
    """Generate atomic one-hot swaps and ordinary non-block binary flips."""
    if not is_registry_feasible(bits, registry):
        raise InvalidModelError("structured moves require a feasible assignment")
    candidates: list[tuple[int, ...]] = []
    blocked: set[int] = set()
    for block in registry.one_hot_blocks:
        blocked.update(block.indices)
        selected = next(index for index in block.indices if bits[index] == 1)
        for candidate in block.indices:
            if candidate != selected:
                moved = list(bits)
                moved[selected] = 0
                moved[candidate] = 1
                candidates.append(tuple(moved))
    for index in range(len(bits)):
        if index not in blocked:
            moved = list(bits)
            moved[index] ^= 1
            candidates.append(tuple(moved))
    return tuple(candidates)


def _descent(
    qubo: SparseQubo, registry: VariableRegistry, start: tuple[int, ...]
) -> tuple[SampleRecord, int]:
    current = SampleRecord(start, qubo.evaluate(start))
    evaluations = 1
    while True:
        neighbors = structured_neighbors(current.bits, registry)
        evaluated = tuple(SampleRecord(bits, qubo.evaluate(bits)) for bits in neighbors)
        evaluations += len(evaluated)
        candidate = min(evaluated, key=lambda item: (item.energy, item.bits), default=current)
        if candidate.energy >= current.energy:
            return current, evaluations
        current = candidate


def solve_greedy(
    qubo: SparseQubo,
    registry: VariableRegistry,
    *,
    initial: Sequence[int] | None = None,
    top_k: int = 1,
) -> SolverResult:
    """Run deterministic best-improvement descent from a feasible assignment."""
    _validate_registry(qubo, registry)
    if top_k <= 0:
        raise InvalidModelError("top_k must be positive")
    start = tuple(initial) if initial is not None else _default_feasible(registry)
    if not is_registry_feasible(start, registry):
        raise InvalidModelError("greedy initial assignment must be feasible")
    best, evaluations = _descent(qubo, registry, start)
    ranked = _rank((best,), top_k)
    return SolverResult("greedy", ranked[0], ranked, evaluations, None)


def solve_simulated_annealing(
    qubo: SparseQubo,
    registry: VariableRegistry,
    *,
    seed: int,
    steps: int = 1_000,
    initial_temperature: float = 10.0,
    final_temperature: float = 0.01,
    top_k: int = 10,
) -> SolverResult:
    """Run seeded SA using only feasibility-preserving structured moves."""
    _validate_registry(qubo, registry)
    if (
        steps <= 0
        or top_k <= 0
        or not math.isfinite(initial_temperature)
        or not math.isfinite(final_temperature)
        or initial_temperature <= 0
        or final_temperature <= 0
    ):
        raise InvalidModelError("SA steps, top_k, and finite temperatures must be positive")
    rng = random.Random(seed)
    current = SampleRecord(_random_feasible(registry, rng), 0.0)
    current = SampleRecord(current.bits, qubo.evaluate(current.bits))
    visited = [current]
    for step in range(steps):
        fraction = step / max(steps - 1, 1)
        temperature = initial_temperature * (final_temperature / initial_temperature) ** fraction
        neighbors = structured_neighbors(current.bits, registry)
        if not neighbors:
            break
        bits = rng.choice(neighbors)
        candidate = SampleRecord(bits, qubo.evaluate(bits))
        delta = candidate.energy - current.energy
        if delta <= 0 or rng.random() < math.exp(-delta / temperature):
            current = candidate
        visited.append(current)
    ranked = _rank(visited, top_k)
    return SolverResult("simulated_annealing", ranked[0], ranked, len(visited), seed)


def solve_structured_local_search(
    qubo: SparseQubo,
    registry: VariableRegistry,
    *,
    seed: int,
    starts: int = 20,
    top_k: int = 10,
) -> SolverResult:
    """Run seeded multi-start descent with one-hot-preserving neighborhoods."""
    _validate_registry(qubo, registry)
    if starts <= 0 or top_k <= 0:
        raise InvalidModelError("starts and top_k must be positive")
    rng = random.Random(seed)
    minima: list[SampleRecord] = []
    evaluations = 0
    for start_number in range(starts):
        start = (
            _default_feasible(registry) if start_number == 0 else _random_feasible(registry, rng)
        )
        minimum, used = _descent(qubo, registry, start)
        minima.append(minimum)
        evaluations += used
    ranked = _rank(minima, top_k)
    return SolverResult("structured_local_search", ranked[0], ranked, evaluations, seed)
