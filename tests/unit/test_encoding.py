from itertools import product

import pytest

from qaoa_circuit_opt import (
    InvalidModelError,
    OneHotBlock,
    VariableRegistry,
    encode_one_hot,
    simplify_one_hot,
    synthetic_toy_benchmark,
)


def test_one_hot_energy_is_zero_exactly_for_feasible_gate_choices() -> None:
    registry = VariableRegistry.from_manifest(synthetic_toy_benchmark().manifest)
    qubo = encode_one_hot(registry, penalty=5.0)

    for bits in product((0, 1), repeat=qubo.size):
        feasible = all(
            sum(bits[index] for index in block.indices) == 1 for block in registry.one_hot_blocks
        )
        expected = 0.0 if feasible else None
        if expected is not None:
            assert qubo.evaluate(bits) == pytest.approx(expected)
        else:
            assert qubo.evaluate(bits) > 0.0


def test_simplifying_one_hot_propagates_selected_and_last_free_values() -> None:
    blocks = (OneHotBlock("a", (0, 1, 2)), OneHotBlock("b", (3, 4)))

    simplified = simplify_one_hot(blocks, {0: 1, 3: 0})

    assert dict(simplified.fixed) == {0: 1, 1: 0, 2: 0, 3: 0, 4: 1}
    assert simplified.blocks == ()


def test_simplifying_one_hot_rejects_infeasible_fixed_values() -> None:
    block = (OneHotBlock("a", (0, 1)),)
    with pytest.raises(InvalidModelError, match="violate"):
        simplify_one_hot(block, {0: 1, 1: 1})
    with pytest.raises(InvalidModelError, match="no selection"):
        simplify_one_hot(block, {0: 0, 1: 0})
    with pytest.raises(InvalidModelError, match="binary"):
        simplify_one_hot(block, {0: 2})
    with pytest.raises(InvalidModelError, match="not present"):
        simplify_one_hot(block, {99: 1})
    with pytest.raises(InvalidModelError, match="disjoint"):
        simplify_one_hot((OneHotBlock("a", (0, 1)), OneHotBlock("b", (1, 2))), {})
