from itertools import product

import pytest

from qaoa_circuit_opt import SparseQubo, qubo_to_ising


def test_qubo_to_ising_preserves_energy_and_offset_for_every_bitstring() -> None:
    qubo = SparseQubo.from_terms(
        ("a", "b", "c"),
        ((0, 0, -2.0), (1, 1, 1.25), (0, 1, 3.0), (0, 2, -0.5), (1, 2, 2.25)),
        offset=-1.75,
    )
    ising = qubo_to_ising(qubo)

    for bits in product((0, 1), repeat=qubo.size):
        assert ising.evaluate_bits(bits) == pytest.approx(qubo.evaluate(bits))


def test_known_qubo_to_ising_coefficients_follow_documented_sign() -> None:
    qubo = SparseQubo.from_terms(("a", "b"), ((0, 0, 2.0), (0, 1, 4.0)), offset=3.0)
    ising = qubo_to_ising(qubo)

    assert ising.offset == 5.0
    assert ising.linear == (-2.0, -1.0)
    assert ising.couplings[0].coefficient == 1.0
    assert len(ising.digest) == 64
