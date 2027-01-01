---
mission: OPR.0.5.0
name: release-0.5.0
created: "2027-01-01"
---

# Notes - release-0.5.0

Context and observations that help the mission but do not change its `SPEC.md` contract or its
`PROGRESS.md` acceptance checklist belong here. `hyper_lore.py note --mission <dir>` appends them.

## Notes

- 2027-01-01 - mission scaffolded.
- 2027-01-01 [resolve] (agent:hyper-resolve, slice OPR.0.5.0) Resolve: RT-01..RT-21 (H5 M11 L5) resolved as R1-R24. Lead rulings applied verbatim: Q-2 A, Q-3 A, s5.3 amended by RT-02, RT-01, RT-03 (fail closed, a condition of Q-3 A), RT-04, RT-05 default A. PREFLIGHT_FAILED carries preflight's own codes (no new code; count stays 52). Preflight gate moved before the probe so a failed report starts no process. Open for TJ: Q-1 (slice 05 only, droppable, written for A or B; C drops it), RT-05 override, Q-3 B. All six slices compiled in one session (R17 batch limit is 5; slices are short and share one annex). Proposes ADR-0030 to ADR-0035. anchors: none
- 2027-01-01 [field-note] (agent:hyper-execute, slice OPR.0.5.0.1) ensure-node --from-spec skipped the logging glob and every pinned-test touch (owned by core, geom, validators); set files with --files (glob + tests/test_records.py) and depends_on validators,core (mission 5.2 direction, real imports). Part 2 command line is in proof/01-guard.md. anchors: none

## Lore capture

- replans: <filled by the lead at mission close>
- stories: <STORY ids proposed by the scribe, or none>
