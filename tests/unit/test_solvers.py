from collections import defaultdict

import pytest

from qaoa_circuit_opt import VariableRegistry, encode_one_hot, synthetic_toy_benchmark
from qaoa_circuit_opt.errors import InvalidModelError
from qaoa_circuit_opt.qubo import SparseQubo
from qaoa_circuit_opt.solvers import (
    ExactSolveSizeError,
    SampleRecord,
    SolverResult,
    is_registry_feasible,
    solve_exact,
    solve_greedy,
    solve_simulated_annealing,
    solve_structured_local_search,
    structured_neighbors,
)


def structured_problem() -> tuple[SparseQubo, VariableRegistry]:
    registry = VariableRegistry.from_manifest(synthetic_toy_benchmark().manifest)
    penalty = encode_one_hot(registry, 20.0)
    coefficients: defaultdict[tuple[int, int], float] = defaultdict(float)
    for term in penalty.terms:
        coefficients[(term.i, term.j)] += term.coefficient
    # Prefer the second option in every gate and enable the insertion variable.
    for block in registry.one_hot_blocks:
        coefficients[(block.indices[1], block.indices[1])] -= 3.0
    insertion = next(item.index for item in registry.variables if item.is_insertion)
    coefficients[(insertion, insertion)] -= 1.0
    qubo = SparseQubo.from_terms(
        registry.names,
        ((i, j, value) for (i, j), value in coefficients.items()),
        penalty.offset,
    )
    return qubo, registry


def test_shared_solver_records_reject_invalid_or_mutable_boundary_data() -> None:
    record = SampleRecord([1, 0], -1.0, probability=0.5)  # type: ignore[arg-type]
    assert record.bits == (1, 0)
    with pytest.raises(InvalidModelError, match="binary"):
        SampleRecord((2,), 0.0)
    with pytest.raises(InvalidModelError, match="probability"):
        SampleRecord((1,), 0.0, probability=float("nan"))
    with pytest.raises(InvalidModelError, match="contain the best"):
        SolverResult("test", record, (), 1, None)


def test_exact_guard_runs_before_enumeration_and_top_k_is_ranked() -> None:
    qubo = SparseQubo.from_terms(("a", "b", "c"), ((0, 0, -2.0), (1, 1, -1.0)))
    result = solve_exact(qubo, max_variables=3, top_k=3)

    assert result.best.bits == (1, 1, 0)
    assert result.evaluations == 8
    assert [sample.energy for sample in result.samples] == sorted(
        sample.energy for sample in result.samples
    )
    with pytest.raises(ExactSolveSizeError, match="limit is 2"):
        solve_exact(qubo, max_variables=2)


def test_seeded_sa_rejects_non_finite_temperature_before_search() -> None:
    qubo, registry = structured_problem()
    with pytest.raises(InvalidModelError, match="finite temperatures"):
        solve_simulated_annealing(
            qubo,
            registry,
            seed=1,
            initial_temperature=float("nan"),
        )


def test_structured_neighbors_never_break_one_hot_blocks() -> None:
    _, registry = structured_problem()
    start = tuple(
        1 if any(index == block.indices[0] for block in registry.one_hot_blocks) else 0
        for index in range(len(registry.variables))
    )
    neighbors = structured_neighbors(start, registry)

    assert neighbors
    assert all(is_registry_feasible(bits, registry) for bits in neighbors)
    assert all(
        sum(a != b for a, b in zip(start, bits, strict=True)) in (1, 2) for bits in neighbors
    )


def test_greedy_sa_and_multistart_local_search_are_feasible_and_reproducible() -> None:
    qubo, registry = structured_problem()
    greedy = solve_greedy(qubo, registry)
    sa_first = solve_simulated_annealing(qubo, registry, seed=17, steps=100)
    sa_second = solve_simulated_annealing(qubo, registry, seed=17, steps=100)
    ls_first = solve_structured_local_search(qubo, registry, seed=9, starts=8)
    ls_second = solve_structured_local_search(qubo, registry, seed=9, starts=8)

    assert is_registry_feasible(greedy.best.bits, registry)
    assert sa_first == sa_second
    assert ls_first == ls_second
    assert all(is_registry_feasible(item.bits, registry) for item in sa_first.samples)
    assert all(is_registry_feasible(item.bits, registry) for item in ls_first.samples)
    assert greedy.best.energy == pytest.approx(-10.0)
