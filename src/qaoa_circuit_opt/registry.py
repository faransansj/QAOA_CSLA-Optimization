"""Deterministic variable naming and indexing."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from .canonical import semantic_hash
from .errors import InvalidModelError
from .models import CircuitManifest


@dataclass(frozen=True, slots=True, order=True)
class Variable:
    """One stable binary decision variable."""

    index: int
    name: str
    group: str
    option: str
    is_insertion: bool = False


@dataclass(frozen=True, slots=True)
class OneHotBlock:
    """Indices constrained to contain exactly one selected option."""

    name: str
    indices: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class VariableRegistry:
    """Immutable registry whose ordering follows manifest ordering exactly."""

    variables: tuple[Variable, ...]
    one_hot_blocks: tuple[OneHotBlock, ...]
    _by_name: Mapping[str, int]

    def __post_init__(self) -> None:
        expected = tuple(range(len(self.variables)))
        if tuple(variable.index for variable in self.variables) != expected:
            raise InvalidModelError("variable indices must be contiguous from zero")
        names = tuple(variable.name for variable in self.variables)
        if len(set(names)) != len(names):
            raise InvalidModelError("variable names must be unique")
        copied = dict(self._by_name)
        if copied != {variable.name: variable.index for variable in self.variables}:
            raise InvalidModelError("name index is inconsistent with variables")
        object.__setattr__(self, "_by_name", MappingProxyType(copied))

    @classmethod
    def from_manifest(cls, manifest: CircuitManifest) -> VariableRegistry:
        variables: list[Variable] = []
        blocks: list[OneHotBlock] = []
        for gate in manifest.gates:
            indices: list[int] = []
            for option in gate.options:
                index = len(variables)
                name = f"cell::{gate.name}::{option}"
                variables.append(Variable(index, name, gate.name, option))
                indices.append(index)
            blocks.append(OneHotBlock(gate.name, tuple(indices)))
        for site in manifest.insertion_sites:
            index = len(variables)
            name = f"insert::{site}"
            variables.append(Variable(index, name, site, "enabled", True))
        by_name = {variable.name: variable.index for variable in variables}
        return cls(tuple(variables), tuple(blocks), by_name)

    def index(self, name: str) -> int:
        """Resolve a stable variable name."""
        try:
            return self._by_name[name]
        except KeyError as error:
            raise KeyError(f"unknown variable: {name}") from error

    @property
    def names(self) -> tuple[str, ...]:
        return tuple(variable.name for variable in self.variables)

    @property
    def digest(self) -> str:
        return semantic_hash(
            {
                "variables": [
                    {
                        "index": item.index,
                        "name": item.name,
                        "group": item.group,
                        "option": item.option,
                        "is_insertion": item.is_insertion,
                    }
                    for item in self.variables
                ],
                "one_hot_blocks": [
                    {"name": block.name, "indices": block.indices} for block in self.one_hot_blocks
                ],
            }
        )
