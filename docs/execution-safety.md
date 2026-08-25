# Execution safety

## Local solvers

All solvers return immutable `SolverResult` and `SampleRecord` values. Exact enumeration checks `max_variables` before enumerating. Greedy and structured local search use deterministic best-improvement ordering. Simulated annealing and multi-start search use explicit seeds. Structured moves swap one-hot selections atomically; only insertion variables receive single-bit flips.

## QAOA convention

For depth `p`, parameter values are always interleaved:

```text
gamma_0, beta_0, gamma_1, beta_1, ..., gamma_p-1, beta_p-1
```

Cost layers use `rz(2*gamma*h_i)` and `rzz(2*gamma*J_ij)`. Mixer layers use `rx(2*beta)`. Measurement is absent from the reusable circuit and added only at the sampling or submission boundary. All displayed count strings pass through `bit_order.py`.

## Statevector guard

The base estimate is `16 * 2**qubits` bytes for complex128 amplitudes. The guard adds four amplitude copies, a float64 probability array, and 512 bytes for every retained Python sample record. Exact sampling keeps only the requested probability-ranked `top_k`; exact expectation evaluation streams energies without retaining every basis record. Shot sampling accounts for as many records as observed shots. Both paths guard before circuit binding or simulator execution. Execution is rejected when the estimate exceeds the configured limit. `force=True` is an explicit reviewed override and must not be a config default.

## Hardware boundary

The pipeline is:

1. `PreparedBundle` binds QUBO, QPY circuit, ordered parameters, and shots.
2. `TranspilationPreview` binds the prepared hash to backend identity, ISA circuit, pass-manager settings, layout, and metrics.
3. `submit_preview` verifies the prepared/backend identities and requires the caller to repeat the exact reviewed preview digest for confirmation.

Submission is always a dry run unless `confirm_hardware=True` is paired with the exact reviewed digest. CLI `--confirm-hardware` additionally requires `--provider ibm`, an IBM backend name, a verified preview bundle, and `--reviewed-preview-sha256`. IBM Runtime uses `SamplerV2(mode=backend)` and receives the loaded reviewed ISA circuit. Tests inject mock services and never contact IBM Quantum.

Safe preview example:

```bash
uv run qco transpile-preview configs/toy-synthetic.yaml
uv run qco submit configs/toy-synthetic.yaml  # dry run
```
