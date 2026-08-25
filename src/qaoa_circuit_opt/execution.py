"""Immutable prepare, transpile-preview, and confirm-only submission pipeline."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

from qiskit.transpiler.preset_passmanagers import generate_preset_pass_manager

from .backends import BackendAdapter, BackendDescriptor
from .canonical import canonical_float, semantic_hash
from .errors import InvalidModelError, QcoError
from .ising import qubo_to_ising
from .qaoa import (
    QaoaCircuit,
    build_qaoa_circuit,
    circuit_from_qpy,
    circuit_semantic_hash,
    circuit_to_qpy,
)
from .qubo import SparseQubo


@dataclass(frozen=True, slots=True)
class PreparedBundle:
    """Semantic problem and immutable parameterized-circuit submission inputs."""

    qubo_digest: str
    circuit_qpy: bytes
    parameter_names: tuple[str, ...]
    parameters: tuple[float, ...]
    qubit_count: int
    reps: int
    shots: int

    @classmethod
    def create(
        cls,
        qubo: SparseQubo,
        circuit: QaoaCircuit,
        parameters: Sequence[float],
        *,
        shots: int,
    ) -> PreparedBundle:
        if circuit.qubit_count != qubo.size:
            raise InvalidModelError("prepared QUBO and circuit sizes differ")
        expected = build_qaoa_circuit(qubo_to_ising(qubo), circuit.reps)
        supplied_hash = circuit_semantic_hash(circuit.circuit())
        expected_hash = circuit_semantic_hash(expected.circuit())
        if supplied_hash != expected_hash:
            raise InvalidModelError("prepared circuit does not encode the supplied QUBO")
        if len(parameters) != len(circuit.parameter_names) or shots <= 0:
            raise InvalidModelError("prepared parameters or shots are invalid")
        if any(not math.isfinite(value) for value in parameters):
            raise InvalidModelError("prepared parameters must be finite")
        return cls(
            qubo.digest,
            bytes(circuit.qpy_payload),
            tuple(circuit.parameter_names),
            tuple(float(value) for value in parameters),
            circuit.qubit_count,
            circuit.reps,
            shots,
        )

    def qaoa_circuit(self) -> QaoaCircuit:
        return QaoaCircuit(
            bytes(self.circuit_qpy),
            self.parameter_names,
            self.qubit_count,
            self.reps,
        )

    @property
    def digest(self) -> str:
        return semantic_hash(
            {
                "schema": "qco.prepared.v1",
                "qubo_digest": self.qubo_digest,
                "circuit_semantic_sha256": circuit_semantic_hash(
                    circuit_from_qpy(self.circuit_qpy)
                ),
                "parameter_names": self.parameter_names,
                "parameters": tuple(canonical_float(value) for value in self.parameters),
                "qubit_count": self.qubit_count,
                "reps": self.reps,
                "shots": self.shots,
            }
        )


@dataclass(frozen=True, slots=True)
class TranspilationMetrics:
    depth: int
    size: int
    width: int
    qubits: int
    operation_counts: tuple[tuple[str, int], ...]
    two_qubit_operations: int
    final_layout: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class TranspilationPreview:
    """Immutable ISA payload bound to exact prepared and backend identities."""

    prepared_digest: str
    backend: BackendDescriptor
    optimization_level: int
    seed_transpiler: int
    isa_qpy: bytes
    metrics: TranspilationMetrics

    @property
    def digest(self) -> str:
        return semantic_hash(
            {
                "schema": "qco.transpilation-preview.v1",
                "prepared_digest": self.prepared_digest,
                "backend_digest": self.backend.digest,
                "optimization_level": self.optimization_level,
                "seed_transpiler": self.seed_transpiler,
                "isa_semantic_sha256": circuit_semantic_hash(circuit_from_qpy(self.isa_qpy)),
                "metrics": self.metrics,
            }
        )


@dataclass(frozen=True, slots=True)
class SubmissionReceipt:
    preview_digest: str
    backend: BackendDescriptor
    dry_run: bool
    submitted: bool
    job_id: str | None
    message: str


def transpile_preview(
    prepared: PreparedBundle,
    adapter: BackendAdapter,
    *,
    optimization_level: int = 2,
    seed_transpiler: int = 0,
) -> TranspilationPreview:
    """Bind, measure, compile with a preset pass manager, and report deterministic metrics."""
    if optimization_level not in (0, 1, 2, 3):
        raise InvalidModelError("optimization_level must be 0, 1, 2, or 3")
    descriptor = adapter.descriptor
    if prepared.qubit_count > descriptor.num_qubits:
        raise InvalidModelError(
            f"circuit needs {prepared.qubit_count} qubits; backend has {descriptor.num_qubits}"
        )
    bound = prepared.qaoa_circuit().bind(prepared.parameters, measured=True)
    manager = generate_preset_pass_manager(
        backend=adapter.compiler_backend,
        optimization_level=optimization_level,
        seed_transpiler=seed_transpiler,
    )
    isa = manager.run(bound)
    isa.name = f"qco_isa_{prepared.digest[:16]}"
    operation_counts = tuple(sorted((name, int(count)) for name, count in isa.count_ops().items()))
    two_qubit = sum(1 for instruction in isa.data if instruction.operation.num_qubits == 2)
    layout = (
        tuple(int(index) for index in isa.layout.final_index_layout(filter_ancillas=True))
        if isa.layout is not None
        else tuple(range(prepared.qubit_count))
    )
    metrics = TranspilationMetrics(
        depth=int(isa.depth() or 0),
        size=int(isa.size()),
        width=int(isa.width()),
        qubits=isa.num_qubits,
        operation_counts=operation_counts,
        two_qubit_operations=two_qubit,
        final_layout=layout,
    )
    return TranspilationPreview(
        prepared.digest,
        descriptor,
        optimization_level,
        seed_transpiler,
        circuit_to_qpy(isa),
        metrics,
    )


def submit_preview(
    prepared: PreparedBundle,
    preview: TranspilationPreview,
    adapter: BackendAdapter,
    *,
    confirm_hardware: bool = False,
    reviewed_preview_digest: str | None = None,
) -> SubmissionReceipt:
    """Dry-run by default; adapter submission is impossible without explicit confirmation."""
    if preview.prepared_digest != prepared.digest:
        raise QcoError("prepared bundle hash does not match transpilation preview")
    if preview.backend.digest != adapter.descriptor.digest:
        raise QcoError("backend identity does not match transpilation preview")
    if not confirm_hardware:
        return SubmissionReceipt(
            preview.digest,
            preview.backend,
            dry_run=True,
            submitted=False,
            job_id=None,
            message="DRY RUN: no backend call made; pass --confirm-hardware to submit",
        )
    if reviewed_preview_digest is None or reviewed_preview_digest != preview.digest:
        raise QcoError(
            "confirmed submission requires the exact reviewed transpilation preview digest"
        )
    job_id = adapter.submit(circuit_from_qpy(preview.isa_qpy), shots=prepared.shots)
    return SubmissionReceipt(
        preview.digest,
        preview.backend,
        dry_run=False,
        submitted=True,
        job_id=job_id,
        message="submission confirmed",
    )
