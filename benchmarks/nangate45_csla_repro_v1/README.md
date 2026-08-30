# NanGate45 CSLA reproducible benchmark v1

Status: **PARTIAL_BLOCKED**

This directory is the construction root for Path B. It is not a frozen benchmark and contains no inferred legacy data.

## Blocking decision

`TBD_REQUIRES_APPROVAL`: select a public CSLA RTL source with an immutable upstream commit and file digest. No candidate is selected here because RTL topology and width affect the mapped netlist, option registry, and final variable count `N`.

The pinned Liberty and OpenROAD-flow-scripts assets described by the research direction are not present in this checkout. Their bytes and recorded SHA-256 provenance must be supplied or restored before generation.

## Required deterministic flow

1. Verify every declared source digest before use.
2. Synthesize the approved RTL with the pinned tool/container and committed script.
3. Emit and validate the mapped gate-level netlist.
4. Enumerate mapped instances and nets in lexical canonical order.
5. Build a physical-option registry only from cells present in the pinned Liberty.
6. Define sizing and buffer variables from real instance/net identifiers.
7. Emit the full objective and constraints, preserving all constants and offsets.
8. Generate QUBO and Ising artifacts through the production generator.
9. Evaluate assignments through an independent netlist/objective evaluator.
10. Run every gate in `protocols/benchmark_validation_v1.yaml` twice from clean directories.
11. Freeze only if all gates pass and both regenerations have the same benchmark digest.

## Freeze rule

Only `FROZEN` packages may feed the main scaling study. The digest covers the canonical manifest plus every frozen file listed by it. QPU observations cannot change the benchmark definition.
