# User manual

## Install

```bash
uv sync --all-groups --all-extras
uv run qco doctor
```

`doctor` checks package imports, configuration parsing, artifact writability, and an eight-shot local simulation. It reports whether IBM environment variables exist but does not construct an IBM service or contact a QPU.

## Inspect, encode, and solve

```bash
uv run qco manifest toy
uv run qco manifest production
uv run qco encode-one-hot configs/toy-synthetic.yaml
uv run qco build-qubo \
  --config configs/toy-synthetic.yaml \
  --output artifacts/toy-qubo
uv run qco solve \
  --problem artifacts/toy-qubo/problem.json \
  --solver exact
uv run qco solve \
  --problem artifacts/toy-qubo/problem.json \
  --solver qaoa \
  --backend statevector
```

The serialized example `data/examples/toy_qubo.json` is also available. Local statevector execution is guarded by a conservative memory estimate; oversized requests fail unless `--force` is supplied explicitly.

## Run workflows

```bash
uv run qco direct configs/direct-synthetic.yaml --output artifacts/direct
uv run qco scaling configs/scaling-synthetic.yaml --output artifacts/scaling
uv run qco hybrid configs/hybrid-synthetic.yaml --output artifacts/hybrid
uv run qco bundle-verify artifacts/direct
```

Output directories must not already exist. Bundle files are written read-only. All included examples are synthetic.

## Local QAOA and compiler preview

```bash
uv run qco prepare configs/toy-synthetic.yaml --output artifacts/prepared
uv run qco transpile-preview \
  --prepared-bundle artifacts/prepared \
  --provider fake \
  --output artifacts/fake-preview
uv run qco bundle-verify artifacts/fake-preview
uv run qco submit --reviewed-preview artifacts/fake-preview
```

The last command loads the exact reviewed preview and remains a dry run. `prepare` exposes only preparation options; backend and transpiler options belong to `transpile-preview`. Confirmed CLI submission accepts only `--provider ibm` plus the exact reviewed preview digest. See `hardware-execution.md` before any IBM access.
