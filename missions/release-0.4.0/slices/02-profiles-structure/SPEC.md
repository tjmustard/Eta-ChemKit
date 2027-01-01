---
id: OPR.0.4.0.2
slice: 02-profiles-structure
mission: release-0.4.0
status: active
stage: wip
verified: "2027-01-01 against scaffold (hyper_scope slice create)"
created: "2027-01-01"
intent: "Give preflight's Tier 2 its graph (bonds, rule, scale, with R8's empty-bonds raise) and add METAL_IN_ORGANIC_PROFILE, haptic-site counting with COORDINATION_IMPLAUSIBLE, and the ts_guess active-bond window with ACTIVE_BOND_OUT_OF_RANGE, proven on the project's own organometallic and TS fixtures."
depends_on: [OPR.0.4.0.1]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: compiled
node_id: validators
parent: eta_chemkit
hacf_touches: [src/eta_chemkit/validators/preflight.py, tests/test_preflight_validator.py, tests/_validator_fixtures.py]
hacf_oracle: [[uv, run, pytest, tests/test_preflight_validator.py, "-q"], [uv, run, python, "-I", tools/licence_gate.py]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Profiles, bond source and structure checks

## Intent

Give `preflight`'s Tier 2 its graph (`bonds`, `rule`, `scale`, with R8's empty-bonds raise), then add `METAL_IN_ORGANIC_PROFILE`, haptic-site counting with `COORDINATION_IMPLAUSIBLE`, and the `ts_guess` active-bond window with `ACTIVE_BOND_OUT_OF_RANGE`. Prove it on the project's own ferrocene, (η6-C6H6)Cr(CO)3, SN2-like, Diels-Alder-like and H-transfer fixtures.

## Covers

US5, US6, US7, US14

## 1. The Confidence Mandate

**Score: 9/10.** The checks are fixed by mission R7, R8, R12, R13 and US5-US7, US14, and they reuse `infer_bonds`, `METAL_Z` and the component logic that `geom/_graph.py` already has. The point short of 10 is fixture geometry. The η5/η6 constructions must infer every intended M–C contact and no C–C cross-ring edge at the default rule, and the builder confirms that by test before relying on it.

## Mini-requirements

1. **Graph** (US14, R8): a private helper shared with slice 06. `bonds="infer"` calls `infer_bonds(asset, scale, rule=rule)`, and `"asset"` uses `asset.bonds`. With `"asset"`, more than one atom and no bonds raises `INVALID_VALIDATION_INPUT` (R8) at R7 step 3. `ValidationReport.bond_source` is `"asset"` or the rule name. An `infer_bonds` failure, such as `MISSING_ELEMENT_DATA` for Z > 96 under `cordero_scaled`, is reported as an ERROR payload with that code, not raised: it is a fact about the structure under the chosen rule. Tier 2 then stops.
2. **`METAL_IN_ORGANIC_PROFILE`**: under `organic`, one WARNING listing every `METAL_Z` atom index (a single payload).
3. **Haptic sites** (R13): for each metal, the contact atoms are its graph neighbours. Sites are the connected components of the non-metal contact atoms in the graph with all `METAL_Z` atoms removed, plus one site per metal neighbour. More than 12 sites gives `COORDINATION_IMPLAUSIBLE` WARNING with `measured_value` set to the site count. This runs under every profile.
4. **`ts_guess`** (US7, R7, R12): `active_bonds` and `active_bond_range` were already validated in slice 01's steps. Each active pair with `d` outside `[lo, hi]` gives `ACTIVE_BOND_OUT_OF_RANGE` ERROR (indices, `measured_value=d`, `expected_range="[lo, hi] A"`). Active pairs are removed from the graph that the later valence and clash checks use. An inferred bond on an active pair is dropped, and the pair is not added.
5. **Check order**: §5.4 (graph → `METAL_IN_ORGANIC_PROFILE` → `ACTIVE_BOND_OUT_OF_RANGE` → [slice 03's valence] → `COORDINATION_IMPLAUSIBLE`), with each code capped by slice 01's `_MAX_PER_CODE`.
6. **Fixtures** (R16, project-chosen construction values, no citation) in `tests/_validator_fixtures.py`: ferrocene (eclipsed, two η5-Cp), (η6-C6H6)Cr(CO)3, an SN2-like TS (Cl···C···Cl), a Diels-Alder-like TS (two forming C···C), an H-transfer TS (X···H about 1.25 Å), and a 13-site metal construction for the warning.
7. **Tests** (extend `tests/test_preflight_validator.py`): US6 (ferrocene 2 sites, the Cr complex 4 sites, no errors and no warnings under `organometallic`); US5's metal warning; US7 (in range passes, out of range fails with the payload, the H-transfer TS fails under the default range and passes with `(1.10, 2.60)`); R8's raise; `bond_source` for each `bonds` value; a Z 97 atom under `cordero_scaled` reported as `MISSING_ELEMENT_DATA`; a 13-site warning.

## 3. Implementation Plan (Task List)

- [ ] Fixtures and failing tests (items 6-7) through the lane; record which fail.
- [ ] The graph helper and R8 (item 1).
- [ ] The metal warning, haptic sites, and the `ts_guess` window (items 2-4), in §5.4 order (item 5).
- [ ] The whole suite and the licence gate through the lane; update the ledger (`validators`) and run `hypergraph_updater.py --from-diff`; write the proof with `hyper_spec.py proof`.

**Operating notes.** Run every test through the host heavy-job lane (`hacf-host.py job run`). Write each proof item with `python3 .agents/scripts/hyper_spec.py proof`, never by hand: v0.3.1's close lint failed on hand-written proofs. Stage explicit paths only.

## 4. The Negative Space (Constraints)

- **DO NOT** implement the valence check (slice 03) or the vdW clash (slice 08).
- **DO NOT** change `infer_bonds`, `BOND_RULES` or `geom/_graph.py`; use them as they are.
- **DO NOT** take a fixture bond length or angle from a paper, a crystal structure, Eta-TSOpt or Eta-RxnCat. They are project construction values (R16).
- **DO NOT** fall back to another rule when inference fails.
- **DO NOT** run anything outside the lane, or push.

## Proof contract

- [ ] The new tests fail on the slice 01 code (recorded); then the preflight tests, the whole suite and the licence gate exit 0 through the lane.
- [ ] Ferrocene and (η6-C6H6)Cr(CO)3 give no errors and no warnings under `organometallic`, with 2 and 4 sites asserted.
- [ ] The SN2-like, Diels-Alder-like and H-transfer TS fixtures pass `ts_guess` (the last with `(1.10, 2.60)`), and an out-of-range active pair gives `ACTIVE_BOND_OUT_OF_RANGE`.
- [ ] R8's raise, `bond_source`, the metal warning and the 13-site warning are asserted.

## Source material

- `missions/release-0.4.0/SPEC.md` §5.1 R7, R8, R12, R13, R16; §5.4; US5-US7, US14.
- `src/eta_chemkit/geom/mapping.py` (`infer_bonds`, `BOND_RULES`), `src/eta_chemkit/geom/_graph.py` (`METAL_Z`, components), `tests/_geometry_builders.py`.
- `docs/handoff/v0.4.0.md` (Tier 2).

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- OPR.0.4.0.1 (the package, the report, R7 steps 1-3 and the Tier 2 hook).
