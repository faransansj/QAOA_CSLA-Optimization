"""Canonical sparse upper-triangular QUBO models."""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

from .canonical import canonical_float, semantic_hash
from .errors import InvalidModelError


@dataclass(frozen=True, slots=True, order=True)
class QuboTerm:
    """One non-zero upper-triangular QUBO coefficient."""

    i: int
    j: int
    coefficient: float

    def __post_init__(self) -> None:
        if self.i < 0 or self.j < self.i:
            raise InvalidModelError("QUBO terms require 0 <= i <= j")
        if not math.isfinite(self.coefficient) or self.coefficient == 0.0:
            raise InvalidModelError("QUBO coefficients must be finite and non-zero")


@dataclass(frozen=True, slots=True)
class SparseQubo:
    """QUBO using E(x)=offset+sum(i<=j) Q[i,j] x[i]x[j]."""

    variable_names: tuple[str, ...]
    terms: tuple[QuboTerm, ...]
    offset: float = 0.0

    def __post_init__(self) -> None:
        if len(set(self.variable_names)) != len(self.variable_names):
            raise InvalidModelError("QUBO variable names must be unique")
        if not math.isfinite(self.offset):
            raise InvalidModelError("QUBO offset must be finite")
        keys = tuple((term.i, term.j) for term in self.terms)
        if keys != tuple(sorted(keys)) or len(set(keys)) != len(keys):
            raise InvalidModelError("QUBO terms must be unique and canonically sorted")
        if any(term.j >= self.size for term in self.terms):
            raise InvalidModelError("QUBO term index is out of range")

    @classmethod
    def from_terms(
        cls,
        variable_names: Sequence[str],
        terms: Iterable[tuple[int, int, float]],
        offset: float = 0.0,
    ) -> SparseQubo:
        """Build a canonical QUBO, rejecting inconsistent duplicate entries."""
        unique: dict[tuple[int, int], float] = {}
        for raw_i, raw_j, coefficient in terms:
            i, j = sorted((raw_i, raw_j))
            if not math.isfinite(coefficient):
                raise InvalidModelError("QUBO coefficients must be finite")
            if coefficient == 0.0:
                continue
            previous = unique.get((i, j))
            if previous is not None and previous != coefficient:
                raise InvalidModelError(f"conflicting duplicate QUBO term ({i}, {j})")
            unique[(i, j)] = coefficient
        canonical_terms = tuple(
            QuboTerm(i, j, coefficient) for (i, j), coefficient in sorted(unique.items())
        )
        return cls(tuple(variable_names), canonical_terms, offset)

    @property
    def size(self) -> int:
        return len(self.variable_names)

    def evaluate(self, bits: Sequence[int]) -> float:
        """Evaluate a binary assignment."""
        if len(bits) != self.size or any(bit not in (0, 1) for bit in bits):
            raise InvalidModelError(f"expected exactly {self.size} binary values")
        return self.offset + sum(
            term.coefficient * bits[term.i] * bits[term.j] for term in self.terms
        )

    def coefficient(self, i: int, j: int) -> float:
        """Return a coefficient, accepting either index order."""
        key = tuple(sorted((i, j)))
        return next(
            (term.coefficient for term in self.terms if (term.i, term.j) == key),
            0.0,
        )

    def restrict(self, fixed: Mapping[int, int]) -> RestrictedQubo:
        """Substitute fixed bits while preserving constants and a lifting map."""
        normalized = dict(sorted(fixed.items()))
        if any(index < 0 or index >= self.size for index in normalized):
            raise InvalidModelError("fixed variable index is out of range")
        if any(value not in (0, 1) for value in normalized.values()):
            raise InvalidModelError("fixed values must be binary")
        free = tuple(index for index in range(self.size) if index not in normalized)
        new_index = {old: new for new, old in enumerate(free)}
        offset = self.offset
        accumulated: dict[tuple[int, int], float] = {}
        for term in self.terms:
            i_fixed = term.i in normalized
            j_fixed = term.j in normalized
            if i_fixed and j_fixed:
                offset += term.coefficient * normalized[term.i] * normalized[term.j]
            elif i_fixed or j_fixed:
                fixed_index = term.i if i_fixed else term.j
                free_index = term.j if i_fixed else term.i
                key = (new_index[free_index], new_index[free_index])
                accumulated[key] = accumulated.get(key, 0.0) + (
                    term.coefficient * normalized[fixed_index]
                )
            else:
                key = (new_index[term.i], new_index[term.j])
                accumulated[key] = accumulated.get(key, 0.0) + term.coefficient
        restricted = SparseQubo.from_terms(
            tuple(self.variable_names[index] for index in free),
            ((i, j, value) for (i, j), value in accumulated.items()),
            offset,
        )
        return RestrictedQubo(restricted, tuple(normalized.items()), free, self.size)

    def semantic_payload(self) -> dict[str, object]:
        """Return canonical semantic content suitable for artifacts."""
        return {
            "schema": "qco.sparse-qubo.v1",
            "variable_names": self.variable_names,
            "offset": canonical_float(self.offset),
            "terms": tuple(
                (term.i, term.j, canonical_float(term.coefficient)) for term in self.terms
            ),
        }

    @property
    def digest(self) -> str:
        return semantic_hash(self.semantic_payload())


@dataclass(frozen=True, slots=True)
class RestrictedQubo:
    """A restricted model with deterministic assignment lifting."""

    qubo: SparseQubo
    fixed: tuple[tuple[int, int], ...]
    free_indices: tuple[int, ...]
    original_size: int

    def lift(self, free_bits: Sequence[int]) -> tuple[int, ...]:
        """Lift a restricted assignment into original variable order."""
        if len(free_bits) != len(self.free_indices) or any(bit not in (0, 1) for bit in free_bits):
            raise InvalidModelError("restricted assignment has invalid shape or values")
        result = [0] * self.original_size
        for index, value in self.fixed:
            result[index] = value
        for index, value in zip(self.free_indices, free_bits, strict=True):
            result[index] = value
        return tuple(result)
