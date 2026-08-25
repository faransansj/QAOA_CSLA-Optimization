"""Reusable direct, nested-scaling, and hybrid optimization workflows."""

from __future__ import annotations

import random
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol

from .benchmarks import synthetic_toy_benchmark
from .encoding import encode_one_hot
from .errors import InvalidModelError
from .ising import qubo_to_ising
from .optimization import OptimizationMode, optimize_qaoa
from .qaoa import build_qaoa_circuit
from .qubo import RestrictedQubo, SparseQubo
from .registry import VariableRegistry
from .solvers import (
    SampleRecord,
    SolverResult,
    is_registry_feasible,
    solve_exact,
    solve_greedy,
    solve_simulated_annealing,
    solve_structured_local_search,
)


@dataclass(frozen=True, slots=True)
class DirectWorkflowResult:
    qubo: SparseQubo
    registry: VariableRegistry
    exact: SolverResult
    greedy: SolverResult
    simulated_annealing: SolverResult
    local_search: SolverResult

    @property
    def best(self) -> SampleRecord:
        return min(
            (
                self.exact.best,
                self.greedy.best,
                self.simulated_annealing.best,
                self.local_search.best,
            ),
            key=lambda item: (item.energy, item.bits),
        )


@dataclass(frozen=True, slots=True)
class ScalingPoint:
    requested_size: int
    active_indices: tuple[int, ...]
    restricted_qubo_digest: str
    restricted_result: SolverResult
    lifted: SampleRecord


@dataclass(frozen=True, slots=True)
class ScalingWorkflowResult:
    baseline: SampleRecord
    points: tuple[ScalingPoint, ...]

    @property
    def best(self) -> SampleRecord:
        return min(
            (self.baseline, *(point.lifted for point in self.points)),
            key=lambda item: (item.energy, item.bits),
        )


class ProposalMethod(StrEnum):
    RANDOM = "random"
    EXACT = "exact"
    SA = "sa"
    QAOA = "qaoa"


class ProposalProvider(Protocol):
    """Boundary allowing a local QAOA optimizer to propose reduced assignments."""

    def propose(self, qubo: SparseQubo, *, seed: int) -> SolverResult: ...


@dataclass(frozen=True, slots=True)
class LocalQaoaProposalProvider:
    """Exact-statevector local QAOA implementation of the proposal boundary."""

    reps: int = 1
    maxiter: int = 12
    top_k: int = 10

    def propose(self, qubo: SparseQubo, *, seed: int) -> SolverResult:
        circuit = build_qaoa_circuit(qubo_to_ising(qubo), self.reps)
        optimized = optimize_qaoa(
            circuit,
            qubo,
            mode=OptimizationMode.EXACT,
            seed=seed,
            maxiter=self.maxiter,
            top_k=self.top_k,
        )
        return optimized.sample_result


@dataclass(frozen=True, slots=True)
class HybridStep:
    iteration: int
    method: ProposalMethod
    active_indices: tuple[int, ...]
    before_energy: float
    proposed_energy: float
    repaired_energy: float
    accepted: bool
    proposed_bits: tuple[int, ...]
    repaired_bits: tuple[int, ...]
    result_bits: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class HybridWorkflowResult:
    initial: SampleRecord
    best: SampleRecord
    steps: tuple[HybridStep, ...]
    seed: int


def build_synthetic_toy_qubo(
    *, one_hot_penalty: float = 30.0
) -> tuple[SparseQubo, VariableRegistry]:
    """Build a visibly synthetic objective from the bundled synthetic metrics."""
    benchmark = synthetic_toy_benchmark()
    registry = VariableRegistry.from_manifest(benchmark.manifest)
    constraint = encode_one_hot(registry, one_hot_penalty)
    coefficients: defaultdict[tuple[int, int], float] = defaultdict(float)
    for term in constraint.terms:
        coefficients[(term.i, term.j)] += term.coefficient
    for variable in registry.variables:
        if variable.is_insertion:
            coefficients[(variable.index, variable.index)] += 0.75
            continue
        metrics = benchmark.characterization[(variable.group, variable.option)]
        # Synthetic scalarization only; no physical meaning or unit conversion is claimed.
        value = (
            metrics.delay
            + 0.5 * metrics.dynamic_power
            + metrics.leakage_power
            + 0.25 * metrics.area
        )
        coefficients[(variable.index, variable.index)] += value
    return (
        SparseQubo.from_terms(
            registry.names,
            ((i, j, value) for (i, j), value in coefficients.items()),
            constraint.offset,
        ),
        registry,
    )


def _require_registry_match(qubo: SparseQubo, registry: VariableRegistry) -> None:
    if qubo.variable_names != registry.names:
        raise InvalidModelError("QUBO variables must exactly match the registry")


def run_direct_workflow(
    qubo: SparseQubo,
    registry: VariableRegistry,
    *,
    seed: int,
    exact_max_variables: int = 24,
    sa_steps: int = 1_000,
    local_starts: int = 20,
    top_k: int = 10,
) -> DirectWorkflowResult:
    """Run comparable classical baselines through their shared interfaces."""
    _require_registry_match(qubo, registry)
    return DirectWorkflowResult(
        qubo,
        registry,
        solve_exact(qubo, max_variables=exact_max_variables, top_k=top_k),
        solve_greedy(qubo, registry, top_k=top_k),
        solve_simulated_annealing(
            qubo,
            registry,
            seed=seed,
            steps=sa_steps,
            top_k=top_k,
        ),
        solve_structured_local_search(
            qubo,
            registry,
            seed=seed,
            starts=local_starts,
            top_k=top_k,
        ),
    )


def nested_active_subsets(qubo: SparseQubo, sizes: Sequence[int]) -> tuple[tuple[int, ...], ...]:
    """Rank variables once by coefficient activity, then return nested prefixes."""
    supplied = tuple(sizes)
    normalized = tuple(sorted(supplied))
    if (
        not normalized
        or len(set(normalized)) != len(normalized)
        or normalized[0] <= 0
        or normalized[-1] > qubo.size
    ):
        raise InvalidModelError("active subset sizes must be unique values in [1, qubo.size]")
    activity = [0.0] * qubo.size
    for term in qubo.terms:
        activity[term.i] += abs(term.coefficient)
        if term.j != term.i:
            activity[term.j] += abs(term.coefficient)
    ranking = tuple(sorted(range(qubo.size), key=lambda index: (-activity[index], index)))
    return tuple(tuple(sorted(ranking[:size])) for size in normalized)


def run_scaling_workflow(
    qubo: SparseQubo,
    registry: VariableRegistry,
    *,
    sizes: Sequence[int],
    exact_max_variables: int = 24,
    top_k: int = 3,
) -> ScalingWorkflowResult:
    """Solve deterministic nested restrictions around a feasible greedy baseline."""
    _require_registry_match(qubo, registry)
    baseline = solve_greedy(qubo, registry).best
    points: list[ScalingPoint] = []
    for active in nested_active_subsets(qubo, sizes):
        active_set = set(active)
        fixed = {
            index: baseline.bits[index] for index in range(qubo.size) if index not in active_set
        }
        restricted = qubo.restrict(fixed)
        solved = solve_exact(
            restricted.qubo,
            max_variables=exact_max_variables,
            top_k=top_k,
        )
        lifted_bits = restricted.lift(solved.best.bits)
        points.append(
            ScalingPoint(
                len(active),
                active,
                restricted.qubo.digest,
                solved,
                SampleRecord(lifted_bits, qubo.evaluate(lifted_bits)),
            )
        )
    return ScalingWorkflowResult(baseline, tuple(points))


def select_move_indices(
    qubo: SparseQubo,
    registry: VariableRegistry,
    current: Sequence[int],
    *,
    active_size: int,
) -> tuple[int, ...]:
    """Select whole one-hot groups or insertion singletons by best local improvement."""
    _require_registry_match(qubo, registry)
    if active_size <= 0 or not is_registry_feasible(current, registry):
        raise InvalidModelError("move selection needs a positive size and feasible assignment")
    blocked = {index for block in registry.one_hot_blocks for index in block.indices}
    groups = [block.indices for block in registry.one_hot_blocks]
    groups.extend((index,) for index in range(qubo.size) if index not in blocked)
    current_energy = qubo.evaluate(current)
    scored: list[tuple[float, tuple[int, ...]]] = []
    for group in groups:
        best = current_energy
        if len(group) == 1:
            candidate = list(current)
            candidate[group[0]] ^= 1
            best = qubo.evaluate(candidate)
        else:
            selected = next(index for index in group if current[index] == 1)
            for replacement in group:
                if replacement != selected:
                    candidate = list(current)
                    candidate[selected] = 0
                    candidate[replacement] = 1
                    best = min(best, qubo.evaluate(candidate))
        scored.append((best - current_energy, group))
    selected_indices: list[int] = []
    for _, group in sorted(scored, key=lambda item: (item[0], item[1])):
        if selected_indices and len(selected_indices) + len(group) > active_size:
            continue
        selected_indices.extend(group)
        if len(selected_indices) >= active_size:
            break
    return tuple(sorted(selected_indices))


def apply_reduced_move(
    current: Sequence[int], restriction: RestrictedQubo, reduced_bits: Sequence[int]
) -> tuple[int, ...]:
    """Apply a reduced proposal through the restriction's tested lifting map."""
    current_bits = tuple(current)
    if any(bit not in (0, 1) for bit in current_bits):
        raise InvalidModelError("current move assignment must be binary")
    if len(current_bits) != restriction.original_size or any(
        current_bits[index] != value for index, value in restriction.fixed
    ):
        raise InvalidModelError("restriction is stale or differs from the current assignment")
    return restriction.lift(reduced_bits)


def repair_one_hot(
    bits: Sequence[int], qubo: SparseQubo, registry: VariableRegistry
) -> tuple[int, ...]:
    """Deterministically repair each one-hot block by minimum full objective value."""
    _require_registry_match(qubo, registry)
    repaired = list(bits)
    if len(repaired) != qubo.size or any(bit not in (0, 1) for bit in repaired):
        raise InvalidModelError("repair assignment must match the QUBO and be binary")
    for block in registry.one_hot_blocks:
        if sum(repaired[index] for index in block.indices) == 1:
            continue
        candidates: list[tuple[float, int, list[int]]] = []
        for selected in block.indices:
            candidate = repaired.copy()
            for index in block.indices:
                candidate[index] = int(index == selected)
            candidates.append((qubo.evaluate(candidate), selected, candidate))
        repaired = min(candidates, key=lambda item: (item[0], item[1]))[2]
    return tuple(repaired)


def _binary_sa(qubo: SparseQubo, *, seed: int, steps: int = 200) -> SolverResult:
    rng = random.Random(seed)
    bits = tuple(rng.randrange(2) for _ in range(qubo.size))
    current = SampleRecord(bits, qubo.evaluate(bits))
    best = current
    for step in range(steps):
        candidate_bits = list(current.bits)
        candidate_bits[rng.randrange(qubo.size)] ^= 1
        candidate = SampleRecord(tuple(candidate_bits), qubo.evaluate(candidate_bits))
        temperature = max(0.01, 2.0 * (1.0 - step / steps))
        if candidate.energy <= current.energy or rng.random() < pow(
            2.718281828459045, -(candidate.energy - current.energy) / temperature
        ):
            current = candidate
        best = min(best, current, key=lambda item: (item.energy, item.bits))
    return SolverResult("reduced_sa", best, (best,), steps + 1, seed)


def propose_reduced_move(
    qubo: SparseQubo,
    method: ProposalMethod,
    *,
    seed: int,
    qaoa_provider: ProposalProvider | None = None,
) -> SolverResult:
    """Produce random, exact, SA, or injected QAOA-compatible reduced proposals."""
    if not isinstance(method, ProposalMethod):
        raise InvalidModelError("unsupported reduced proposal method")
    if qubo.size == 0:
        return solve_exact(qubo, max_variables=0)
    if method is ProposalMethod.EXACT:
        return solve_exact(qubo, max_variables=24)
    if method is ProposalMethod.SA:
        return _binary_sa(qubo, seed=seed)
    if method is ProposalMethod.QAOA:
        if qaoa_provider is None:
            raise InvalidModelError("QAOA proposal method requires a ProposalProvider")
        return qaoa_provider.propose(qubo, seed=seed)
    rng = random.Random(seed)
    bits = tuple(rng.randrange(2) for _ in range(qubo.size))
    record = SampleRecord(bits, qubo.evaluate(bits))
    return SolverResult("reduced_random", record, (record,), 1, seed)


def run_hybrid_workflow(
    qubo: SparseQubo,
    registry: VariableRegistry,
    *,
    seed: int,
    iterations: int = 10,
    active_size: int = 6,
    methods: Sequence[ProposalMethod] = (
        ProposalMethod.RANDOM,
        ProposalMethod.EXACT,
        ProposalMethod.SA,
    ),
    qaoa_provider: ProposalProvider | None = None,
) -> HybridWorkflowResult:
    """Iteratively propose, lift, repair, evaluate, and greedily accept reduced moves."""
    _require_registry_match(qubo, registry)
    selected_methods = tuple(methods)
    if (
        iterations <= 0
        or active_size <= 0
        or not selected_methods
        or any(not isinstance(method, ProposalMethod) for method in selected_methods)
    ):
        raise InvalidModelError("hybrid iterations, active size, and methods must be valid")
    initial = solve_greedy(qubo, registry).best
    current = initial
    steps: list[HybridStep] = []
    for iteration in range(iterations):
        before_energy = current.energy
        method = selected_methods[iteration % len(selected_methods)]
        active = select_move_indices(
            qubo,
            registry,
            current.bits,
            active_size=active_size,
        )
        active_set = set(active)
        restriction = qubo.restrict(
            {index: current.bits[index] for index in range(qubo.size) if index not in active_set}
        )
        proposed = propose_reduced_move(
            restriction.qubo,
            method,
            seed=seed + iteration,
            qaoa_provider=qaoa_provider,
        ).best
        lifted = apply_reduced_move(current.bits, restriction, proposed.bits)
        repaired = repair_one_hot(lifted, qubo, registry)
        repaired_energy = qubo.evaluate(repaired)
        accepted = repaired_energy < current.energy
        if accepted:
            current = SampleRecord(repaired, repaired_energy)
        steps.append(
            HybridStep(
                iteration,
                method,
                active,
                before_energy,
                qubo.evaluate(lifted),
                repaired_energy,
                accepted,
                lifted,
                repaired,
                current.bits,
            )
        )
    return HybridWorkflowResult(initial, current, tuple(steps), seed)
