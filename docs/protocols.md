# Experiment protocols

## Direct

Run all classical baselines on one identical QUBO. Record solver seeds, evaluations, top samples, and objective values. Exact enumeration is allowed only below its configured guard.

## Scaling

Rank variables once by absolute incident QUBO coefficient. Active sets are nested prefixes of that fixed ranking. Fix every inactive bit to the deterministic greedy baseline, restrict with constant preservation, solve, lift, and evaluate in the original QUBO.

## Hybrid

Start from a feasible greedy assignment. Select complete one-hot groups and insertion singletons. Build a fixed-variable reduction, request a random/exact/SA/QAOA-compatible proposal, lift it, repair one-hot blocks deterministically, evaluate the full objective, and accept only strict improvement. Record the raw lifted proposal, repaired candidate, resulting current assignment, and all corresponding energies separately. Exact-statevector QAOA proposals use the probability mode, not the minimum-energy state in nonzero support.

## Comparison rules

Use the same QUBO digest and declared seed. Do not compare methods with hidden or unequal evaluation budgets. Report unsuccessful and blocked runs. Never relabel synthetic values as production results.
