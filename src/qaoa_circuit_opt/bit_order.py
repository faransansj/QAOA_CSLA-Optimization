"""The single boundary for Qiskit's displayed-bitstring endianness."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from .errors import InvalidModelError


def displayed_to_bits(displayed: str, size: int | None = None) -> tuple[int, ...]:
    """Map left-to-right c[n-1]...c[0] into registry/qubit order x[0]...x[n-1]."""
    compact = displayed.replace(" ", "")
    expected = len(compact) if size is None else size
    if len(compact) != expected or any(character not in "01" for character in compact):
        raise InvalidModelError(f"expected a {expected}-bit displayed bitstring")
    return tuple(int(character) for character in reversed(compact))


def bits_to_displayed(bits: Sequence[int]) -> str:
    """Map registry/qubit-order bits into Qiskit's displayed count-key order."""
    if any(bit not in (0, 1) for bit in bits):
        raise InvalidModelError("bits must be binary")
    return "".join(str(bit) for bit in reversed(bits))


def basis_index_to_bits(index: int, size: int) -> tuple[int, ...]:
    """Map a statevector basis integer to qubit/registry-order bits."""
    if index < 0 or size < 0 or index >= 1 << size:
        raise InvalidModelError("basis index is out of range")
    return tuple((index >> bit) & 1 for bit in range(size))


def counts_to_bits(counts: Mapping[str, int], size: int) -> dict[tuple[int, ...], int]:
    """Normalize primitive count keys and combine equivalent register formatting."""
    normalized: dict[tuple[int, ...], int] = {}
    for displayed, count in counts.items():
        if count < 0:
            raise InvalidModelError("counts must be non-negative")
        bits = displayed_to_bits(displayed, size)
        normalized[bits] = normalized.get(bits, 0) + count
    return normalized
