**Context.** v0.4.0 adds `preflight`, which checks a structure before an engine run (draft §5.1 items 1-4; red-team RT-07, RT-08, RT-11, RT-17).

**Decision.** Chemistry faults are data in a `ValidationReport`; only caller faults raise, always as `ChemKitError`. Argument faults raise `INVALID_VALIDATION_INPUT` (a pydantic type fault is converted, chained); every `ChemKitError` from building the asset out of a mapping is reported as the report's only error; an `active_bonds` index outside the built asset raises `INVALID_ATOM_INDEX`. `bonds="asset"` on a multi-atom asset with no bonds raises. Tier 2 runs unless there was a construction fault or a `NUCLEAR_CLASH` (a parity-only failure still gets Tier 2). Pair checks count first in row blocks and build at most 50 payloads per code, plus one `REPORT_TRUNCATED`.

**Trade-off.** Two input types (asset or mapping) so Tier 1's construction faults are testable at all; the count-first pass costs a second bookkeeping path but bounds memory on a collapsed 10^4-atom geometry.

**Source.** missions/release-0.4.0/SPEC.md §5.1 R7, R8, R11.
