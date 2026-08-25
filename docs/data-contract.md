# Data contract

## Origins

`SYNTHETIC` artifacts must contain `SYNTHETIC` in their notice. `PRODUCTION` construction requires a complete record for every gate option: real cell name, delay, dynamic power, leakage power, area, source, and units. Missing or partial characterization raises `MissingBenchmarkDataError`.

## Bundle v1

Required files:

- `config.json`: canonical effective configuration.
- `problem.json`: `qco.sparse-qubo.v1` semantic payload.
- `result.json`: workflow-specific results using shared sample fields.
- `run-manifest.json`: origin, notice, seed, config/problem digests, versions, and run ID.
- `checksums.sha256`: SHA-256 for every payload file.

Optional files when generated:

- `circuit.qpy` and `prepared.json`.
- `isa-circuit.qpy` and `transpilation-preview.json`.

A sample record contains registry-order `bits`, original QUBO `energy`, `count`, and optional `probability`. Hybrid steps separately retain `proposed_bits`, `repaired_bits`, and `result_bits`. No timestamp is part of semantic identity. Paths must be relative, normalized, traversal-free, and listed exactly once in `checksums.sha256`. Verification rejects missing and unexpected payload files. Writers set payloads to `0444` and all bundle directories to `0555`; permissions are an accidental-mutation barrier, while checksums remain the integrity authority.
