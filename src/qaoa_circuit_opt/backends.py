"""Backend discovery and stable V2 sampler adapters."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, cast, runtime_checkable

from qiskit import QuantumCircuit
from qiskit.primitives import BackendSamplerV2
from qiskit.providers import BackendV2
from qiskit.providers.fake_provider import GenericBackendV2
from qiskit_ibm_runtime import QiskitRuntimeService, SamplerV2

from .canonical import semantic_hash
from .errors import InvalidModelError


@dataclass(frozen=True, slots=True)
class BackendDescriptor:
    """Portable compiler/submission identity without legacy configuration APIs."""

    name: str
    provider: str
    num_qubits: int
    operation_names: tuple[str, ...]
    simulator: bool
    hardware: bool
    target_digest: str
    calibration_timestamp: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "operation_names", tuple(self.operation_names))
        if not self.name or not self.provider or self.num_qubits <= 0:
            raise InvalidModelError("backend identity and qubit count must be valid")
        if self.operation_names != tuple(sorted(set(self.operation_names))):
            raise InvalidModelError("backend operation names must be unique and sorted")
        if self.simulator and self.hardware:
            raise InvalidModelError("a backend cannot be both simulator and hardware")
        if len(self.target_digest) != 64:
            raise InvalidModelError("backend target digest must be SHA-256")

    @property
    def digest(self) -> str:
        return semantic_hash(
            {
                "name": self.name,
                "provider": self.provider,
                "num_qubits": self.num_qubits,
                "operation_names": self.operation_names,
                "simulator": self.simulator,
                "hardware": self.hardware,
                "target_digest": self.target_digest,
                "calibration_timestamp": self.calibration_timestamp,
            }
        )


@runtime_checkable
class BackendAdapter(Protocol):
    """Minimal boundary used by transpilation and guarded submission."""

    @property
    def compiler_backend(self) -> BackendV2: ...

    @property
    def descriptor(self) -> BackendDescriptor: ...

    def submit(self, circuit: QuantumCircuit, *, shots: int) -> str: ...


class FakeBackendAdapter:
    """Configurable local BackendV2 for compiler and integration tests."""

    def __init__(self, num_qubits: int, *, seed: int = 0) -> None:
        if num_qubits < 2:
            raise InvalidModelError("generic fake backend requires at least two qubits")
        self._backend = GenericBackendV2(num_qubits, seed=seed)

    @property
    def compiler_backend(self) -> BackendV2:
        return self._backend

    @property
    def descriptor(self) -> BackendDescriptor:
        return describe_backend(
            self._backend,
            provider="qiskit-generic-fake",
            simulator=True,
            hardware=False,
        )

    def submit(self, circuit: QuantumCircuit, *, shots: int) -> str:
        """Run only on the local fake backend through BackendSamplerV2."""
        job = BackendSamplerV2(backend=self._backend).run([(circuit,)], shots=shots)
        return cast(str, job.job_id())


class LocalBackendAdapter(FakeBackendAdapter):
    """Alias with an explicit local-simulator identity."""

    @property
    def descriptor(self) -> BackendDescriptor:
        descriptor = super().descriptor
        return BackendDescriptor(
            descriptor.name,
            "qiskit-local",
            descriptor.num_qubits,
            descriptor.operation_names,
            True,
            False,
            descriptor.target_digest,
            descriptor.calibration_timestamp,
        )


class RuntimeService(Protocol):
    def backend(self, name: str) -> BackendV2: ...

    def backends(self) -> list[BackendV2]: ...


class IBMRuntimeAdapter:
    """IBM Runtime SamplerV2 adapter; construction accepts an injectable service."""

    def __init__(self, service: RuntimeService, backend_name: str) -> None:
        self._backend = service.backend(backend_name)

    @classmethod
    def from_saved_account(cls, backend_name: str) -> IBMRuntimeAdapter:
        """Explicitly create the official service; never called by dry-run preparation."""
        return cls(QiskitRuntimeService(), backend_name)

    @property
    def compiler_backend(self) -> BackendV2:
        return self._backend

    @property
    def descriptor(self) -> BackendDescriptor:
        return describe_backend(
            self._backend,
            provider="ibm-runtime",
            simulator=False,
            hardware=True,
        )

    def submit(self, circuit: QuantumCircuit, *, shots: int) -> str:
        """Submit an already-transpiled ISA circuit through Runtime SamplerV2."""
        job = SamplerV2(mode=self._backend).run([(circuit,)], shots=shots)
        return cast(str, job.job_id())


def _target_digest(backend: BackendV2) -> str:
    instructions: list[dict[str, object]] = []
    for name, qarg_properties in sorted(backend.target.items()):
        if qarg_properties is None:
            instructions.append({"name": name, "qargs": None, "error": None, "duration": None})
            continue
        for qargs, properties in sorted(
            qarg_properties.items(), key=lambda item: () if item[0] is None else item[0]
        ):
            instructions.append(
                {
                    "name": name,
                    "qargs": qargs,
                    "error": None if properties is None else properties.error,
                    "duration": None if properties is None else properties.duration,
                }
            )
    return semantic_hash(
        {
            "num_qubits": backend.num_qubits,
            "dt": backend.target.dt,
            "instructions": tuple(instructions),
        }
    )


def _calibration_timestamp(backend: BackendV2) -> str | None:
    properties_method = getattr(backend, "properties", None)
    if not callable(properties_method):
        return None
    try:
        properties = properties_method()
    except Exception:  # pragma: no cover - provider-specific optional provenance
        return None
    updated = getattr(properties, "last_update_date", None)
    return updated.isoformat() if updated is not None else None


def describe_backend(
    backend: BackendV2,
    *,
    provider: str,
    simulator: bool,
    hardware: bool,
) -> BackendDescriptor:
    """Inspect canonical BackendV2 target data without configuration()."""
    return BackendDescriptor(
        backend.name,
        provider,
        backend.num_qubits,
        tuple(sorted(backend.target.operation_names)),
        simulator,
        hardware,
        _target_digest(backend),
        _calibration_timestamp(backend),
    )


def discover_ibm_backends(service: RuntimeService) -> tuple[BackendDescriptor, ...]:
    """Discover IBM backends only when an explicit service is supplied by the caller."""
    return tuple(
        sorted(
            (
                describe_backend(
                    backend,
                    provider="ibm-runtime",
                    simulator=False,
                    hardware=True,
                )
                for backend in service.backends()
            ),
            key=lambda item: item.name,
        )
    )
