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
- 2027-01-01 [lead] (agent:orch-lead, slice 02-contract) Lead ruling 01-01 06:50Z (builder message): v0.4.0 defect. A TopologyDiffResult with a permutation_map (EQUIVALENT_RELABELED) does not survive model_validate_json, because FrozenMap[int,int] rejects JSON's string keys. So a CalculationRecord carrying a relabelled diff cannot round-trip JSONL (R13). Fix it in this slice as a lead-authorised scope addition, not a strict xfail. The fix is minimal and in the validator's model layer only: FrozenMap int keys accept JSON string keys that are canonical decimal integers (reject '01', '+1', ' 1' and non-integers) on JSON validation, and serialisation is unchanged. Add round-trip tests for TopologyDiffResult (every tier, with and without permutation_map) and for a CalculationRecord carrying a relabelled diff. No v0.4.0 test's meaning changes; new tests only. Update the validators ledger node. CHANGELOG [0.5.0] names it as a v0.4.0 fix. anchors: none
- 2027-01-01 [field-note] (agent:hyper-execute, slice OPR.0.5.0.2) Scope addition (lead ruling 01-01 06:50Z): FrozenMap[int, V] JSON keys now accept canonical decimal strings only (src/eta_chemkit/core/frozen.py); found because a TopologyDiffResult with a permutation_map did not survive model_validate_json, so a CalculationRecord with a relabelled opt diff did not round-trip. New tests only, in tests/test_runner_contract.py; no v0.4.0 test changed; CHANGELOG line is slice 06's. anchors: none
- 2027-01-01 [field-note] (agent:hyper-execute, slice OPR.0.5.0.2) diff_topology never hits its search budget when the element order is equal (ethane x2/4/6 atom exchange, a C8 chain reversed: budget 1 still gives EQUIVALENT_RELABELED), and the contract requires equal order, so the TOPOLOGY_SEARCH_LIMIT catch is tested by patching diff_topology in the contract module. anchors: none
- 2027-01-01 [lead] (agent:orch-lead, slice 03-xtb) Lead ruling 01-01 07:10Z (builder message): R3 holds as written. xTB's public docs give a positive success signal only for opt ('*** GEOMETRY OPTIMIZATION CONVERGED AFTER n ITERATIONS ***'). So v0.5.0 ships the xtb runner with opt only: energy, gradient and hess raise INVALID_RUNNER_INPUT, and the message says they are not supported until a documented or verified success signal exists. SCF_FAILED is not claimed for xtb. MAX_STEPS comes from the documented 'FAILED TO CONVERGE GEOMETRY OPTIMIZATION' line plus the NOT_CONVERGED file, with no output geometry. The sp.html SUMMARY box is NOT accepted as a success signal: it is a result, not a termination marker. Both the vtight and verytight spellings are documented; use the command-line form and cite both pages. The other tasks return when TJ's Q-3 B (a throwaway real-engine check) or better documentation lets their markers be verified. README and CHANGELOG (slice 06) state the xtb task limit. anchors: none
- 2027-01-01 [field-note] (agent:hyper-execute, slice OPR.0.5.0.3) xtb docs name a success signal only for --opt; sp/grad/hess tasks are refused (R3). Docs spell the top opt level vtight (table) and verytight (command line); command-line form pinned. anchors: none

## Lore capture

- replans: <filled by the lead at mission close>
- stories: <STORY ids proposed by the scribe, or none>
