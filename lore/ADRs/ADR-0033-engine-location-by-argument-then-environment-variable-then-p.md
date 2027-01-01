**Context.** Each runner needs an engine location, and silent fallback is forbidden (Master Handoff §2 rule 5; red team RT-06, RT-07, RT-09).

**Decision.** The precedence is the argument, then the engine's `ETA_CHEMKIT_*` environment variable, then (xtb only) `PATH` with empty and `.` entries removed. The Python engines never search `PATH` and never use `sys.executable`. Every location becomes absolute before `Popen`, and `settings["location_source"]` records which rule won. An unresolved location or a failed isolated probe gives `MISSING_OPTIONAL_BACKEND` with a hint naming both ways to set one. Script runners run as `python -I`, like the probe.

**Trade-off.** An explicit setup step for Python engines, in exchange for never running a different interpreter or binary than the user meant.

**Source.** missions/release-0.5.0/SPEC.md §5.1 R6, R7, R9.
