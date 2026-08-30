# Implementation report

Generated: 2026-08-25T10:34:51Z; final closeout updated after independent verification.

## Delivered and repaired

Phases 1–6 are implemented. The independent-review findings were reproduced where applicable and repaired:

- QAOA gamma is unbounded by default; deterministic initialization scales with QUBO coefficients. Optional explicit gamma bounds remain available.
- Exact statevector proposals select the probability mode. Shot proposals select the observed count mode. Neither scans nonzero support for the classical minimum.
- Exact expectation streams basis energies without retaining every `SampleRecord`. The memory guard includes amplitude copies, probabilities, and retained Python-record overhead; 24-qubit default execution is blocked above 1 GiB.
- Constant nonempty Hamiltonians bind correctly; zero-qubit QAOA raises `InvalidModelError`.
- Optimization now reports `optimization_estimate` and `final_sample_expectation` separately.
- One-hot simplification validates binary, known, nonempty, disjoint indices.
- Production characterization values must be validated `PhysicalMetrics`; complete mappings of arbitrary objects are rejected.
- Production manifest validation binds benchmark ID, gate names/types/options, and insertion-site identities, not only counts.
- `PreparedBundle.create` reconstructs and compares the expected QAOA circuit for the supplied QUBO.
- Confirmed submission requires the exact reviewed preview digest. The CLI loads prepared and preview bundles instead of rebuilding reviewed state.
- Hybrid artifacts retain raw proposed, repaired, and resulting assignments separately.
- Backend identity includes target topology/qargs, instruction durations/errors, `dt`, and optional calibration timestamp.
- Bundle verification rejects extra/missing payloads and traversal. Payloads are `0444`; bundle directories are `0555`.
- CLI `--confirm-hardware` requires provider `ibm`, backend name, reviewed preview bundle, and repeated reviewed digest. `prepare` no longer advertises backend/transpiler options.
- Final closeout added the originally requested `doctor`, `build-qubo`, and standalone `solve` commands, with exact and guarded local-QAOA paths.
- Reviewed-preview digest mismatch is now rejected before constructing an IBM provider, with a regression test proving no provider access.
- The user-supplied literature review was converted into `docs/literature_basis.md`, with an evidence hierarchy, primary-checked claims, applicability limits, and an explicit no-inference policy for missing CSLA data.

## Environment actually used

- `uv 0.10.0`
- Python `3.13.5`
- Qiskit `2.5.2`
- Qiskit Aer `0.17.2`
- Qiskit IBM Runtime `0.49.0`

Python 3.12 remains the recommended shared baseline. Validation used the installed Python 3.13.5 environment.

## Final quality commands actually run

```text
uv lock
  Resolved 54 packages

uv sync --all-groups
  Resolved 54 packages
  Audited 52 packages

uv sync --all-groups --all-extras
  Resolved 54 packages
  Audited 52 packages

uv run ruff check .
  All checks passed!

uv run ruff format --check .
  51 files already formatted

uv run mypy src
  Success: no issues found in 21 source files

uv run pytest -q
  79 passed in 1.27s

uv run pytest --cov=qaoa_circuit_opt --cov-report=term-missing
  79 passed in 1.33s
  Total coverage: 87.72%
  Required threshold: 85%
```

GitHub Actions is defined in `.github/workflows/ci.yml`. Equivalent commands passed locally. Hosted GitHub Actions was not run in this session.

## Demonstrations actually run

Temporary artifact root:

```text
/tmp/qco-repair-final.OL5eCJ
```

### Production structure and missing-data boundary

```text
uv run qco manifest production
  origin: PRODUCTION
  variable_count: 109
  registry SHA-256: 97b6df967908dcbd4c37df13c7914094b5c6c6c5e1dc6bb4f0db6f2c987ea772

uv run qco encode-one-hot configs/csla4-production-incomplete.yaml
  exit: 2
  qco: error: production CSLA requires real NanGate cell, timing, power,
  area, units, and source data
```

This validates structural identity only. It does not validate NanGate characterization.

### Synthetic encoding and workflows

All objective values below are explicitly **SYNTHETIC** and have no physical/NanGate meaning.

```text
uv run qco encode-one-hot configs/toy-synthetic.yaml
  QUBO SHA-256: 65aad117494db5768e984dfe94fc9dc56fa7532ad25b64147a640ade480cc5a7

uv run qco direct configs/direct-synthetic.yaml --output /tmp/qco-repair-final.OL5eCJ/direct
  best energy: 8.849999999999994
  bundle SHA-256: 4be74ebd8d492a2b93f58afe1091528fc649b812cf5c0117cf46440c11483318

uv run qco scaling configs/scaling-synthetic.yaml --output /tmp/qco-repair-final.OL5eCJ/scaling
  best energy: 8.849999999999994
  bundle SHA-256: d20a2e24ed89832fb4286161f66b8e07231e646094f6d7cfa9c6950f90b14724

uv run qco hybrid configs/hybrid-synthetic.yaml --output /tmp/qco-repair-final.OL5eCJ/hybrid
  best energy: 8.849999999999994
  bundle SHA-256: 9866b571655b8d947b21ca103ddbe8a2d4129608be81e24c65e4212150eb69d2

uv run qco hybrid configs/hybrid-qaoa-synthetic.yaml
  best energy: 8.849999999999994
  bundle SHA-256: 5f9b59abbe28ff510f6f8ccaf876d1768bfb319a4dca6013dc2d2536c74ca3f2
```

Hybrid hashes changed from the pre-review implementation because artifacts now preserve proposed, repaired, and resulting bitstrings separately.

### Local QAOA semantics

One-layer exact local statevector execution at parameters `(0.1, 0.2)`:

```text
solver: qaoa_statevector_mode
probability-mode energy: 90.75
probability-mode registry bits: (0, 0, 0, 0, 0, 0, 1)
mode probability: 0.021959651559444286
full expected energy: 60.18621248986367
guarded estimate: 14336 bytes
```

The mode is intentionally not relabeled as the minimum-energy state. Regression tests also prove that scale-sensitive gamma values above `2*pi` are accepted and that constant Hamiltonians bind.

### Fake backend and exact artifact chain

```text
uv run qco backend-inspect --qubits 7
  backend: generic_backend_7q
  backend SHA-256: 56e541c4deca666a234b6c3df295246c028880a403b5b9f2c3ddab61f54d7d9d
  target SHA-256: 6f6945c3b6c5a3753c508e928c91e7cbeebcfafe61f3557990a8d1d76fec626b

uv run qco prepare configs/toy-synthetic.yaml --shots 16 \
  --output /tmp/qco-repair-final.OL5eCJ/prepared
  prepared SHA-256: 017dbff8fbc3e882d673155086d43f9a18528423a5769c5f58882599b4c5c4ea
  bundle SHA-256: 9fa4afdedd1021e3f08f8bef85ed738a1ccd48f03bbb4bd24a43c01c8cad50e4

uv run qco transpile-preview \
  --prepared-bundle /tmp/qco-repair-final.OL5eCJ/prepared \
  --provider fake \
  --output /tmp/qco-repair-final.OL5eCJ/fake-preview
  depth: 12
  two-qubit operations: 6
  preview SHA-256: a3432eb6de058c09a65ec2d647899e31bc8fad3ee25556a3a613a8a8cc8b2aac
  bundle SHA-256: fcb1ac8676521c1e8da6cda4d466df3595000e2b1ce718d71e1535bb148d704f

uv run qco bundle-verify /tmp/qco-repair-final.OL5eCJ/fake-preview
  valid: true
  bundle SHA-256: fcb1ac8676521c1e8da6cda4d466df3595000e2b1ce718d71e1535bb148d704f

uv run qco submit --reviewed-preview /tmp/qco-repair-final.OL5eCJ/fake-preview
  dry_run: true
  submitted: false
  job_id: null
  preview SHA-256: a3432eb6de058c09a65ec2d647899e31bc8fad3ee25556a3a613a8a8cc8b2aac
```

No backend submission occurred in this flow.

## IBM/QPU behavior explicitly not run

- No Runtime job was submitted and no QPU execution, queue entry, billing event, session, or hardware result occurred.
- During independent verification, a deliberately fake backend name was supplied with complete IBM confirmation arguments. A pre-existing saved account allowed `QiskitRuntimeService` construction and an IBM Cloud **metadata lookup**; it failed with `QiskitBackendNotFoundError` before transpilation or submission. This corrected an earlier report statement that no service was created.
- The CLI now validates a reviewed-preview digest mismatch before provider construction, so that failure path makes no cloud request.
- No real backend was successfully discovered, inspected, or transpiled against.
- IBM Runtime execution is covered only by injected mock-service and mock-`SamplerV2` tests.
- Live target/calibration drift, provider timestamp availability, queue behavior, and hardware quality remain unverified.

## Copy-paste IBM QPU sequence — NOT RUN

This template can contact IBM during preview and can submit paid hardware work on the final command. Replace the placeholder and review account, backend, cost, queue, target digest, transpilation metrics, and preview digest first.

```bash
export IBM_BACKEND='<reviewed-ibm-backend-name>'

uv run qco prepare configs/toy-synthetic.yaml \
  --shots 128 \
  --output artifacts/ibm-prepared

uv run qco transpile-preview \
  --prepared-bundle artifacts/ibm-prepared \
  --provider ibm \
  --backend-name "$IBM_BACKEND" \
  --optimization-level 2 \
  --seed-transpiler 0 \
  --output artifacts/ibm-preview \
  | tee /tmp/qco-ibm-preview.json

uv run qco bundle-verify artifacts/ibm-preview
export REVIEWED_PREVIEW_SHA256="$(uv run python -c \
  'import json; print(json.load(open("/tmp/qco-ibm-preview.json"))["preview_sha256"])')"
printf 'Review preview SHA-256: %s\n' "$REVIEWED_PREVIEW_SHA256"

# REAL HARDWARE SUBMISSION — requires separate human approval.
uv run qco submit \
  --reviewed-preview artifacts/ibm-preview \
  --provider ibm \
  --backend-name "$IBM_BACKEND" \
  --reviewed-preview-sha256 "$REVIEWED_PREVIEW_SHA256" \
  --confirm-hardware
```

## Missing production CSLA data

The repository still lacks the artifacts required for any production CSLA claim: source netlist, Liberty file and version, actual NanGate cell names/tables, PVT corner, voltage, temperature, slew/load assumptions, units, timing paths/slack, extracted dynamic/internal power, leakage, area, original production QUBO coefficients, and raw experiment seeds/results.

Therefore production objective construction remains blocked by `MissingBenchmarkDataError`. No synthetic value or result in this repository is presented as NanGate, sign-off, silicon, or quantum-advantage evidence.

## Final standalone CLI closeout

The final verifier found that `doctor` and standalone exact/QAOA solve commands were absent. They were implemented and verified after the workflow:

```text
uv run qco doctor
  local simulator: 8/8 shots observed
  qpu_contacted: false

uv run qco solve --problem data/examples/toy_qubo.json --solver exact
  best synthetic one-hot-penalty energy: 0.0
  bits: [0, 1, 0, 1, 0, 1, 0]

uv run qco solve --problem data/examples/toy_qubo.json --solver qaoa --backend statevector
  probability-mode energy: 90.0
  probability: 0.010433452269966292
  exact expected energy: 49.555498379829054
  retained probability mass: 0.9999999999999993
```

This standalone serialized QUBO contains the one-hot penalty model only, so its exact value is not the same objective as the richer synthetic workflow demonstration (`8.85`). Neither value has physical CSLA/NanGate meaning.
