"""QUBO-to-Ising conversion under one documented bit convention."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

from .canonical import canonical_float, semantic_hash
from .errors import InvalidModelError
from .qubo import SparseQubo


@dataclass(frozen=True, slots=True, order=True)
class IsingCoupling:
    i: int
    j: int
    coefficient: float


@dataclass(frozen=True, slots=True)
class IsingModel:
    """H=offset + sum h_i Z_i + sum(i<j) J_ij Z_i Z_j; x=(1-Z)/2."""

    variable_names: tuple[str, ...]
    linear: tuple[float, ...]
    couplings: tuple[IsingCoupling, ...]
    offset: float

    def __post_init__(self) -> None:
        if len(self.linear) != len(self.variable_names):
            raise InvalidModelError("Ising linear coefficients must match variables")
        values = (*self.linear, self.offset, *(item.coefficient for item in self.couplings))
        if any(not math.isfinite(value) for value in values):
            raise InvalidModelError("Ising coefficients must be finite")
        keys = tuple((item.i, item.j) for item in self.couplings)
        if keys != tuple(sorted(keys)) or any(i < 0 or i >= j or j >= self.size for i, j in keys):
            raise InvalidModelError("Ising couplings must be canonical i < j pairs")

    @property
    def size(self) -> int:
        return len(self.variable_names)

    def evaluate_bits(self, bits: Sequence[int]) -> float:
        """Evaluate using QUBO bits mapped by z_i=1-2*x_i."""
        if len(bits) != self.size or any(bit not in (0, 1) for bit in bits):
            raise InvalidModelError(f"expected exactly {self.size} binary values")
        z = tuple(1 - 2 * bit for bit in bits)
        return (
            self.offset
            + sum(coefficient * value for coefficient, value in zip(self.linear, z, strict=True))
            + sum(item.coefficient * z[item.i] * z[item.j] for item in self.couplings)
        )

    @property
    def digest(self) -> str:
        return semantic_hash(
            {
                "schema": "qco.ising.v1",
                "variable_names": self.variable_names,
                "offset": canonical_float(self.offset),
                "linear": tuple(canonical_float(value) for value in self.linear),
                "couplings": tuple(
                    (item.i, item.j, canonical_float(item.coefficient)) for item in self.couplings
                ),
            }
        )


def qubo_to_ising(qubo: SparseQubo) -> IsingModel:
    """Convert canonical upper-triangular QUBO coefficients exactly."""
    linear = [0.0] * qubo.size
    offset = qubo.offset
    couplings: list[IsingCoupling] = []
    for term in qubo.terms:
        if term.i == term.j:
            offset += term.coefficient / 2.0
            linear[term.i] -= term.coefficient / 2.0
        else:
            offset += term.coefficient / 4.0
            linear[term.i] -= term.coefficient / 4.0
            linear[term.j] -= term.coefficient / 4.0
            couplings.append(IsingCoupling(term.i, term.j, term.coefficient / 4.0))
    return IsingModel(qubo.variable_names, tuple(linear), tuple(couplings), offset)
