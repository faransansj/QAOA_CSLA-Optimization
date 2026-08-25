# Reproducibility

- Pin the environment with `uv.lock` and run `uv sync --all-groups --all-extras`.
- Set every stochastic seed in YAML or function arguments.
- Use canonical upper-triangular QUBOs and the central bit-order adapter.
- Keep transpiler optimization level and `seed_transpiler` in the preview.
- Bind previews to a digest of target topology, qargs, instruction errors/durations, `dt`, and an optional provider calibration timestamp.
- Store artifacts with `build_run_bundle`; verify with `qco bundle-verify`.
- Compare `problem_digest`, `config_digest`, run ID, software versions, and file checksums.

Run IDs exclude timestamps, paths, dictionary insertion order, and object identity. Floats use finite canonical hexadecimal representation. QPY is retained for faithful Qiskit reconstruction; semantic circuit hashes avoid QPY container metadata. Bundle checksums bind the exact QPY bytes delivered.

Reproducibility does not repair missing source data. A production run requires sourced characterization and units. Results can still differ across declared software versions or backend calibration snapshots. BackendV2 target changes create a distinct target and preview digest. Providers that do not expose a calibration timestamp record `null` rather than inventing one.
