from itertools import product

import pytest

from qaoa_circuit_opt import InvalidModelError, SparseQubo


def example_qubo() -> SparseQubo:
    return SparseQubo.from_terms(
        ("a", "b", "c", "d"),
        ((0, 0, -1.5), (1, 1, 2.0), (3, 3, -0.25), (0, 1, 3.0), (1, 2, -4.0)),
        offset=0.75,
    )


def test_sparse_qubo_evaluates_canonical_upper_triangle() -> None:
    qubo = example_qubo()
    assert qubo.evaluate((1, 1, 0, 1)) == pytest.approx(4.0)
    assert qubo.coefficient(1, 0) == 3.0
    assert qubo.coefficient(0, 3) == 0.0


def test_sparse_qubo_rejects_conflicting_duplicates() -> None:
    with pytest.raises(InvalidModelError, match="conflicting duplicate"):
        SparseQubo.from_terms(("a", "b"), ((0, 1, 2.0), (1, 0, 3.0)))


def test_sparse_qubo_deduplicates_identical_entries_and_omits_zero() -> None:
    qubo = SparseQubo.from_terms(("a", "b"), ((1, 0, 2.0), (0, 1, 2.0), (0, 0, 0.0)))
    assert len(qubo.terms) == 1
    assert (qubo.terms[0].i, qubo.terms[0].j, qubo.terms[0].coefficient) == (0, 1, 2.0)


def test_fixed_variable_restriction_and_lifting_preserve_all_energies() -> None:
    original = example_qubo()
    restricted = original.restrict({1: 1, 3: 0})

    assert restricted.free_indices == (0, 2)
    for free_bits in product((0, 1), repeat=2):
        lifted = restricted.lift(free_bits)
        assert restricted.qubo.evaluate(free_bits) == pytest.approx(original.evaluate(lifted))


def test_qubo_digest_is_independent_of_input_term_order() -> None:
    first = SparseQubo.from_terms(("a", "b"), ((0, 0, -0.0), (0, 1, 2.5)), offset=-0.0)
    second = SparseQubo.from_terms(("a", "b"), ((1, 0, 2.5),), offset=0.0)
    assert first.digest == second.digest


@pytest.mark.parametrize("bits", [(0,), (0, 2, 0, 1)])
def test_qubo_rejects_invalid_assignments(bits: tuple[int, ...]) -> None:
    with pytest.raises(InvalidModelError):
        example_qubo().evaluate(bits)
