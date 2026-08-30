# QAOA scaling sweet-spot research question

## Fixed RQ

For one fixed, reproducibly generated NanGate45 CSLA full QUBO, does increasing the QAOA active-subproblem size expose enough additional circuit-design space to offset real-QPU degradation and produce an empirical maximum in full-circuit optimization utility?

## Scope

- Path B is the main research path.
- The benchmark variable count `N` follows naturally from approved RTL, its mapped netlist, and approved optimization options. It is not forced to 109.
- The archived 6Q/12Q/24Q `pilot_scaling_v1` results validate only the hardware pipeline and cannot support the main conclusion.
- Path A is background forensic recovery. Report it only if provenance-backed original Q matrix plus ordering, generator plus config, mapped netlist plus instance mapping, buffer mapping, or reference assignment/constraints is recovered. Never reconstruct missing legacy evidence.

## Main scale grid

After benchmark freeze, the default candidates are `6, 12, 24, 32, 36, 48, 80, N`. Remove values above `N`. Adjustment of overly close terminal scales is allowed only when the protocol freezes. Keep 32 and 36 around the practical classical full-state simulation boundary.

## Locked decisions

The active-set selection rule and the QAOA parameter protocol above 32 qubits are `TBD_REQUIRES_APPROVAL`. No QPU job may be submitted without a reviewed preview followed by explicit `--confirm-hardware` approval.
