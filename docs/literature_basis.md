# Literature basis and evidence policy

This document turns the supplied report, **Curated Literature Basis for QAOA-Based Gate-Level Circuit Optimization**, into an evidence map for this repository. It is not a claim that QAOA outperforms classical optimization.

## Source provenance

- User-supplied PDF: `/Users/midori/Downloads/Curated Literature Basis for QAOA-Based Gate-Level Circuit Optimization.pdf`
- SHA-256: `7933ae032abdfb3c7abf0ae2492f082d8260c51bccf5150e7fb0dbf3e1a1b2f1`
- Reviewed: 2026-08-25
- Scope stated by the report: Direct QAOA, hardware/scaling characterization, and hybrid QAOA seeding or local escape for a fixed 4-bit CSLA implementation-selection QUBO.

The PDF is a curated secondary report. A claim enters an experiment protocol only after checking the cited primary paper. Four central claims were cross-checked against primary publication or arXiv pages while this document was prepared; they are marked **primary-checked** below. The remaining entries are **report-curated** and must be checked before manuscript citation.

## Evidence rules

1. **Data outranks analogy.** A result on MaxCut, MIS, portfolio optimization, or a different processor motivates a test; it does not predict the CSLA result.
2. **Peer-reviewed primary sources outrank reviews and preprints.** Reviews organize the field. They do not replace the underlying experiment or theorem.
3. **A preprint is a research lead, not settled evidence.** Record its version and retrieval date.
4. **Do not infer hardware performance from logical-qubit count.** Report layout, transpiled depth, two-qubit gates, routing, calibration, shots, queue time, and execution time.
5. **Do not infer quantum advantage from low energy.** Use matched classical budgets and report distributions, feasibility, runtime, and resource cost.
6. **Separate supported facts, project hypotheses, and project choices.** The labels below are normative for protocols and reports.
7. **Freeze evidence.** A confirmatory run records the bibliography version alongside config, QUBO, circuit, backend, and calibration hashes.

## Core theoretical chain

| Layer | Evidence | What it supports here | What it does not support |
|---|---|---|---|
| QAOA definition | Farhi, Goldstone, and Gutmann (2014), [arXiv:1411.4028](https://doi.org/10.48550/arXiv.1411.4028) | Alternating cost and mixer layers with `2p` variational angles | Practical advantage for CSLA or present hardware |
| QUBO/Ising modeling | Lucas (2014), [Frontiers in Physics 2:5](https://doi.org/10.3389/fphy.2014.00005) | Penalty-based binary modeling and Ising formulations | A validated CSLA timing/power model or a correct penalty magnitude |
| Constrained alternating operators | Hadfield et al. (2019), [Algorithms 12(2):34](https://doi.org/10.3390/a12020034) — **primary-checked** | Mixers can be designed to remain in a feasible subspace; design criteria for constrained problems | That a one-hot-preserving mixer is shallower or better after CSLA transpilation |
| Parameter behavior | Zhou et al. (2020), [Physical Review X 10, 021067](https://doi.org/10.1103/PhysRevX.10.021067) | Parameter landscapes, mechanisms, and initialization strategies deserve explicit study | Universal parameters or monotonic improvement with depth |
| Tail-focused objective | Barkoutsos et al. (2020), [Quantum 4, 256](https://doi.org/10.22331/q-2020-04-20-256) | CVaR is a justified optional optimization objective to compare with mean energy | Guaranteed better final CSLA solutions |

## Research A — Direct QAOA

### Supported basis

- Exact solutions on small frozen instances are required to interpret approximation gaps.
- QAOA outcomes must be compared with serious classical solvers, not random guessing alone.
- Mean energy, best energy, feasibility, diversity, runtime, and sampling cost describe different behavior.
- Known limitations prevent treating a good best sample as evidence of general advantage:
  - Akshay et al. (2020), reachability deficits, [PRL 124, 090504](https://doi.org/10.1103/PhysRevLett.124.090504).
  - Bravyi et al. (2020), symmetry-related obstacles, [PRL 125, 260505](https://doi.org/10.1103/PhysRevLett.125.260505).
  - Marwaha (2021), a local classical algorithm outperforming low-depth QAOA on a specified graph family, [Quantum 5, 437](https://doi.org/10.22331/q-2021-04-20-437).
  - Blekos et al. (2024), field review, [Physics Reports 1068](https://doi.org/10.1016/j.physrep.2024.03.002).

### Project hypothesis, not literature fact

For a fixed, validated CSLA QUBO, QAOA may produce a sample distribution with different feasibility, diversity, or tail quality from exact, greedy, simulated annealing, and structured local search under matched accounting. The null result is no material improvement after uncertainty and resource cost are included.

### Required controls

- identical frozen QUBO and objective evaluator;
- paired seeds or starting states where meaningful;
- Exact only below its declared variable limit;
- strong SA and multi-start structured local search;
- raw and repaired samples reported separately;
- best, mean, median, variance, success rate, feasibility, diversity, wall time, circuit evaluations, and shots;
- no use of the phrase *quantum advantage* without an explicitly defined end-to-end comparison and statistical evidence.

## Research B — Scaling under compilation and noise

### Supported basis

Harrigan et al. (2021), [Nature Physics 17, 332–336](https://doi.org/10.1038/s41567-020-01105-y) — **primary-checked** — report that hardware-graph problems retained size-independent approximation ratio in their experiment, whereas non-native problems requiring significant compilation degraded with size. Their abstract explicitly identifies connectivity mismatch as a near-term challenge. This supports measuring compilation effects; it does not numerically predict IBM Eagle behavior.

Additional report-curated foundations:

- Guerreschi and Matsuura (2019), realistic resource/noise accounting, [Scientific Reports 9, 6903](https://doi.org/10.1038/s41598-019-43176-9).
- Stilck França and García-Patrón (2021), noisy-device optimization limitations, [Nature Physics 17](https://doi.org/10.1038/s41567-021-01356-3).
- Deshpande et al. (2020), trapped-ion QAOA experiment, [PNAS 117](https://doi.org/10.1073/pnas.2006373117).
- Shaydulin et al. (2024), evidence on a specific classically difficult problem, [Science Advances](https://doi.org/10.1126/sciadv.adm6761). Treat as problem- and protocol-specific evidence, not a general scaling law.
- Montañez-Barrera and Michielsen (2025), linear-ramp protocol evidence, [npj Quantum Information](https://doi.org/10.1038/s41534-025-01082-1). Replication and applicability to constrained CSLA QUBOs remain open.

### Project hypothesis, not literature fact

Increasing the nested active set may initially improve model coverage and later lose benefit because routing, depth, two-qubit error, optimizer noise, and shot cost grow. The existence and location of an optimum active size are empirical questions.

### Required measurements

For every active size: logical variables, nonzero couplings, density, degree, fixed-variable energy consistency, layout, physical qubits, original/transpiled depth, one- and two-qubit counts, routing or SWAP-equivalent overhead, calibration timestamp, readout and two-qubit error summaries, raw/mitigated feasibility, objective statistics, shots, queue time, and QPU execution time.

The statement “109 logical variables fit in 127 physical qubits” is only a capacity observation. It is not an execution-feasibility or quality result.

## Research C — Hybrid seeding and local escape

### Supported basis

- Egger, Mareček, and Woerner (2021), [Quantum 5, 479](https://doi.org/10.22331/q-2021-06-17-479) — **primary-checked** — initialize quantum optimization from a classical relaxation and report low-depth benefits on their studied problems. This supports testing warm starts; it does not establish benefit for discrete CSLA local minima.
- Finžgar et al. (2024), QIRO, [PRX Quantum 5, 020327](https://doi.org/10.1103/PRXQuantum.5.020327) — **primary-checked** — use quantum-derived correlations in problem-specific classical recursive reductions, including feasibility handling and backtracking. Their abstract reports results comparable to classical heuristics with shallow quantum resources. This is the closest verified methodological precedent, but QIRO performs recursive reduction rather than local-escape proposal generation.
- Sack and Serbyn (2021), annealing-based QAOA initialization, [Quantum 5, 491](https://doi.org/10.22331/q-2021-07-01-491).
- Magann et al. (2022), feedback-based quantum optimization, [PRL 129, 250502](https://doi.org/10.1103/PhysRevLett.129.250502).
- Tate et al. (2023), warm-started QAOA with custom mixers for MaxCut, [Quantum 7, 1121](https://doi.org/10.22331/q-2023-09-26-1121).
- Patel et al. (2024), reinforcement-learning-assisted recursive QAOA, [EPJ Quantum Technology 11, 6](https://doi.org/10.1140/epjqt/s40507-023-00214-w).

### Project hypothesis, not literature fact

Quantum samples or correlations may be more useful as structured move proposals than as full assignments. A publishable contribution would be a controlled mapping from QAOA move variables to one-hot-preserving gate swaps, buffer changes, timing-path compound moves, high-coupling pairs, and cross-block moves, followed by identical full local-search repair budgets.

### Required controls

- identical local minimum and active move set for Random, Exact, reduced SA, and QAOA proposals;
- identical downstream local-search budget;
- energy-ranked, probability-ranked, and diversity-aware QAOA selection defined before execution;
- proposal acceptance, final full objective, paired-start success, time-to-target, downstream iterations, diversity, end-to-end time, and QPU cost;
- account separately for proposal generation and classical repair;
- reject reduced/full objective mismatches with an invariant check.

## Research priority implied by the evidence

1. **Validate the benchmark first.** Freeze the gate-level structure, standard-cell data, timing/load model, objective normalization, constraints, and penalty calibration. The literature cannot fill missing NanGate data.
2. **Establish classical ground truth.** Use Exact on small active sets and strong SA/local-search best-known results on the full frozen benchmark.
3. **Run Direct QAOA as characterization.** Compare penalty-plus-X mixer with a feasibility-preserving formulation only after both mappings are verified.
4. **Measure scaling as a systems experiment.** Treat layout, routing, depth, noise, and sampling cost as primary results.
5. **Prioritize the hybrid track.** It has the strongest methodological bridge from warm starts and QIRO, while the proposed move-coordinate local escape remains a genuine open contribution.
6. **Reserve confirmatory QPU allocation.** Freeze instance, seeds, metrics, exclusion rules, and statistical analysis before the final hardware run.

## Explicit knowledge gaps

No cited paper supplies this project's production input data. The following remain empirical inputs, not literature-derived constants:

- complete 4-bit CSLA gate-level netlist and path graph;
- standard-cell options and characterized delay, input capacitance, dynamic power, leakage, and area;
- timing arcs, fanout/load relations, buffer gains, and legal insertion points;
- objective normalization and defensible weights;
- penalty calibration sufficient to enforce one-hot and other constraints;
- the final sparse 109-variable QUBO;
- the CSLA interaction graph's mapping quality on a selected IBM backend.

Until those inputs are supplied and validated, only the structural 109-variable manifest and explicitly synthetic fixtures may run. Synthetic results must never be described as NanGate or production CSLA evidence.

## Reading sequence

The supplied report recommends this progression, retained here as a study plan:

1. Farhi — QAOA mechanism.
2. Lucas — Ising/QUBO modeling.
3. Hadfield — constrained alternating operators.
4. Zhou — performance and parameter mechanisms.
5. Guerreschi and Matsuura — resource accounting.
6. Harrigan — native versus compiled hardware behavior.
7. Stilck França and García-Patrón — noise limitations.
8. Egger — classical warm starts.
9. Finžgar et al. — quantum-informed recursive hybridization.
10. Montañez-Barrera and Michielsen — recent scheduled/ramp protocol evidence.
11. Wybo and Finžgar (2026), `arXiv:2607.22372` — **recent report-curated preprint lead only; independently verify version and claims before use**.

## Citation workflow for future research

For every claim added to a protocol or manuscript, record:

```text
claim_id
claim text
claim type: supported fact | project hypothesis | project choice
primary citation and DOI/arXiv ID
exact supporting section/page or quoted abstract passage
publication status and version
retrieval date
applicability boundary
contradictory or limiting evidence
```

A report-curated entry becomes protocol evidence only after this record is complete. If primary support cannot be located, mark the claim `UNVERIFIED` rather than paraphrasing it as fact.
