# Research objectives

The claims, hypotheses, applicability boundaries, and primary-paper reading sequence behind these objectives are maintained in [`literature_basis.md`](literature_basis.md). Literature from other problem families motivates experiments but does not predict CSLA or IBM hardware outcomes.

1. Freeze one provenance-complete, reproducibly generated NanGate45 CSLA full QUBO.
2. Test whether active-subproblem scale has an empirical sweet spot between wider design-space access and real-QPU degradation, measured by full-circuit optimization utility.
3. Preserve fixed-variable energy semantics, QUBO offsets, immutable assignments, bit ordering, seeds, versions, and checksums.
4. Validate generation, independent objective evaluation, QUBO, and Ising energies before scaling.
5. Measure transpilation and hardware degradation without changing the frozen benchmark, objective weights, or active sets after results are observed.
6. Keep the legacy 109-variable benchmark as background forensic recovery only; never infer missing artifacts.

## Non-claims

The bundled synthetic fixture does not model silicon. The new benchmark remains `PARTIAL_BLOCKED` until approved RTL and all declared physical-design inputs are present and validated. The archived `pilot_scaling_v1` 6Q/12Q/24Q runs validate only the hardware pipeline and do not answer the sweet-spot RQ. QAOA sampling success is not evidence of physical design improvement or quantum advantage.
