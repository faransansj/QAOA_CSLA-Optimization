# Architecture

`src/qaoa_circuit_opt` is the reusable library. `experiments/` contains protocol entry points only.

- `models`, `registry`, `qubo`, `ising`, `encoding`: immutable mathematical core.
- `solvers`: shared classical result interface and deterministic/seeded baselines.
- `qaoa`, `bit_order`, `sampling`, `optimization`: explicit QAOA and local execution.
- `backends`, `execution`: BackendV2 adapters and prepare/preview/confirm safety boundary.
- `workflows`: direct, nested scaling, and hybrid composition.
- `artifacts`: deterministic provenance, shared files, and SHA-256 verification.
- `cli`: delivery surface; it contains no objective or solver implementation.

Dependencies point inward toward the mathematical core. IBM Runtime is isolated behind `IBMRuntimeAdapter`; tests inject services. Production structure and production characterization remain separate types.
