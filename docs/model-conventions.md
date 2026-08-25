# Model conventions

## QUBO

The sole sparse convention is upper triangular:

\[
E_Q(x)=c_Q+\sum_i Q_{ii}x_i+\sum_{i<j}Q_{ij}x_ix_j.
\]

Terms are sorted and unique. Conflicting duplicates, non-finite coefficients, and out-of-range indices are rejected. Fixed-variable substitution retains constants and returns a deterministic lifting map.

## Ising

With \(x_i=(1-Z_i)/2\):

\[
H=c_I+\sum_i h_i Z_i+\sum_{i<j}J_{ij}Z_iZ_j.
\]

The conversion retains the offset. Tests exhaustively compare QUBO and Ising energies on small instances.

## QAOA parameters and proposals

Parameters are ordered `(gamma_0, beta_0, ...)`. Beta uses its mixer-period bound `[0, pi]`. Gamma is unbounded by default because an arbitrary unnormalized QUBO has no universal `2*pi` cost period. Callers can provide explicit reviewed gamma bounds. Deterministic restart initialization scales its gamma window by the largest absolute QUBO coefficient.

Exact statevector execution returns the highest-probability basis outcomes. Shot execution returns the highest-count observed outcomes. Neither path selects the lowest-energy state merely because it has nonzero support. `optimization_estimate` and `final_sample_expectation` are separate fields because a fresh shot sample can differ from the noisy objective used by SciPy.

## Determinism

Semantic artifacts use sorted canonical JSON and SHA-256. Floats are finite, normalize negative zero, and serialize with `float.hex()`. Hashes exclude timestamps, paths, and object identity.

## Data integrity

`PRODUCTION` means sourced physical characterization. The structural CSLA manifest does not imply characterization. Missing or partial production values raise `MissingBenchmarkDataError`. Invented fixtures use `SYNTHETIC` in identifiers, descriptions, sources, configs, and CLI output.
