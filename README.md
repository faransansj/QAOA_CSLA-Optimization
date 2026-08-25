# qaoa-circuit-opt

A typed, reproducible research codebase for circuit-optimization QUBOs and explicit QAOA workflows.

## Status

The implemented monorepo includes immutable models, deterministic registration/artifacts, sparse QUBO and Ising mathematics, classical and QAOA execution, direct/scaling/hybrid workflows, BackendV2 transpilation, and a confirmation-gated hardware boundary.

The production 4-bit CSLA **structure** is fixed at 109 variables:

| Decision category | Variables |
|---|---:|
| XOR: 16 × 2 | 32 |
| AND: 8 × 3 | 24 |
| OR: 8 × 3 | 24 |
| MUX: 5 × 2 | 10 |
| Existing buffer cell: 3 × 3 | 9 |
| Buffer insertion | 10 |
| **Total** | **109** |

No NanGate characterization is bundled. Production construction fails with `MissingBenchmarkDataError` until complete sourced cell names, units, timing, dynamic power, leakage power, and area are supplied. The toy fixture is always labeled **SYNTHETIC**.

## Setup

Use Python 3.12 where possible:

```bash
uv sync --all-groups --all-extras
uv run qco manifest production
uv run qco encode-one-hot configs/toy-synthetic.yaml
uv run qco backend-inspect --qubits 7
uv run qco prepare configs/toy-synthetic.yaml --output artifacts/prepared
uv run qco transpile-preview --prepared-bundle artifacts/prepared --output artifacts/preview
uv run qco submit --reviewed-preview artifacts/preview  # dry run; no backend submission
```

## Workflow quickstart

```bash
uv run qco direct configs/direct-synthetic.yaml --output artifacts/direct
uv run qco scaling configs/scaling-synthetic.yaml --output artifacts/scaling
uv run qco hybrid configs/hybrid-synthetic.yaml --output artifacts/hybrid
uv run qco bundle-verify artifacts/direct
```

Output bundles contain canonical config/problem/result manifests and SHA-256 checksums. QPY and transpilation files are included when those stages are requested. Output paths are never overwritten.

The production config intentionally demonstrates the data-integrity failure:

```bash
uv run qco encode-one-hot configs/csla4-production-incomplete.yaml
```

## Quality gates

```bash
uv run ruff check .
uv run ruff format --check .
uv run mypy src
uv run pytest -q
uv run pytest --cov=qaoa_circuit_opt --cov-report=term-missing
```

Start with [`docs/manual.md`](docs/manual.md). Architecture, protocols, objectives, reproducibility, data contracts, and hardware safety are documented under [`docs/`](docs/).
