---
id: OPR.0.4.0.3
slice: 03-valence
mission: release-0.4.0
status: active
stage: wip
verified: "2027-01-01 against scaffold (hyper_scope slice create)"
created: "2027-01-01"
intent: "Add _valence.py with the project's own textbook valence table (lead-ruled Q-2 A) and the VALENCE_EXCEEDED check with mission R5's two limits, per-profile counting and never-an-ERROR rule for inferred H, pinned on B2H6, glycine, NH4+, a congested contact and a pentavalent carbon."
depends_on: [OPR.0.4.0.2]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: validators
parent: eta_chemkit
hacf_touches: [src/eta_chemkit/validators/_valence.py, src/eta_chemkit/validators/preflight.py, tests/test_preflight_valence.py, tests/_validator_fixtures.py]
hacf_oracle: [[uv, run, pytest, tests/test_preflight_valence.py, tests/test_preflight_validator.py, "-q"], [uv, run, python, "-I", tools/licence_gate.py]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Valence check

## Intent

Add `_valence.py`, holding the project's own textbook valence table (neutral and charged maxima, lead-ruled Q-2 A), and the `VALENCE_EXCEEDED` check with mission R5's two limits, its per-profile counting and its never-an-ERROR rule for inferred H. Pin the outcome on B2H6, glycine, NH4+, a congested contact and a pentavalent carbon.

## Covers

US5, US7

## 1. The Confidence Mandate

**Score: 9/10.** The table values, the limits, the counting rules and every fixture outcome are written in mission R5. The point short of 10 is the congested 1.77 Å construction: whether the default rule infers the extra C···C contact is checked by test, and the outcome R5 pins follows from that check.

## Mini-requirements

1. **Table** (`src/eta_chemkit/validators/_valence.py`): an immutable mapping Z → (neutral, charged) with exactly R5's twelve entries: H 1/1, B 3/4, C 4/4, N 3/4, O 2/3, F 1/1, Si 4/4, P 5/6, S 6/6, Cl 1/4, Br 1/5, I 1/7. The module docstring and a `PROVENANCE` constant both read "ChemKit's own table, textbook valences, no dataset copied". A test pins the whole table.
2. **Count** (R5): the sum of bond orders over counted bonds. Bonds to `METAL_Z` atoms are not counted for non-metals under `organometallic` and `ts_guess`, and active pairs are already removed under `ts_guess` (slice 02). Metals and elements outside the table are not checked and get no payload.
3. **Severity** (R5): above the neutral maximum and no higher than the charged maximum → WARNING. Above the charged maximum → ERROR, except that H under `bonds="infer"` is always a WARNING, and everything under `ts_guess` is a WARNING. A payload has one atom index, `measured_value=count`, and `expected_range="<= neutral (<= charged if charged)"`.
4. **Order and cap**: after `ACTIVE_BOND_OUT_OF_RANGE` and before `COORDINATION_IMPLAUSIBLE` (§5.4), sorted by atom index, capped by `_MAX_PER_CODE`.
5. **Fixtures** (R16): B2H6; glycine neutral and zwitterion (the NH3+ N gets a WARNING, not an ERROR); NH4+ (one WARNING, no ERROR); a congested molecule with a 1.77 Å C···C contact; a pentavalent-carbon construction (ERROR under `organic`, WARNING under `ts_guess`); ferrocene under `organometallic` (no valence payload); nitro drawn `N(=O)=O` with `bonds="asset"` (ERROR, as documented).
6. **Tests** (`tests/test_preflight_valence.py`, new): the table pin; each fixture outcome above; H never an ERROR under `bonds="infer"`; metal contacts excluded under `organometallic` and counted under `organic`; `bonds="asset"` summing float orders.

## 3. Implementation Plan (Task List)

- [x] Fixtures and failing tests (items 5-6) through the lane; record which fail.
- [x] The table, then the count and severity (items 1-4).
- [x] The whole suite and the licence gate through the lane; ledger update and `hypergraph_updater.py --from-diff`; write the proof with `hyper_spec.py proof`.

**Operating notes.** Run every test through the host heavy-job lane (`hacf-host.py job run`). Write each proof item with `python3 .agents/scripts/hyper_spec.py proof`, never by hand: v0.3.1's close lint failed on hand-written proofs. Stage explicit paths only.

## 4. The Negative Space (Constraints)

- **DO NOT** type any valence value other than R5's table, or take one from any file, dataset or package.
- **DO NOT** warn for elements outside the table, or check metals.
- **DO NOT** make an inferred H count an ERROR.
- **DO NOT** run anything outside the lane, or push.

## Proof contract

- [x] The new tests fail on the slice 02 code (recorded); then `uv run pytest tests/test_preflight_valence.py -q`, the whole suite and the licence gate exit 0 through the lane.
- [x] The table pin equals R5's twelve entries, and the provenance string is present in the module and asserted.
- [x] B2H6 gives no ERROR; glycine's zwitterion and NH4+ give a WARNING and no ERROR; the pentavalent carbon is an ERROR under `organic` and a WARNING under `ts_guess`; ferrocene gives no valence payload under `organometallic`.

## Source material

- `missions/release-0.4.0/SPEC.md` §5.1 R5, R12, R16; §5.4; US5, US7.
- `src/eta_chemkit/validators/preflight.py` (slices 01-02), `src/eta_chemkit/geom/_graph.py` (`METAL_Z`).

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- OPR.0.4.0.2 (the Tier 2 graph, the profiles and the active-pair removal).
