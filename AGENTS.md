# Agent instructions

- Use `uv`; do not add a second environment or package manager.
- Keep reusable code in `src/qaoa_circuit_opt`. Keep `experiments/` protocol-only.
- Preserve immutable tuples/bytes at artifact and execution boundaries.
- Route all Qiskit display strings through `bit_order.py`.
- Preserve QUBO offsets during every restriction and conversion.
- Never fabricate NanGate, timing, power, leakage, area, units, netlist, or corner data.
- Label every invented fixture and result `SYNTHETIC`.
- Never call an IBM service or submit hardware work in tests or CI.
- Submission remains dry-run unless the user explicitly supplies `--confirm-hardware` after preview review.
- Run before handoff:
  `uv sync --all-groups --all-extras`, Ruff check/format, `mypy src`, pytest, and coverage.
