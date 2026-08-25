import pytest

from qaoa_circuit_opt.errors import InvalidModelError
from qaoa_circuit_opt.qubo import SparseQubo
from qaoa_circuit_opt.solvers import SolverResult, solve_exact
from qaoa_circuit_opt.workflows import (
    ProposalMethod,
    apply_reduced_move,
    build_synthetic_toy_qubo,
    nested_active_subsets,
    propose_reduced_move,
    repair_one_hot,
    run_direct_workflow,
    run_hybrid_workflow,
    run_scaling_workflow,
)


def test_toy_to_qubo_to_exact_direct_workflow() -> None:
    qubo, registry = build_synthetic_toy_qubo()
    direct = run_direct_workflow(
        qubo,
        registry,
        seed=4,
        sa_steps=50,
        local_starts=4,
    )

    assert qubo.size == 7
    assert direct.exact.best == solve_exact(qubo, max_variables=7).best
    assert direct.best == direct.exact.best
    assert all(
        sum(direct.best.bits[index] for index in block.indices) == 1
        for block in registry.one_hot_blocks
    )


def test_nested_active_subsets_reject_duplicate_sizes() -> None:
    qubo, _ = build_synthetic_toy_qubo()
    with pytest.raises(InvalidModelError, match="unique values"):
        nested_active_subsets(qubo, (2, 2, 4))


def test_nested_scaling_subsets_restrict_lift_and_preserve_original_energy() -> None:
    qubo, registry = build_synthetic_toy_qubo()
    subsets = nested_active_subsets(qubo, (2, 4, 7))
    scaling = run_scaling_workflow(qubo, registry, sizes=(2, 4, 7))

    assert set(subsets[0]) < set(subsets[1]) < set(subsets[2])
    assert tuple(point.active_indices for point in scaling.points) == subsets
    assert scaling.points[-1].lifted.energy == pytest.approx(
        scaling.points[-1].restricted_result.best.energy
    )
    assert all(
        point.lifted.energy == pytest.approx(qubo.evaluate(point.lifted.bits))
        for point in scaling.points
    )


class ExactProposalProvider:
    def propose(self, qubo: SparseQubo, *, seed: int) -> SolverResult:
        del seed
        return solve_exact(qubo, max_variables=10)


def test_hybrid_random_exact_sa_and_qaoa_compatible_proposals_are_repaired() -> None:
    qubo, registry = build_synthetic_toy_qubo()
    methods = (
        ProposalMethod.RANDOM,
        ProposalMethod.EXACT,
        ProposalMethod.SA,
        ProposalMethod.QAOA,
    )
    result = run_hybrid_workflow(
        qubo,
        registry,
        seed=13,
        iterations=4,
        active_size=4,
        methods=methods,
        qaoa_provider=ExactProposalProvider(),
    )

    assert tuple(step.method for step in result.steps) == methods
    assert result.best.energy <= result.initial.energy
    assert all(
        sum(result.best.bits[index] for index in block.indices) == 1
        for block in registry.one_hot_blocks
    )
    assert all(
        step.proposed_energy == pytest.approx(qubo.evaluate(step.proposed_bits))
        and step.repaired_energy == pytest.approx(qubo.evaluate(step.repaired_bits))
        and (step.result_bits == step.repaired_bits if step.accepted else step.result_bits != ())
        for step in result.steps
    )


def test_reduced_move_rejects_a_restriction_from_another_current_assignment() -> None:
    qubo, _ = build_synthetic_toy_qubo()
    current = (1, 0, 1, 0, 1, 0, 0)
    restriction = qubo.restrict({index: current[index] for index in range(2, qubo.size)})
    stale = (*current[:2], *current[2:6], 1)
    with pytest.raises(InvalidModelError, match="stale"):
        apply_reduced_move(stale, restriction, (1, 0))


def test_repair_and_qaoa_proposal_validation() -> None:
    qubo, registry = build_synthetic_toy_qubo()
    broken = (0,) * qubo.size
    repaired = repair_one_hot(broken, qubo, registry)
    assert all(
        sum(repaired[index] for index in block.indices) == 1 for block in registry.one_hot_blocks
    )

    reduced = qubo.restrict({index: 0 for index in range(2, qubo.size)}).qubo
    with pytest.raises(InvalidModelError, match="ProposalProvider"):
        propose_reduced_move(reduced, ProposalMethod.QAOA, seed=1)
    with pytest.raises(InvalidModelError, match="unsupported"):
        propose_reduced_move(reduced, "random", seed=1)  # type: ignore[arg-type]
    with pytest.raises(InvalidModelError, match="binary"):
        repair_one_hot((2,) * qubo.size, qubo, registry)
