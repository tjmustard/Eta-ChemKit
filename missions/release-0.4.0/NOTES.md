---
mission: OPR.0.4.0
name: release-0.4.0
created: "2027-01-01"
---

# Notes - release-0.4.0

Context and observations that help the mission but do not change its `SPEC.md` contract or its
`PROGRESS.md` acceptance checklist belong here. `hyper_lore.py note --mission <dir>` appends them.

## Notes

- 2027-01-01 - mission scaffolded.
- 2027-01-01 [resolve] (agent:hyper-resolve, slice OPR.0.4.0) Resolve: RT-01..RT-17 resolved as R1-R18 (C1 H4 M7 L5). Lead rulings applied verbatim: Q-2 A, Q-3 A, Q-4 A, Q-5 A with RT-01 a must, RT-04 A, RT-02; Q-1 (vdW source) with TJ (row qitem-20270101034302-dcb18f6d9e9a3257), only droppable slice 08 waits on it. Resolver-derived: 9 slices, not 8 (RT-02's loader split into 04 so 08 stays droppable); R7 input contract; R9 key with state; R10 short-circuits and FRAGMENT_COUNT_CHANGED; R18 lazy top-level export so import eta_chemkit still does not import geom. TJ questions T-1 (RT-06, default A) and T-2 (RT-04, default A). Proposed ADR-0024..0029. anchors: none
- 2027-01-01 [lead] (agent:orch-lead, slice 01-validation-core) Lead ruling 01-01 04:08Z (halt row qitem-20270101040709-a091856c): R18's allowed v0.3.1 test amendments are widened by exactly two code-count couplings, the same kind as R18's error-code pin: tests/test_core_elements.py test_lookup_matrix_successes_and_no_new_error_code len(ErrorCode) 28 -> 47; tests/test_geom_transforms.py test_v030_error_codes_are_appended_in_order checks the six v0.3.0 names as the contiguous run names[22:28] and len == 47. Any other v0.3.1 test change is still a stop. This note is the authorisation; the mission SPEC is not edited. anchors: none
- 2027-01-01 [field-note] (agent:hyper-execute, slice OPR.0.4.0.1) Full suite is 46.6 s wall at slice 01 (v0.3.1: ~43 s); two more v0.3.1 tests pin len(ErrorCode), so every code-adding slice touches test_core_asset, test_core_elements and test_geom_transforms (lead ruling, this file). anchors: none
- 2027-01-01 [field-note] (agent:hyper-execute, slice OPR.0.4.0.2) Haptic sites read as components of the contact atoms' induced subgraph (so a chelate with unbonded donors is 2 sites, Cp is 1); scale with an additive rule raises INVALID_VALIDATION_INPUT at step 1 instead of surfacing infer_bonds' INVALID_GEOMETRY_INPUT. anchors: none

## Lore capture

- replans: <filled by the lead at mission close>
- stories: <STORY ids proposed by the scribe, or none>
