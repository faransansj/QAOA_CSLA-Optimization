# Research objectives

1. Reproduce QUBO, Ising, solver, and QAOA behavior from declared inputs.
2. Compare exact, greedy, simulated annealing, structured local search, and QAOA under explicit budgets.
3. Study nested active-subproblem scaling without changing fixed-variable energy semantics.
4. Evaluate hybrid proposal quality separately from repair and acceptance.
5. Measure transpilation cost before considering hardware execution.
6. Preserve raw assignments, objectives, seeds, versions, and checksums.

## Non-claims

The bundled synthetic fixture does not model silicon. The repository does not reproduce the reported NanGate 45 nm results because the source netlist, Liberty characterization, corner, loads, units, timing paths, and raw experiment data are missing. QAOA sampling success is not evidence of physical design improvement or quantum advantage.
