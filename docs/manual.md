# User manual

## Install

```bash
uv sync --all-groups --all-extras
```

## Inspect and encode

```bash
uv run qco manifest toy
uv run qco manifest production
uv run qco encode-one-hot configs/toy-synthetic.yaml
```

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
