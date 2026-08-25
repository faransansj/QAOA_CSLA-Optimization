# Hardware execution

No real QPU call is required or performed by the test suite, examples, demos, or CI. IBM behavior is tested only with injected mock services.

## Review chain

1. Create a `PreparedBundle` containing the exact QUBO digest, QPY circuit, ordered parameters, and shots.
2. Load that bundle and transpile it with `generate_preset_pass_manager` for one explicit backend.
3. Save and verify the preview bundle. Review depth, operations, two-qubit count, layout, backend target digest, optional calibration timestamp, and preview digest.
4. Submit by loading that same preview bundle and repeating its reviewed digest.
5. Any QUBO, circuit, parameter, shot, backend target, calibration, ISA payload, or preview-digest mismatch blocks submission.

Fake/local preview, with no network or QPU access:

```bash
uv run qco prepare configs/toy-synthetic.yaml --shots 16 --output artifacts/prepared
uv run qco transpile-preview \
  --prepared-bundle artifacts/prepared \
  --provider fake \
  --output artifacts/fake-preview
uv run qco bundle-verify artifacts/fake-preview
uv run qco submit --reviewed-preview artifacts/fake-preview
```

The last command remains a dry run.

## Explicit IBM QPU sequence

The following is a copy-paste template, **not a command run during repository validation**. Replace the backend placeholder only after account, cost, queue, and preview review. The preview and submit commands can contact IBM; the final command can submit paid hardware work.

```bash
export IBM_BACKEND='<reviewed-ibm-backend-name>'
rm -rf artifacts/ibm-prepared artifacts/ibm-preview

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

# REAL HARDWARE SUBMISSION: run only after separate human review.
uv run qco submit \
  --reviewed-preview artifacts/ibm-preview \
  --provider ibm \
  --backend-name "$IBM_BACKEND" \
  --reviewed-preview-sha256 "$REVIEWED_PREVIEW_SHA256" \
  --confirm-hardware
```

The adapter uses `qiskit_ibm_runtime.SamplerV2(mode=backend)` with the loaded ISA circuit. Credentials belong in IBM account storage or environment variables, never repository files. A fake backend is a synthetic compiler/test model, not current hardware calibration.
