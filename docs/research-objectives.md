# Research Objectives and Phase Plan

## Status and research direction

**Status: proposed follow-up plan; all phases below are pending.** Tasks, expected
artifacts, and conditional claims are not completed experiments. This document does not
approve physical inputs, revise a frozen protocol, or authorize hardware submission.

**Research question:** On a provenance-complete CSLA design problem, does restricted
QAOA proposal generation improve independently evaluated full-circuit utility at a
competitive total cost, and is there a useful active-subproblem size under realistic
execution constraints?

This is an application-optimization study, not a search for a predetermined quantum
advantage. A negative result identifying where classical proposals suffice is useful.
The literature evidence and applicability limits remain in
[literature_basis.md](literature_basis.md); physical inputs and construction gates remain
in [BENCHMARK_CONSTRUCTION.md](BENCHMARK_CONSTRUCTION.md).

### Starting evidence

[IMPLEMENTATION_REPORT.md](../IMPLEMENTATION_REPORT.md) records synthetic best energy
8.85 for direct/scaling/hybrid demonstrations. That is implementation evidence, not
measured PPA or demonstrated QAOA benefit. The penalty-only example with optimum 0 is a
different objective and cannot be compared numerically. Real construction remains
`PARTIAL_BLOCKED`; the legacy 109-variable structure is forensic background only.

### Hypotheses to test, not assume

- **H1 — representation validity:** the approved optimization model preserves feasibility
  and provides useful predictions of independently evaluated physical improvement.
- **H2 — incremental proposal value:** QAOA contributes beyond active-set selection and
  classical repair at a declared resource budget.
- **H3 — scale/cost trade-off:** an intermediate active size can outperform smaller or
  larger tested sizes in full-circuit utility at fixed cost. An endpoint winner or flat
  curve does not establish an interior sweet spot.

## Measurement and decision contract

Before evaluating a new final set, freeze the following in a versioned protocol:

- Approved RTL/library/corner/constraints, physical metrics, objective normalization,
  weights, feasibility limits, and minimum useful physical improvement `delta_phys`.
- Separate development instances from untouched confirmation instances. One circuit can
  support a case-study claim only; a family claim requires multiple held-out instances.
- Candidate methods, active-size grid, parameter-search space, restart/seed budget,
  stop/time/memory limits, and the scope of independent physical reevaluation.
- Two comparisons: matched evaluation budgets and matched wall-time budgets. Neither
  implies the other is matched. Charge parameter optimization, sampling, repair,
  compilation, and physical evaluation to the appropriate end-to-end cost.
- Primary outcome: change in approved full-circuit utility among feasible designs.
  Also report raw area/delay (power only with provenance), feasibility rate, median/tail
  outcome, time-to-target, and best-of-budget utility. Label conditional-on-feasible means.
- Preregister repetitions from development variance and the practical effect size, not
  from a desired p-value. Report paired effect estimates and confidence intervals at
  the independent instance/run level; QPU shots are not independent solver runs.
- Freeze numerical tolerances and `delta_phys` before confirmation. Until approved,
  these are explicit execution blockers, not thresholds to choose after seeing results.

QUBO energy is useful for solver diagnostics; its offset and scale prevent comparing
raw energies across objectives. Physical improvement is assessed in the source units.

## Phase map

| Phase | Question | Required evidence | Decision enabled |
|---|---|---|---|
| P0 | Is there a reproducible real problem? | Approved small-instance package | Start modeling or remain blocked |
| P1 | Does the encoding represent useful physical decisions? | Algebraic checks + independent physical comparison | Accept or revise the model |
| P2 | How strong are classical methods? | Structure-aware baseline frontier | Set a credible target for QAOA |
| P3 | What does QAOA add? | Matched proposal/repair ablation | Retain or reject its incremental role |
| P4 | Does active size have a useful trade-off? | Frozen scale-quality-cost curves | Select a candidate operating region |
| P5 | Does it survive fresh instances and, optionally, hardware? | Untouched confirmation + separate hardware evidence | Bound the final application claim |

## P0 — Build one small provenance-complete real CSLA instance

**Work**
- [ ] Approve an immutable RTL source and exact Liberty bytes/digest, pinned synthesis
  tools/scripts, SDC, I/O driver/load, parasitic assumptions, and physical units.
- [ ] Start with a small area/timing study if approved. Do not silently drop power or
  other requirements from an existing protocol to obtain a pass.
- [ ] Generate the mapped baseline, real instance/net identifiers, legal equivalent-cell
  and buffer options, deterministic variable registry, and reference assignment.
- [ ] Regenerate from clean inputs and independently verify functional equivalence of
  the reference/candidate RTL or netlist within the declared verification scope.

**Required artifacts:** approved input manifest; baseline netlist and constraints;
physical measurement records; legal-option registry; checksums; clean-regeneration log;
explicit missing-input/verification report.

**Gate / failure action:** all mandatory provenance and construction checks pass and the
baseline is feasible. Otherwise retain `PARTIAL_BLOCKED`; do not fill gaps with invented
NanGate values or substitute synthetic success.

**Inference and conditional claim:** “We constructed a reproducible optimization instance
for this circuit, library, corner, and constraint set.” No optimization or silicon claim.

## P1 — Validate the model before comparing optimizers

**Work**
- [ ] Build objective, constraints, sparse QUBO, and Ising artifacts with offsets intact.
- [ ] For small problems enumerate assignments; check QUBO/Ising energy identity and
  restriction/lifting semantics within frozen numerical tolerances.
- [ ] Decode candidates onto the real mapped circuit and independently recompute
  feasibility, area, and timing without calling QUBO energy code.
- [ ] Distinguish exact encoding identity from physical-surrogate approximation. If timing
  is approximated, measure ranking errors, constraint false acceptance, prediction error,
  and selected-candidate regret against independent physical evaluation.
- [ ] Freeze penalty/weight selection on development data. Report Pareto trade-offs so
  a weighted score gain cannot hide an unacceptable area or timing regression.

**Required artifacts:** encoding-consistency table; independent candidate evaluation
ledger; surrogate error/ranking report where applicable; frozen objective and penalties.

**Gate / failure action:** exact mathematical checks pass; independently evaluated designs
meet the declared physical limits and model-adequacy tolerance. Revise the model on
new development evidence if it fails; do not use a better solver to conceal model error.

**Inference and conditional claim:** “The encoding preserves the declared discrete model,
and that model is adequate for the tested physical decisions.” Exact encoding alone does
not prove exact STA, post-layout PPA, sign-off accuracy, or silicon improvement.

## P2 — Establish the strongest practical classical reference

**Work**
- [ ] Compare the mapped baseline, greedy/structured local search, SA, and exact methods
  where affordable. Exploit independent groups or other known problem structure first.
- [ ] Record best, average, tail, feasibility, target-hit rate, objective evaluations,
  physical-evaluator calls, and time/memory cost over preregistered budgets and seeds.
- [ ] For larger cases distinguish certified optimum, certified bound, and best-known
  solution; never assign “optimal” status to an uncertified result.
- [ ] Select the classical comparator and practical improvement target on development
  instances, then freeze them before QAOA confirmation.

**Required artifacts:** classical quality-cost frontier; certificates/bounds when present;
per-run ledger; frozen comparator/target configuration.

**Gate / failure action:** the comparator is reproducible and exploits known structure.
If cheap classical methods solve the entire studied class, report that boundary; do not
manufacture a quantum-advantage story by omitting them.

**Inference and conditional claim:** “These classical methods establish the achievable
reference quality/cost for the declared instance family.” This phase may already provide
an application optimization result without QAOA.

## P3 — Isolate QAOA's incremental contribution

**Work**
- [ ] Run random, SA, exact, and QAOA proposal methods separately with the same initial
  assignment, active-set rule, acceptance rule, and declared repair policy.
- [ ] Log proposed, lifted, repaired, and accepted assignments separately. Evaluate raw
  feasibility and post-repair improvement; include a repair-only/no-new-proposal control.
- [ ] Evaluate proposals both on a fixed bank of common incumbent neighborhoods and
  end-to-end trajectories. This separates proposal quality from trajectory differences.
- [ ] Include valid-design random proposals, not just unconstrained random bitstrings.
- [ ] Charge QAOA parameter optimization and all classical preprocessing/postprocessing.
  Keep best-of-budget, distribution mean, mode, and optimum-hit probability distinct.

**Required artifacts:** proposal/repair attribution table; paired neighborhood comparison;
end-to-end utility/cost results with uncertainty; failure and timeout records.

**Gate / failure action:** claim incremental value only if the predeclared primary
comparison supports a practically useful gain beyond uncertainty. If the gain vanishes
with equal budgets or repair controls, reject H2 for this regime and retain QAOA only
as an experimental comparator, not a recommended optimization component.

**Inference and conditional claim:** “Under this policy and budget, QAOA proposals add
measured value beyond the same classical machinery.” Otherwise: “No useful incremental
QAOA benefit was established under these conditions.” Neither is a universal theorem.

## P4 — Map the active-size quality/cost trade-off

**Work**
- [ ] Freeze group-preserving active sets, size grid, baseline assignments, and candidate
  selection on development data. Report accessible design changes, not merely bit count.
- [ ] Compare QAOA and classical methods across sizes with matched budget policies;
  report feasibility, full-circuit utility, routing/depth, two-qubit gates, and total cost.
- [ ] Start with resource-bounded ideal/noisy simulator and transpile-only studies. Keep
  noise-model predictions separate from measured hardware degradation.
- [ ] Select a candidate region without changing the grid or objective after observing
  final results. A resource refusal is a bounded observation, not an algorithmic failure.

**Required artifacts:** active-set manifest; quality-cost curves with uncertainty;
transpilation/resource report; selected-region rationale or no-sweet-spot verdict.

**Gate / failure action:** move a region to confirmation only when supported by the
predeclared comparison. Flat/monotone/noisy curves yield no interior-sweet-spot claim.
An explicitly approved hardware-only boundary question may still be studied, but it
must not be reframed as an optimizer-advantage experiment.

**Inference and conditional claim:** “A candidate operating region exists within the
studied sizes and resource assumptions.” Simulator evidence cannot establish a QPU
sweet spot.

## P5 — Confirm the application claim and optional hardware boundary

**Work**
- [ ] Freeze method, weights, active-size policy, budgets, statistical analysis, and new
  untouched cases before one confirmatory evaluation. Retain negative cases.
- [ ] Independently reevaluate selected designs under the approved physical flow. Separate
  same-corner replication from any separately designed robustness-across-corners study.
- [ ] If hardware is scientifically justified and separately approved, verify the exact
  reviewed preview digest, then collect repeated QPU runs and matched ideal references.
  Record calibration, layout, queue/wall time, unavailable execution-time fields, and cost.
- [ ] Account for selection over multiple methods/sizes; do not optimize on the opened
  confirmation set or treat repeated shots as fresh instances.

**Required artifacts:** frozen confirmation manifest; independent physical results;
effect/uncertainty report; optional raw QPU counts/provenance; claim-and-limitations table.

**Gate / failure action:** support H2/H3 only within the tested domain when the frozen
practical and statistical criteria pass. Otherwise publish the null/negative outcome;
any revised candidate requires a new protocol and untouched evaluation data.

**Target claim, conditional on evidence:** “For the specified CSLA family and constraints,
this restricted hybrid policy improves independently evaluated circuit utility at the
reported cost; the useful tested active-size region is X.” Add a hardware claim only
if supported by actual hardware data. Never infer general quantum advantage or silicon
performance from proxy objectives, simulation, or backend connectivity.

## Dependencies, scope, and verification

P0 → P1 → P2 → P3 → P4 → P5. P2 may run on verified small instances while more instances
are prepared. Hardware is optional, separately approved, and never an automatic next step.
Circuit-Bench owns general benchmark/reference/evaluation contracts; this project owns
CSLA-specific physical construction and optimization workflows. Exchange versioned files
before building a shared framework. Resolve the duplicate `qaoa-circuit-opt` distribution
name before co-installation; do not merge repositories just for this plan.

Add the relevant regressions to existing suites, then run from this repository:

```bash
# P0–P1: data/encoding/energy contracts
uv run pytest tests/unit/test_benchmarks.py tests/unit/test_registry_and_hashing.py tests/unit/test_qubo.py tests/unit/test_ising.py
# P2–P4: solver and attribution/scale contracts
uv run pytest tests/unit/test_solvers.py tests/unit/test_workflows.py tests/unit/test_qaoa_sampling_optimization.py
# P5: offline execution safety; never calls IBM in tests
uv run pytest tests/unit/test_execution_backends.py tests/integration/test_cli.py
# Implementation handoff
uv sync --all-groups --all-extras
uv run ruff check .
uv run ruff format --check .
uv run mypy src
uv run pytest -q
uv run pytest --cov=qaoa_circuit_opt --cov-report=term-missing
```

Existing tests passing does not establish a new phase result. New assertions, physical
artifacts, and approved experiment reports are required. Missing inputs/tools remain
blockers. Hardware remains dry-run until separately reviewed and explicitly confirmed.
