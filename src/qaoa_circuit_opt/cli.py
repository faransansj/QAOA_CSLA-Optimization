"""Command-line foundations for qaoa-circuit-opt."""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import os
import sys
import tempfile
from collections.abc import Mapping, Sequence
from dataclasses import asdict
from pathlib import Path

from .artifacts import (
    ArtifactBundle,
    build_run_bundle,
    load_bundle,
    load_prepared_bundle,
    load_preview_bundle,
    sample_payload,
    solver_result_payload,
)
from .backends import (
    BackendAdapter,
    FakeBackendAdapter,
    IBMRuntimeAdapter,
    LocalBackendAdapter,
)
from .benchmarks import production_csla_manifest, synthetic_toy_benchmark
from .config import load_problem_config
from .encoding import encode_one_hot
from .errors import QcoError
from .execution import PreparedBundle, TranspilationPreview, submit_preview, transpile_preview
from .ising import qubo_to_ising
from .models import DataOrigin, require_production_data
from .qaoa import build_qaoa_circuit
from .qubo import SparseQubo
from .registry import VariableRegistry
from .sampling import sample_local_shots, sample_statevector_exact, statevector_expected_energy
from .solvers import solve_exact
from .workflow_config import load_workflow_config
from .workflows import (
    LocalQaoaProposalProvider,
    build_synthetic_toy_qubo,
    run_direct_workflow,
    run_hybrid_workflow,
    run_scaling_workflow,
)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="qco", description="QAOA circuit optimization tools")
    subcommands = parser.add_subparsers(dest="command", required=True)
    subcommands.add_parser("doctor", help="check the local toolchain without contacting a QPU")
    manifest = subcommands.add_parser("manifest", help="inspect a structural manifest")
    manifest.add_argument("benchmark", choices=("production", "toy"))
    encode = subcommands.add_parser("encode-one-hot", help="build a one-hot QUBO from YAML")
    encode.add_argument("config")
    build = subcommands.add_parser("build-qubo", help="build and optionally save a QUBO")
    build.add_argument("--config", required=True)
    build.add_argument("--output")
    solve = subcommands.add_parser("solve", help="solve a serialized sparse QUBO")
    solve.add_argument("--problem", required=True)
    solve.add_argument("--solver", choices=("exact", "qaoa"), required=True)
    solve.add_argument("--backend", choices=("statevector", "local-shot"), default="statevector")
    solve.add_argument("--reps", type=int, default=1)
    solve.add_argument("--shots", type=int, default=1024)
    solve.add_argument("--seed", type=int, default=2026)
    solve.add_argument("--max-variables", type=int, default=24)
    solve.add_argument("--force", action="store_true")
    backend = subcommands.add_parser("backend-inspect", help="inspect a safe local/fake backend")
    backend.add_argument("--provider", choices=("fake", "local"), default="fake")
    backend.add_argument("--qubits", type=int, default=7)
    for workflow_name in ("direct", "scaling", "hybrid"):
        workflow = subcommands.add_parser(workflow_name, help=f"run the {workflow_name} workflow")
        workflow.add_argument("config")
        workflow.add_argument("--output", help="new artifact bundle directory")
    verify = subcommands.add_parser("bundle-verify", help="verify an artifact bundle")
    verify.add_argument("directory")

    prepare = subcommands.add_parser("prepare", help="prepare an immutable synthetic QAOA bundle")
    prepare.add_argument("config")
    prepare.add_argument("--reps", type=int, default=1)
    prepare.add_argument("--shots", type=int, default=128)
    prepare.add_argument("--output", help="new artifact bundle directory")

    preview = subcommands.add_parser(
        "transpile-preview", help="transpile an exact prepared bundle for review"
    )
    preview.add_argument("config", nargs="?", help="legacy config source when no bundle is given")
    preview.add_argument("--prepared-bundle", help="verified prepare bundle directory")
    _add_backend_arguments(preview)
    preview.add_argument("--reps", type=int, default=1)
    preview.add_argument("--shots", type=int, default=128)
    preview.add_argument("--optimization-level", type=int, default=2)
    preview.add_argument("--seed-transpiler", type=int, default=0)
    preview.add_argument("--output", help="new reviewed preview bundle directory")

    submit = subcommands.add_parser(
        "submit", help="dry-run, or submit an exact reviewed IBM preview with confirmation"
    )
    submit.add_argument("config", nargs="?", help="legacy dry-run config source")
    submit.add_argument("--reviewed-preview", help="verified transpilation preview bundle")
    submit.add_argument("--reviewed-preview-sha256", help="digest copied from reviewed preview")
    _add_backend_arguments(submit)
    submit.add_argument("--reps", type=int, default=1)
    submit.add_argument("--shots", type=int, default=128)
    submit.add_argument("--optimization-level", type=int, default=2)
    submit.add_argument("--seed-transpiler", type=int, default=0)
    submit.add_argument("--output", help="new submission-receipt bundle directory")
    submit.add_argument("--confirm-hardware", action="store_true")
    return parser


def _add_backend_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--provider", choices=("fake", "local", "ibm"), default="fake")
    parser.add_argument("--backend-qubits", type=int, default=7)
    parser.add_argument("--backend-name", help="required for explicit IBM Runtime access")


def _manifest_payload(benchmark: str) -> dict[str, object]:
    manifest = (
        production_csla_manifest()
        if benchmark == "production"
        else synthetic_toy_benchmark().manifest
    )
    registry = VariableRegistry.from_manifest(manifest)
    return {
        "benchmark_id": manifest.benchmark_id,
        "origin": manifest.origin.value,
        "description": manifest.description,
        "gate_count": len(manifest.gates),
        "insertion_count": len(manifest.insertion_sites),
        "variable_count": len(registry.variables),
        "registry_sha256": registry.digest,
    }


def _encode_payload(config_path: str) -> dict[str, object]:
    config = load_problem_config(config_path)
    if config.origin is DataOrigin.PRODUCTION:
        require_production_data(production_csla_manifest(), None)
        raise AssertionError("unreachable")
    benchmark = synthetic_toy_benchmark()
    if config.benchmark != benchmark.manifest.benchmark_id:
        raise QcoError(f"unknown synthetic benchmark: {config.benchmark}")
    registry = VariableRegistry.from_manifest(benchmark.manifest)
    qubo = encode_one_hot(registry, config.one_hot_penalty)
    return {
        "origin": DataOrigin.SYNTHETIC.value,
        "notice": config.notice,
        "seed": config.seed,
        "qubo": qubo.semantic_payload(),
        "qubo_sha256": qubo.digest,
    }


def _doctor_payload() -> dict[str, object]:
    """Run local checks only; never construct an IBM Runtime service."""
    config_path = Path("configs/toy-synthetic.yaml")
    config_ok = False
    if config_path.is_file():
        load_problem_config(config_path)
        config_ok = True
    with tempfile.TemporaryDirectory(prefix="qco-doctor-") as directory:
        probe = Path(directory, "write-test")
        probe.write_text("ok", encoding="utf-8")
        artifact_writable = probe.read_text(encoding="utf-8") == "ok"
    qubo, _ = build_synthetic_toy_qubo(one_hot_penalty=20.0)
    circuit = build_qaoa_circuit(qubo_to_ising(qubo), reps=1)
    sample = sample_local_shots(circuit, (0.1, 0.2), qubo, shots=8, seed=0, top_k=8)
    packages = {
        name: importlib.metadata.version(name)
        for name in ("qiskit", "qiskit-aer", "qiskit-ibm-runtime")
    }
    credentials_present = bool(
        os.environ.get("QISKIT_IBM_TOKEN") or os.environ.get("QISKIT_IBM_INSTANCE")
    )
    return {
        "python": sys.version.split()[0],
        "packages": packages,
        "config_parse": config_ok,
        "artifact_directory_writable": artifact_writable,
        "local_simulator": {
            "ok": True,
            "shots": 8,
            "observed": sum(r.count for r in sample.samples),
        },
        "ibm_credentials_in_environment": credentials_present,
        "ibm_connector_importable": True,
        "qpu_contacted": False,
    }


def _serialized_float(value: object) -> float:
    if isinstance(value, str) and (value.startswith("0x") or value.startswith("-0x")):
        return float.fromhex(value)
    return float(value)  # type: ignore[arg-type]


def _load_qubo(path: str | Path) -> SparseQubo:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    payload = raw.get("qubo", raw) if isinstance(raw, dict) else raw
    if not isinstance(payload, dict) or payload.get("schema") != "qco.sparse-qubo.v1":
        raise QcoError("problem must contain a qco.sparse-qubo.v1 payload")
    names = payload.get("variable_names")
    terms = payload.get("terms")
    if not isinstance(names, list) or not isinstance(terms, list):
        raise QcoError("problem variable_names and terms must be JSON arrays")
    try:
        return SparseQubo.from_terms(
            tuple(str(name) for name in names),
            ((int(term[0]), int(term[1]), _serialized_float(term[2])) for term in terms),
            _serialized_float(payload.get("offset", 0.0)),
        )
    except (IndexError, TypeError, ValueError) as error:
        raise QcoError(f"invalid sparse QUBO payload: {error}") from error


def _build_qubo_payload(config: str, output: str | None) -> dict[str, object]:
    payload = _encode_payload(config)
    if output:
        target = Path(output)
        if target.suffix.lower() != ".json":
            target = target / "problem.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            raise QcoError(f"refusing to overwrite existing problem: {target}")
        target.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        payload["problem_path"] = str(target)
    return payload


def _solve_payload(args: argparse.Namespace) -> dict[str, object]:
    qubo = _load_qubo(args.problem)
    if args.solver == "exact":
        result = solve_exact(qubo, max_variables=args.max_variables, top_k=min(10, 1 << qubo.size))
        expected = None
    else:
        circuit = build_qaoa_circuit(qubo_to_ising(qubo), args.reps)
        parameters = tuple(0.1 if index % 2 == 0 else 0.2 for index in range(2 * args.reps))
        top_k = min(max(args.shots, 10), 1 << qubo.size)
        if args.backend == "statevector":
            result = sample_statevector_exact(
                circuit, parameters, qubo, top_k=top_k, force=args.force
            )
            expected = statevector_expected_energy(circuit, parameters, qubo, force=args.force)
        else:
            result = sample_local_shots(
                circuit,
                parameters,
                qubo,
                shots=args.shots,
                seed=args.seed,
                top_k=top_k,
                force=args.force,
            )
            expected = sum(
                sample.energy * float(sample.probability or 0.0) for sample in result.samples
            )
    payload: dict[str, object] = {
        "problem_sha256": qubo.digest,
        "solver": result.solver,
        "best": sample_payload(result.best),
        "result": solver_result_payload(result),
    }
    if expected is not None:
        payload["expected_energy"] = expected
        payload["probability_mass"] = sum(
            float(sample.probability or 0.0) for sample in result.samples
        )
    return payload


def _adapter(provider: str, qubits: int, backend_name: str | None = None) -> BackendAdapter:
    if provider == "fake":
        return FakeBackendAdapter(qubits, seed=0)
    if provider == "local":
        return LocalBackendAdapter(qubits, seed=0)
    if not backend_name:
        raise QcoError("--backend-name is required for provider ibm")
    return IBMRuntimeAdapter.from_saved_account(backend_name)


def _prepared_payload(
    args: argparse.Namespace,
) -> tuple[PreparedBundle, SparseQubo, dict[str, object]]:
    if not args.config:
        raise QcoError("a config path is required when no prepared/reviewed bundle is supplied")
    config = load_problem_config(args.config)
    if config.origin is DataOrigin.PRODUCTION:
        require_production_data(production_csla_manifest(), None)
        raise AssertionError("unreachable")
    benchmark = synthetic_toy_benchmark()
    if config.benchmark != benchmark.manifest.benchmark_id:
        raise QcoError(f"unknown synthetic benchmark: {config.benchmark}")
    registry = VariableRegistry.from_manifest(benchmark.manifest)
    qubo = encode_one_hot(registry, config.one_hot_penalty)
    circuit = build_qaoa_circuit(qubo_to_ising(qubo), args.reps)
    parameters = tuple(0.1 if index % 2 == 0 else 0.2 for index in range(2 * args.reps))
    prepared = PreparedBundle.create(qubo, circuit, parameters, shots=args.shots)
    payload: dict[str, object] = {
        "origin": "SYNTHETIC",
        "notice": config.notice,
        "prepared_sha256": prepared.digest,
        "qubits": prepared.qubit_count,
        "shots": prepared.shots,
    }
    return prepared, qubo, payload


def _workflow_payload(args: argparse.Namespace) -> dict[str, object]:
    config = load_workflow_config(args.config)
    if config.workflow != args.command:
        raise QcoError(
            f"config workflow {config.workflow!r} does not match command {args.command!r}"
        )
    if config.origin is not DataOrigin.SYNTHETIC:
        require_production_data(production_csla_manifest(), None)
        raise AssertionError("unreachable")
    benchmark = synthetic_toy_benchmark()
    if config.benchmark != benchmark.manifest.benchmark_id:
        raise QcoError(f"unknown synthetic benchmark: {config.benchmark}")
    qubo, registry = build_synthetic_toy_qubo(one_hot_penalty=config.one_hot_penalty)
    if args.command == "direct":
        result = run_direct_workflow(
            qubo,
            registry,
            seed=config.seed,
            exact_max_variables=config.exact_max_variables,
            sa_steps=config.sa_steps,
            local_starts=config.local_starts,
        )
        result_payload: dict[str, object] = {
            "best": sample_payload(result.best),
            "exact": solver_result_payload(result.exact),
            "greedy": solver_result_payload(result.greedy),
            "simulated_annealing": solver_result_payload(result.simulated_annealing),
            "local_search": solver_result_payload(result.local_search),
        }
    elif args.command == "scaling":
        scaling = run_scaling_workflow(
            qubo,
            registry,
            sizes=config.scaling_sizes,
            exact_max_variables=config.exact_max_variables,
        )
        result_payload = {
            "best": sample_payload(scaling.best),
            "baseline": sample_payload(scaling.baseline),
            "points": tuple(
                {
                    "requested_size": point.requested_size,
                    "active_indices": point.active_indices,
                    "restricted_qubo_digest": point.restricted_qubo_digest,
                    "restricted_result": solver_result_payload(point.restricted_result),
                    "lifted": sample_payload(point.lifted),
                }
                for point in scaling.points
            ),
        }
    else:
        provider = (
            LocalQaoaProposalProvider(config.qaoa_reps, config.qaoa_maxiter)
            if any(method.value == "qaoa" for method in config.hybrid_methods)
            else None
        )
        hybrid = run_hybrid_workflow(
            qubo,
            registry,
            seed=config.seed,
            iterations=config.hybrid_iterations,
            active_size=config.hybrid_active_size,
            methods=config.hybrid_methods,
            qaoa_provider=provider,
        )
        result_payload = {
            "initial": sample_payload(hybrid.initial),
            "best": sample_payload(hybrid.best),
            "steps": tuple(asdict(step) for step in hybrid.steps),
        }
    bundle = build_run_bundle(
        workflow=args.command,
        origin=DataOrigin.SYNTHETIC,
        notice=config.notice,
        seed=config.seed,
        config=asdict(config),
        qubo=qubo,
        result=result_payload,
    )
    payload: dict[str, object] = {
        "workflow": args.command,
        "origin": "SYNTHETIC",
        "notice": config.notice,
        "qubo_sha256": qubo.digest,
        "bundle_sha256": bundle.digest,
        "result": result_payload,
    }
    if args.output:
        output = bundle.write(args.output)
        payload["artifact_directory"] = str(output)
    return payload


def _preview_payload(preview: TranspilationPreview) -> dict[str, object]:
    return {
        "preview_sha256": preview.digest,
        "backend": preview.backend.name,
        "backend_sha256": preview.backend.digest,
        "metrics": {
            "depth": preview.metrics.depth,
            "size": preview.metrics.size,
            "width": preview.metrics.width,
            "two_qubit_operations": preview.metrics.two_qubit_operations,
            "operation_counts": dict(preview.metrics.operation_counts),
            "final_layout": preview.metrics.final_layout,
        },
    }


def _artifact_config(
    source: ArtifactBundle | None, args: argparse.Namespace
) -> Mapping[str, object]:
    if source is not None:
        return {"source_bundle_sha256": source.digest}
    return asdict(load_problem_config(args.config))


def _write_execution_bundle(
    args: argparse.Namespace,
    *,
    source: ArtifactBundle | None,
    qubo: SparseQubo,
    prepared: PreparedBundle,
    preview: TranspilationPreview | None,
    payload: Mapping[str, object],
) -> str | None:
    if not args.output:
        return None
    bundle = build_run_bundle(
        workflow=args.command,
        origin=DataOrigin.SYNTHETIC,
        notice="SYNTHETIC execution artifact — no physical benchmark data",
        seed=0,
        config=_artifact_config(source, args),
        qubo=qubo,
        result=payload,
        prepared=prepared,
        preview=preview,
    )
    bundle.write(args.output)
    return bundle.digest


def _dispatch_execution(args: argparse.Namespace) -> dict[str, object]:
    source: ArtifactBundle | None = None
    loaded_preview: TranspilationPreview | None = None
    if args.command == "submit" and args.reviewed_preview:
        source, qubo, prepared, loaded_preview = load_preview_bundle(args.reviewed_preview)
        payload: dict[str, object] = {
            "origin": "SYNTHETIC",
            "notice": "SYNTHETIC reviewed preview artifact",
            "prepared_sha256": prepared.digest,
            **_preview_payload(loaded_preview),
        }
    elif args.command == "transpile-preview" and args.prepared_bundle:
        source, qubo, prepared = load_prepared_bundle(args.prepared_bundle)
        payload = {
            "origin": "SYNTHETIC",
            "notice": "SYNTHETIC prepared artifact",
            "prepared_sha256": prepared.digest,
            "qubits": prepared.qubit_count,
            "shots": prepared.shots,
        }
    else:
        prepared, qubo, payload = _prepared_payload(args)

    if getattr(args, "confirm_hardware", False):
        if args.provider != "ibm":
            raise QcoError("--confirm-hardware requires --provider ibm")
        if loaded_preview is None:
            raise QcoError("--confirm-hardware requires --reviewed-preview")
        if not args.reviewed_preview_sha256:
            raise QcoError("--confirm-hardware requires --reviewed-preview-sha256")
        if loaded_preview.digest != args.reviewed_preview_sha256:
            raise QcoError("reviewed preview digest does not match before provider access")

    adapter = _adapter(args.provider, args.backend_qubits, args.backend_name)
    preview = loaded_preview or transpile_preview(
        prepared,
        adapter,
        optimization_level=args.optimization_level,
        seed_transpiler=args.seed_transpiler,
    )
    payload.update(_preview_payload(preview))
    if args.command == "submit":
        receipt = submit_preview(
            prepared,
            preview,
            adapter,
            confirm_hardware=args.confirm_hardware,
            reviewed_preview_digest=args.reviewed_preview_sha256,
        )
        payload.update(
            {
                "dry_run": receipt.dry_run,
                "submitted": receipt.submitted,
                "job_id": receipt.job_id,
                "message": receipt.message,
            }
        )
    bundle_digest = _write_execution_bundle(
        args,
        source=source,
        qubo=qubo,
        prepared=prepared,
        preview=preview,
        payload=payload,
    )
    if bundle_digest is not None:
        payload.update({"artifact_directory": args.output, "bundle_sha256": bundle_digest})
    return payload


def _dispatch(args: argparse.Namespace) -> dict[str, object]:
    if args.command == "doctor":
        return _doctor_payload()
    if args.command == "manifest":
        return _manifest_payload(args.benchmark)
    if args.command == "encode-one-hot":
        return _encode_payload(args.config)
    if args.command == "build-qubo":
        return _build_qubo_payload(args.config, args.output)
    if args.command == "solve":
        return _solve_payload(args)
    if args.command in {"direct", "scaling", "hybrid"}:
        return _workflow_payload(args)
    if args.command == "bundle-verify":
        bundle = load_bundle(args.directory)
        return {"valid": True, "bundle_sha256": bundle.digest}
    if args.command == "backend-inspect":
        descriptor = _adapter(args.provider, args.qubits).descriptor
        return {
            "name": descriptor.name,
            "provider": descriptor.provider,
            "num_qubits": descriptor.num_qubits,
            "operation_names": descriptor.operation_names,
            "backend_sha256": descriptor.digest,
            "target_sha256": descriptor.target_digest,
            "calibration_timestamp": descriptor.calibration_timestamp,
            "hardware": descriptor.hardware,
        }
    if args.command == "prepare":
        prepared, qubo, payload = _prepared_payload(args)
        if args.output:
            config = load_problem_config(args.config)
            bundle = build_run_bundle(
                workflow="prepare",
                origin=DataOrigin.SYNTHETIC,
                notice=config.notice,
                seed=config.seed,
                config=asdict(config),
                qubo=qubo,
                result=payload,
                prepared=prepared,
            )
            bundle.write(args.output)
            payload.update({"artifact_directory": args.output, "bundle_sha256": bundle.digest})
        return payload
    return _dispatch_execution(args)


def main(argv: Sequence[str] | None = None) -> int:
    """Run the qco command and return a process status."""
    args = _parser().parse_args(argv)
    try:
        payload = _dispatch(args)
    except (QcoError, OSError) as error:
        print(f"qco: error: {error}", file=sys.stderr)
        return 2
    print(json.dumps(payload, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
