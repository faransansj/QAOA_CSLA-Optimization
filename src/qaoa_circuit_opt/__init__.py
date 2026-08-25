"""Reusable core for QAOA circuit optimization research."""

from .artifacts import (
    ArtifactBundle,
    RunManifest,
    build_run_bundle,
    load_bundle,
    load_prepared_bundle,
    load_preview_bundle,
)
from .backends import BackendDescriptor, FakeBackendAdapter, IBMRuntimeAdapter, LocalBackendAdapter
from .benchmarks import production_csla_manifest, synthetic_toy_benchmark
from .encoding import encode_one_hot, simplify_one_hot
from .errors import InvalidModelError, MissingBenchmarkDataError, QcoError
from .execution import PreparedBundle, TranspilationPreview, submit_preview, transpile_preview
from .ising import IsingModel, qubo_to_ising
from .models import (
    CharacterizedCircuit,
    CircuitManifest,
    DataOrigin,
    GateSpec,
    PhysicalMetrics,
    require_production_data,
)
from .optimization import OptimizationMode, QaoaOptimizationResult, optimize_qaoa
from .qaoa import QaoaCircuit, build_qaoa_circuit
from .qubo import QuboTerm, RestrictedQubo, SparseQubo
from .registry import OneHotBlock, Variable, VariableRegistry
from .sampling import sample_local_shots, sample_statevector_exact, statevector_expected_energy
from .solvers import (
    SampleRecord,
    SolverResult,
    solve_exact,
    solve_greedy,
    solve_simulated_annealing,
    solve_structured_local_search,
)
from .workflows import (
    DirectWorkflowResult,
    HybridWorkflowResult,
    LocalQaoaProposalProvider,
    ProposalMethod,
    ScalingWorkflowResult,
    build_synthetic_toy_qubo,
    run_direct_workflow,
    run_hybrid_workflow,
    run_scaling_workflow,
)

__all__ = [
    "ArtifactBundle",
    "BackendDescriptor",
    "CharacterizedCircuit",
    "CircuitManifest",
    "DataOrigin",
    "DirectWorkflowResult",
    "FakeBackendAdapter",
    "GateSpec",
    "HybridWorkflowResult",
    "IBMRuntimeAdapter",
    "InvalidModelError",
    "IsingModel",
    "LocalBackendAdapter",
    "LocalQaoaProposalProvider",
    "MissingBenchmarkDataError",
    "OneHotBlock",
    "OptimizationMode",
    "PhysicalMetrics",
    "PreparedBundle",
    "ProposalMethod",
    "QaoaCircuit",
    "QaoaOptimizationResult",
    "QcoError",
    "QuboTerm",
    "RestrictedQubo",
    "RunManifest",
    "SampleRecord",
    "ScalingWorkflowResult",
    "SolverResult",
    "SparseQubo",
    "TranspilationPreview",
    "Variable",
    "VariableRegistry",
    "build_qaoa_circuit",
    "build_run_bundle",
    "build_synthetic_toy_qubo",
    "encode_one_hot",
    "load_bundle",
    "load_prepared_bundle",
    "load_preview_bundle",
    "optimize_qaoa",
    "production_csla_manifest",
    "qubo_to_ising",
    "require_production_data",
    "run_direct_workflow",
    "run_hybrid_workflow",
    "run_scaling_workflow",
    "sample_local_shots",
    "sample_statevector_exact",
    "simplify_one_hot",
    "solve_exact",
    "solve_greedy",
    "solve_simulated_annealing",
    "solve_structured_local_search",
    "statevector_expected_energy",
    "submit_preview",
    "synthetic_toy_benchmark",
    "transpile_preview",
]
