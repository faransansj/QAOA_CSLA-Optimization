"""Deterministic run artifacts and checksum-verified immutable bundles."""

from __future__ import annotations

import hashlib
import importlib.metadata
import json
import platform
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

from .backends import BackendDescriptor
from .canonical import canonical_json_bytes, semantic_hash
from .errors import InvalidModelError, QcoError
from .execution import (
    PreparedBundle,
    TranspilationMetrics,
    TranspilationPreview,
)
from .models import DataOrigin
from .qaoa import QaoaCircuit
from .qubo import SparseQubo
from .solvers import SampleRecord, SolverResult

REQUIRED_BUNDLE_FILES = ("config.json", "problem.json", "result.json", "run-manifest.json")
_CHECKSUM_FILE = "checksums.sha256"


def _validate_bundle_name(name: str) -> None:
    path = PurePosixPath(name)
    if (
        not name
        or name == _CHECKSUM_FILE
        or path.is_absolute()
        or ".." in path.parts
        or str(path) != name
    ):
        raise InvalidModelError(f"unsafe bundle file name: {name}")


@dataclass(frozen=True, slots=True)
class RunManifest:
    """Timestamp-free deterministic provenance for a single protocol run."""

    schema: str
    workflow: str
    origin: DataOrigin
    notice: str
    seed: int
    config_digest: str
    problem_digest: str
    software: tuple[tuple[str, str], ...]

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "software",
            tuple((str(name), str(version)) for name, version in self.software),
        )
        if self.schema != "qco.run-manifest.v1" or not self.workflow:
            raise InvalidModelError("run manifest schema and workflow are required")
        if self.origin is DataOrigin.SYNTHETIC and "SYNTHETIC" not in self.notice.upper():
            raise InvalidModelError("synthetic run manifests must be labeled SYNTHETIC")
        if len({name for name, _ in self.software}) != len(self.software):
            raise InvalidModelError("run manifest software names must be unique")

    @property
    def run_id(self) -> str:
        return semantic_hash(self)


@dataclass(frozen=True, slots=True)
class ArtifactBundle:
    """An immutable set of named bytes with canonical SHA-256 checksums."""

    files: tuple[tuple[str, bytes], ...]
    checksums: tuple[tuple[str, str], ...]

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "files",
            tuple((str(name), bytes(payload)) for name, payload in self.files),
        )
        object.__setattr__(
            self,
            "checksums",
            tuple((str(name), str(digest)) for name, digest in self.checksums),
        )

    @classmethod
    def create(cls, files: Mapping[str, bytes]) -> ArtifactBundle:
        copied = tuple(sorted((name, bytes(payload)) for name, payload in files.items()))
        names = tuple(name for name, _ in copied)
        if len(set(names)) != len(names):
            raise InvalidModelError("bundle file names must be unique")
        for name in names:
            _validate_bundle_name(name)
        missing = set(REQUIRED_BUNDLE_FILES) - set(names)
        if missing:
            raise InvalidModelError(f"bundle is missing required files: {sorted(missing)}")
        checksums = tuple((name, hashlib.sha256(payload).hexdigest()) for name, payload in copied)
        return cls(copied, checksums)

    @property
    def digest(self) -> str:
        return semantic_hash({"schema": "qco.bundle.v1", "checksums": self.checksums})

    def verify(self) -> None:
        actual = tuple((name, hashlib.sha256(payload).hexdigest()) for name, payload in self.files)
        if actual != self.checksums:
            raise QcoError("bundle checksum verification failed")

    def write(self, directory: str | Path) -> Path:
        """Create a new read-only bundle directory; existing paths are never overwritten."""
        self.verify()
        target = Path(directory)
        target.mkdir(parents=True, exist_ok=False)
        for name, payload in self.files:
            path = target / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(payload)
            path.chmod(0o444)
        checksum_text = "".join(f"{digest}  {name}\n" for name, digest in self.checksums)
        checksum_path = target / _CHECKSUM_FILE
        checksum_path.write_text(checksum_text, encoding="ascii")
        checksum_path.chmod(0o444)
        for directory in sorted(
            (path for path in target.rglob("*") if path.is_dir()),
            key=lambda path: len(path.parts),
            reverse=True,
        ):
            directory.chmod(0o555)
        target.chmod(0o555)
        return target


def software_versions() -> tuple[tuple[str, str], ...]:
    """Capture only stable implementation versions relevant to reproducibility."""
    packages = ("numpy", "qiskit", "qiskit-aer", "qiskit-ibm-runtime", "scipy")
    versions = [("python", platform.python_version())]
    for package in packages:
        try:
            versions.append((package, importlib.metadata.version(package)))
        except importlib.metadata.PackageNotFoundError:
            versions.append((package, "not-installed"))
    return tuple(versions)


def sample_payload(sample: SampleRecord) -> dict[str, object]:
    return {
        "bits": sample.bits,
        "energy": sample.energy,
        "count": sample.count,
        "probability": sample.probability,
    }


def solver_result_payload(result: SolverResult) -> dict[str, object]:
    return {
        "solver": result.solver,
        "best": sample_payload(result.best),
        "samples": tuple(sample_payload(sample) for sample in result.samples),
        "evaluations": result.evaluations,
        "seed": result.seed,
        "metadata": result.metadata,
    }


def build_run_bundle(
    *,
    workflow: str,
    origin: DataOrigin,
    notice: str,
    seed: int,
    config: Mapping[str, Any],
    qubo: SparseQubo,
    result: Mapping[str, Any],
    prepared: PreparedBundle | None = None,
    preview: TranspilationPreview | None = None,
) -> ArtifactBundle:
    """Build the shared artifact contract, including QPY files where available."""
    config_bytes = canonical_json_bytes(config)
    manifest = RunManifest(
        "qco.run-manifest.v1",
        workflow,
        origin,
        notice,
        seed,
        hashlib.sha256(config_bytes).hexdigest(),
        qubo.digest,
        software_versions(),
    )
    files: dict[str, bytes] = {
        "config.json": config_bytes,
        "problem.json": canonical_json_bytes(qubo.semantic_payload()),
        "result.json": canonical_json_bytes(result),
        "run-manifest.json": canonical_json_bytes(
            {"run_id": manifest.run_id, "manifest": manifest}
        ),
    }
    if prepared is not None:
        if prepared.qubo_digest != qubo.digest:
            raise QcoError("prepared bundle does not match artifact QUBO")
        files["circuit.qpy"] = bytes(prepared.circuit_qpy)
        files["prepared.json"] = canonical_json_bytes(
            {
                "digest": prepared.digest,
                "qubo_digest": prepared.qubo_digest,
                "parameter_names": prepared.parameter_names,
                "parameters": prepared.parameters,
                "qubit_count": prepared.qubit_count,
                "reps": prepared.reps,
                "shots": prepared.shots,
            }
        )
    if preview is not None:
        if prepared is None or preview.prepared_digest != prepared.digest:
            raise QcoError("transpilation preview requires its matching prepared bundle")
        files["isa-circuit.qpy"] = bytes(preview.isa_qpy)
        files["transpilation-preview.json"] = canonical_json_bytes(
            {
                "digest": preview.digest,
                "prepared_digest": preview.prepared_digest,
                "backend": preview.backend,
                "optimization_level": preview.optimization_level,
                "seed_transpiler": preview.seed_transpiler,
                "metrics": preview.metrics,
            }
        )
    return ArtifactBundle.create(files)


def load_bundle(directory: str | Path) -> ArtifactBundle:
    """Load and verify an on-disk bundle against checksums.sha256."""
    root = Path(directory)
    checksum_path = root / _CHECKSUM_FILE
    if not checksum_path.is_file():
        raise QcoError("bundle has no checksums.sha256")
    expected: list[tuple[str, str]] = []
    for line in checksum_path.read_text(encoding="ascii").splitlines():
        digest, separator, name = line.partition("  ")
        if (
            separator != "  "
            or len(digest) != 64
            or any(character not in "0123456789abcdef" for character in digest)
        ):
            raise QcoError("invalid checksum file format")
        try:
            _validate_bundle_name(name)
        except InvalidModelError as error:
            raise QcoError(str(error)) from error
        expected.append((name, digest))
    listed_names = {name for name, _ in expected}
    actual_names = {
        path.relative_to(root).as_posix()
        for path in root.rglob("*")
        if path.is_file() and path.relative_to(root).as_posix() != _CHECKSUM_FILE
    }
    if actual_names != listed_names:
        extras = sorted(actual_names - listed_names)
        missing = sorted(listed_names - actual_names)
        raise QcoError(f"bundle payload set mismatch: extra={extras}, missing={missing}")
    root_resolved = root.resolve()
    files: dict[str, bytes] = {}
    for name, _ in expected:
        candidate = (root / name).resolve()
        if not candidate.is_relative_to(root_resolved):
            raise QcoError(f"bundle file escapes its root: {name}")
        files[name] = candidate.read_bytes()
    bundle = ArtifactBundle.create(files)
    if bundle.checksums != tuple(expected):
        raise QcoError("on-disk bundle checksum mismatch")
    bundle.verify()
    return bundle


def _restore_canonical(value: Any) -> Any:
    if isinstance(value, dict):
        if set(value) == {"$float"}:
            return float.fromhex(str(value["$float"]))
        return {key: _restore_canonical(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_restore_canonical(item) for item in value]
    return value


def _bundle_json(bundle: ArtifactBundle, name: str) -> dict[str, Any]:
    files = dict(bundle.files)
    try:
        raw = json.loads(files[name])
    except (KeyError, json.JSONDecodeError) as error:
        raise QcoError(f"bundle has invalid or missing {name}") from error
    restored = _restore_canonical(raw)
    if not isinstance(restored, dict):
        raise QcoError(f"bundle {name} must contain a JSON object")
    return restored


def load_prepared_bundle(
    directory: str | Path,
) -> tuple[ArtifactBundle, SparseQubo, PreparedBundle]:
    """Load and verify the exact prepared QUBO/QPY artifact used for preview."""
    bundle = load_bundle(directory)
    files = dict(bundle.files)
    problem = _bundle_json(bundle, "problem.json")
    prepared_data = _bundle_json(bundle, "prepared.json")
    try:
        qubo = SparseQubo.from_terms(
            tuple(str(name) for name in problem["variable_names"]),
            (
                (int(term[0]), int(term[1]), float.fromhex(str(term[2])))
                for term in problem["terms"]
            ),
            float.fromhex(str(problem["offset"])),
        )
        circuit = QaoaCircuit(
            files["circuit.qpy"],
            tuple(str(name) for name in prepared_data["parameter_names"]),
            int(prepared_data["qubit_count"]),
            int(prepared_data["reps"]),
        )
        prepared = PreparedBundle.create(
            qubo,
            circuit,
            tuple(float(value) for value in prepared_data["parameters"]),
            shots=int(prepared_data["shots"]),
        )
    except (KeyError, TypeError, ValueError) as error:
        raise QcoError("prepared bundle payload is invalid") from error
    if (
        prepared_data.get("qubo_digest") != qubo.digest
        or prepared.qubo_digest != qubo.digest
        or prepared.digest != prepared_data.get("digest")
    ):
        raise QcoError("prepared bundle semantic digest mismatch")
    return bundle, qubo, prepared


def load_preview_bundle(
    directory: str | Path,
) -> tuple[ArtifactBundle, SparseQubo, PreparedBundle, TranspilationPreview]:
    """Load the exact reviewed ISA preview artifact for confirmed submission."""
    bundle, qubo, prepared = load_prepared_bundle(directory)
    files = dict(bundle.files)
    data = _bundle_json(bundle, "transpilation-preview.json")
    try:
        backend_data = data["backend"]
        metrics_data = data["metrics"]
        backend = BackendDescriptor(
            str(backend_data["name"]),
            str(backend_data["provider"]),
            int(backend_data["num_qubits"]),
            tuple(str(name) for name in backend_data["operation_names"]),
            bool(backend_data["simulator"]),
            bool(backend_data["hardware"]),
            str(backend_data["target_digest"]),
            (
                None
                if backend_data.get("calibration_timestamp") is None
                else str(backend_data["calibration_timestamp"])
            ),
        )
        metrics = TranspilationMetrics(
            int(metrics_data["depth"]),
            int(metrics_data["size"]),
            int(metrics_data["width"]),
            int(metrics_data["qubits"]),
            tuple((str(name), int(count)) for name, count in metrics_data["operation_counts"]),
            int(metrics_data["two_qubit_operations"]),
            tuple(int(index) for index in metrics_data["final_layout"]),
        )
        preview = TranspilationPreview(
            str(data["prepared_digest"]),
            backend,
            int(data["optimization_level"]),
            int(data["seed_transpiler"]),
            files["isa-circuit.qpy"],
            metrics,
        )
    except (KeyError, TypeError, ValueError) as error:
        raise QcoError("transpilation preview bundle payload is invalid") from error
    if preview.prepared_digest != prepared.digest or preview.digest != data.get("digest"):
        raise QcoError("transpilation preview semantic digest mismatch")
    return bundle, qubo, prepared, preview
