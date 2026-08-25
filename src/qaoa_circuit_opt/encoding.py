"""One-hot QUBO encoding and constraint-aware restriction."""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass

from .errors import InvalidModelError
from .qubo import SparseQubo
from .registry import OneHotBlock, VariableRegistry


@dataclass(frozen=True, slots=True)
class SimplifiedOneHot:
    """One-hot blocks remaining after deterministic fixed-value propagation."""

    fixed: tuple[tuple[int, int], ...]
    blocks: tuple[OneHotBlock, ...]


def encode_one_hot(registry: VariableRegistry, penalty: float) -> SparseQubo:
    """Encode penalty * (sum(block)-1)^2 for every registry one-hot block."""
    if not math.isfinite(penalty) or penalty <= 0:
        raise InvalidModelError("one-hot penalty must be finite and positive")
    coefficients: dict[tuple[int, int], float] = {}
    offset = 0.0
    for block in registry.one_hot_blocks:
        offset += penalty
        for i in block.indices:
            coefficients[(i, i)] = coefficients.get((i, i), 0.0) - penalty
        for position, i in enumerate(block.indices):
            for j in block.indices[position + 1 :]:
                coefficients[(i, j)] = coefficients.get((i, j), 0.0) + 2.0 * penalty
    return SparseQubo.from_terms(
        registry.names,
        ((i, j, value) for (i, j), value in coefficients.items()),
        offset,
    )


def simplify_one_hot(blocks: tuple[OneHotBlock, ...], fixed: Mapping[int, int]) -> SimplifiedOneHot:
    """Propagate fixed values through disjoint exactly-one blocks."""
    all_indices: list[int] = [index for block in blocks for index in block.indices]
    if any(not block.indices for block in blocks):
        raise InvalidModelError("one-hot blocks must be non-empty")
    known_indices = set(all_indices)
    if any(index < 0 for index in all_indices) or len(known_indices) != len(all_indices):
        raise InvalidModelError("one-hot block indices must be non-negative and disjoint")
    if any(index not in known_indices for index in fixed):
        raise InvalidModelError("fixed one-hot index is not present in any block")
    if any(value not in (0, 1) for value in fixed.values()):
        raise InvalidModelError("fixed one-hot values must be binary")
    result = dict(fixed)
    remaining: list[OneHotBlock] = []
    for block in blocks:
        selected = [index for index in block.indices if result.get(index) == 1]
        if len(selected) > 1:
            raise InvalidModelError(f"fixed values violate one-hot block {block.name}")
        free = [index for index in block.indices if index not in result]
        if selected:
            for index in free:
                result[index] = 0
            continue
        if not free:
            raise InvalidModelError(f"fixed values leave no selection in block {block.name}")
        if len(free) == 1:
            result[free[0]] = 1
            continue
        remaining.append(OneHotBlock(block.name, tuple(free)))
    return SimplifiedOneHot(tuple(sorted(result.items())), tuple(remaining))
