**Context.** Runs should be checked before an engine starts, and the handoff's six statuses cannot say honestly that the input was refused (Q-2 A, lead ruling; red team RT-11).

**Decision.** A seventh status, `PREFLIGHT_FAILED`. Runners call `preflight` with `preflight="organic"` by default (any profile in `PROFILES`, with `preflight_active_bonds` for `ts_guess`; `None` skips it and is recorded). The gate runs before the engine location and probe, so a failed report starts no process at all. Its ERRORs are carried verbatim; a passed report's WARNINGs are copied into the record.

**Trade-off.** One more status than the handoff lists, and organometallic callers on the default profile get WARNINGs, in exchange for never spending an engine run on a structure ChemKit already knows is broken.

**Source.** missions/release-0.5.0/SPEC.md §2 (Q-2 A), §5.1 R11.
