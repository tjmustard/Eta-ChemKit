**Context.** v0.5.0 runs external engines and must never report a run as converged on a guess (Q-3 A: no real engine is available, so the parsers follow the documentation only; red team RT-01, RT-03).

**Decision.** `CONVERGED` needs a positive, documented success signal per engine and task, read from the final state (xtb's normal-termination and convergence evidence; explicit `scf_converged` and `opt_converged` flags written by the Python templates, with PySCF's `mf.converged` checked). Exit 0 without the signal or a required value is `RUNTIME_ERROR` with `ENGINE_OUTPUT_UNPARSEABLE`. Failure markers count only from the final state. `CalculationRecord` enforces a status-to-codes table on ERROR payloads; `PREFLIGHT_FAILED` carries preflight's own codes and none of the seven runner-outcome codes, so no new code is added for it. A caught `TOPOLOGY_SEARCH_LIMIT` is a WARNING.

**Trade-off.** A real engine whose output has drifted from the documentation gives `ENGINE_OUTPUT_UNPARSEABLE` instead of a result, a false failure instead of a false success. A task with no documented success signal is not shipped.

**Source.** missions/release-0.5.0/SPEC.md §5.1 R1, R3.
