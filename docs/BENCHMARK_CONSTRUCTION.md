# NanGate45 CSLA benchmark construction

Current status: **PARTIAL_BLOCKED**. This document is a specification, not evidence that a benchmark was generated.

## Inputs and provenance

| Item | Requirement | Current state |
|---|---|---|
| CSLA RTL | Public URL, immutable commit, exact file SHA-256 | `TBD_REQUIRES_APPROVAL` |
| Synthesis | Pinned executable/container version and committed deterministic script/config | `BLOCKED` |
| Liberty | `NangateOpenCellLibrary_typical.lib`, typical/TypTyp, 1.10 V, 25 °C, verified SHA-256 | named but bytes/digest absent from checkout |
| Timing | Clock and I/O constraints in committed SDC | `TBD_REQUIRES_APPROVAL` |
| I/O environment | Liberty input-driver cell and output capacitance with units | `TBD_REQUIRES_APPROVAL` |
| Parasitics | Explicit none/wire-load/extracted model | `TBD_REQUIRES_APPROVAL` |
| Activity/power | Declared vectorless probabilities or provenance-backed VCD/SAIF and power equation | `TBD_REQUIRES_APPROVAL` |

Liberty arc extrema are not STA path delay. No missing timing, power, leakage, area, unit, netlist, or corner value may be invented.

## Optimization model

Sizing options are restricted to approved logical-equivalent XOR2, AND2, OR2, MUX2, and BUF cells that both exist in the pinned Liberty and are legal for the real mapped instance. Buffer candidates must name a real driver net, sinks, insertion topology, and allowed BUF cells; their enumeration rule requires approval before registry generation.

The objective must evaluate full-circuit utility from declared timing, power, leakage, and area terms and frozen weights. Its normalization, weights, constraint penalties, and acceptance direction remain `TBD_REQUIRES_APPROVAL`; they freeze before any QPU result. Constraints must include exactly-one sizing choice per eligible instance, legal buffer selection/insertion, connectivity preservation, and any approved timing/design limits.

Variables are ordered deterministically from canonical real mapped instance/net identifiers followed by the frozen option order. A full assignment is an immutable bit tuple indexed by that registry. The reference assignment is the feasible mapped baseline encoded in the same registry; it cannot be created until mapping exists.

## Pipeline and artifacts

`RTL → synthesis/mapped netlist → physical-option registry → variable mapping → full objective → QUBO → Ising → independent evaluator → frozen package`

Each stage records tool/version, normalized command/config, input digests, output digests, and status. The QUBO generator consumes the frozen registry/objective config. The independent evaluator instead decodes an assignment onto the mapped netlist and recomputes objective and feasibility from source records; it must not call QUBO energy code. QUBO constants survive restrictions and QUBO-to-Ising conversion.

Canonical JSON uses sorted keys, UTF-8, and no non-finite numbers. The benchmark digest is SHA-256 over a canonical manifest containing every frozen relative path and SHA-256. `checksums.sha256` is derived from the same file set. A second clean generation must produce the identical digest.

## State machine

- `DRAFT`: specification can still change; not executable.
- `PARTIAL_BLOCKED`: at least one required input or validation gate is unavailable.
- `VALIDATED`: every validation gate passed, but freeze package/digest is not yet sealed.
- `FROZEN`: validated package and digest sealed; definition is immutable for the study.

See `protocols/benchmark_validation_v1.yaml`. Any failed or blocked gate prevents `FROZEN`.
