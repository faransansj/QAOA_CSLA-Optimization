"""Explicit parameterized QAOA cost and mixer circuits."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from io import BytesIO
from uuid import NAMESPACE_URL, uuid5

from qiskit import QuantumCircuit, qpy
from qiskit.circuit import Parameter

from .canonical import semantic_hash
from .errors import InvalidModelError
from .ising import IsingModel


def circuit_to_qpy(circuit: QuantumCircuit) -> bytes:
    """Serialize a circuit defensively using Qiskit's supported binary format."""
    stream = BytesIO()
    qpy.dump(circuit, stream)
    return stream.getvalue()


def circuit_from_qpy(payload: bytes) -> QuantumCircuit:
    """Load one defensive circuit copy from QPY bytes."""
    circuits = qpy.load(BytesIO(payload))
    if len(circuits) != 1:
        raise InvalidModelError("expected exactly one circuit in QPY payload")
    return circuits[0]


def circuit_semantic_hash(circuit: QuantumCircuit) -> str:
    """Hash circuit meaning rather than QPY container metadata or parameter UUIDs."""
    instructions = []
    for instruction in circuit.data:
        instructions.append(
            {
                "name": instruction.operation.name,
                "params": tuple(str(parameter) for parameter in instruction.operation.params),
                "qubits": tuple(circuit.find_bit(qubit).index for qubit in instruction.qubits),
                "clbits": tuple(circuit.find_bit(clbit).index for clbit in instruction.clbits),
            }
        )
    return semantic_hash(
        {
            "num_qubits": circuit.num_qubits,
            "num_clbits": circuit.num_clbits,
            "global_phase": str(circuit.global_phase),
            "instructions": tuple(instructions),
        }
    )


@dataclass(frozen=True, slots=True)
class QaoaCircuit:
    """Immutable QPY-backed circuit with explicit interleaved parameter order."""

    qpy_payload: bytes
    parameter_names: tuple[str, ...]
    qubit_count: int
    reps: int

    def __post_init__(self) -> None:
        object.__setattr__(self, "qpy_payload", bytes(self.qpy_payload))
        object.__setattr__(self, "parameter_names", tuple(self.parameter_names))
        expected = tuple(
            name for layer in range(self.reps) for name in (f"gamma_{layer}", f"beta_{layer}")
        )
        if self.reps <= 0 or self.qubit_count < 0 or self.parameter_names != expected:
            raise InvalidModelError("QAOA circuit metadata or parameter ordering is invalid")

    def circuit(self, *, measured: bool = False) -> QuantumCircuit:
        """Return a defensive circuit copy; measurement is added only at this boundary."""
        result = circuit_from_qpy(self.qpy_payload)
        if measured:
            result.measure_all()
        return result

    def bind(self, values: Sequence[float], *, measured: bool = False) -> QuantumCircuit:
        """Bind values in (gamma_0, beta_0, ..., gamma_p-1, beta_p-1) order."""
        if len(values) != len(self.parameter_names):
            raise InvalidModelError(f"expected {len(self.parameter_names)} QAOA parameters")
        if any(not math.isfinite(value) for value in values):
            raise InvalidModelError("QAOA parameters must be finite")
        circuit = self.circuit(measured=measured)
        by_name = {parameter.name: parameter for parameter in circuit.parameters}
        if not set(by_name) <= set(self.parameter_names):
            raise InvalidModelError("serialized circuit contains undeclared parameters")
        supplied = dict(zip(self.parameter_names, values, strict=True))
        mapping = {parameter: float(supplied[name]) for name, parameter in by_name.items()}
        return circuit.assign_parameters(mapping, inplace=False)


def build_qaoa_circuit(ising: IsingModel, reps: int) -> QaoaCircuit:
    """Build H-initialization, explicit RZ/RZZ cost layers, and RX mixer layers."""
    if reps <= 0:
        raise InvalidModelError("QAOA reps must be positive")
    if ising.size <= 0:
        raise InvalidModelError("QAOA circuits require at least one variable/qubit")
    circuit = QuantumCircuit(ising.size, name="qco_qaoa")
    circuit.h(range(ising.size))
    ordered: list[Parameter] = []
    for layer in range(reps):
        gamma_name = f"gamma_{layer}"
        beta_name = f"beta_{layer}"
        gamma = Parameter(gamma_name, uuid=uuid5(NAMESPACE_URL, f"qco:{gamma_name}"))
        beta = Parameter(beta_name, uuid=uuid5(NAMESPACE_URL, f"qco:{beta_name}"))
        ordered.extend((gamma, beta))
        for qubit, coefficient in enumerate(ising.linear):
            if coefficient != 0.0:
                circuit.rz(2.0 * gamma * coefficient, qubit)
        for coupling in ising.couplings:
            if coupling.coefficient != 0.0:
                circuit.rzz(
                    2.0 * gamma * coupling.coefficient,
                    coupling.i,
                    coupling.j,
                )
        for qubit in range(ising.size):
            circuit.rx(2.0 * beta, qubit)
    return QaoaCircuit(
        circuit_to_qpy(circuit),
        tuple(parameter.name for parameter in ordered),
        ising.size,
        reps,
    )
