---
id: OPR.0.3.1.4
slice: 04-rdkit-connectivity
mission: release-0.3.1
status: active
stage: wip
verified: "2027-01-01 against scaffold (hyper_scope slice create)"
created: "2027-01-01"
intent: "Register rdkit_connectivity and implement it in pure numpy from the confirmed RDKit behaviour facts, with RDKit's insertion order, float32 widening, floor, cap and hydrogen pass, proven by hand-pinned synthetic cases and a live differential test against RDKit 2026.9.2 through an attributed copy of Eta-RxnCat's perceive_bonds."
depends_on: [OPR.0.3.1.1, OPR.0.3.1.3]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: compiled
node_id: mapping
parent: geom
hacf_touches: [src/eta_chemkit/geom/mapping.py, src/eta_chemkit/geom/_rdkit_rule.py, tests/test_bond_rules.py, tests/_bond_sets.py, "tests/rdkit_check/*", tests/oracles/rxncat_perceive_bonds.py]
hacf_oracle: [[uv, run, pytest, tests/test_bond_rules.py, "-q"], [uv, run, python, "-I", tools/licence_gate.py]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: rdkit_connectivity rule, proven live against RDKit

## Intent

Register `rdkit_connectivity` and implement it in pure numpy from the confirmed RDKit behaviour facts, with RDKit's insertion order, float32 widening, floor, cap and hydrogen pass. Prove it with hand-pinned synthetic cases in the default suite and a live differential test against RDKit 2026.9.2 through an attributed copy of Eta-RxnCat's `perceive_bonds` (mission R2, R8, R12, R13, R18).

## Covers

US5, US6, US7

## 1. The Confidence Mandate

**Score: 9/10.** Slice 01 fixes the semantics from source before this slice starts, and the live differential test checks every claim against RDKit itself, so no reading goes unchecked. The point short of 10: exact emulation of the spatial-hash order is the hardest part of the mission. R8 says what to do if it proves infeasible (stop, replan) rather than leaving it to judgement.

## Mini-requirements

0. **Preconditions.** Slice 01 is audited. Its licence record has no copyleft-only or unknown entry, or TJ's letter on those entries is quoted in the mission NOTES. Its facts record contradicts nothing in §1 or R8. Otherwise, do not start: report to the lead.
1. **Oracle.** `tests/oracles/rxncat_perceive_bonds.py`: a verbatim copy of `perceive_bonds` (and any helper it needs to build the mol) from eta-rxncat `bec7fa5:src/eta_rxncat/mapping/report.py`, with `rdkit` imported inside the function. The header names the repository (`https://github.com/tjmustard/Eta-RxnCat`), the path, the commit and MIT. An adapter turns a `ChemicalAsset` into the oracle's input type, in the way slice 01's fact 4(e) records.
2. **Registry entry.** `BOND_RULES["rdkit_connectivity"]`: cordero2008 with `metal_variant="l.s."`, `form="additive"`, `factor=0.45`, `min_distance=0.40`, `max_distance=5.45`, `hydrogen_pass="rdkit_quick_remove"`, `precision="float32_widened"`, and a `citation` naming RDKit `Release_2026_09_2` `DetermineConnectivity`/`ConnectTheDots`, BSD-3-Clause, as a behaviour reference.
3. **Radii for the rule.** The metal variant applies only where a row with that variant exists (Mn, Fe, Co). Every other element takes its default row. Implement this as a lookup with `variant="l.s."` that falls back to the default only for elements that have no `l.s.` row in that source. This is the rule's definition, not a silent fallback, and the docstring says so. Z 97-118 raise `MISSING_ELEMENT_DATA` (R12).
4. **Engine** (R8), in `geom/mapping.py` or a private `geom/_rdkit_rule.py`:
   - the ordered candidate enumeration by RDKit's spatial hash, as recorded in slice 01;
   - the blocked pair test in float32-widened arithmetic, in slice 01's recorded order, with the per-axis 5.45 Å check, the floor and the cap;
   - per-atom adjacency lists in insertion order;
   - the H pass, steps A and B, in index order, removing from both ends with slice 01's reordering behaviour.

   The output is sorted `(i, j)`, `order=1.0`. No recursion. The docstring cites RDKit and states the divergences (R12, R13).
5. **US6 errors added:** a non-`None` `scale` with this rule raises `INVALID_GEOMETRY_INPUT`; Z 97-118 raises `MISSING_ELEMENT_DATA` naming every such atom before any distance.
6. **Synthetic cases** (default suite, `tests/test_bond_rules.py`): every case of R8, each with a literal expected edge set derived by hand from the semantics. The derivation is written in the test's comment, with the step-A/B reasoning for the H cases.
7. **Live differential module** `tests/rdkit_check/test_rdkit_equivalence.py` (R2). It compares the oracle with `rule="rdkit_connectivity"` on:
   - every builder structure, the R5 sets (a)-(d) and the R8 synthetic cases;
   - the ADR-0016 allow-list from `ETA_TSOPT_REPO`;
   - R18's `rCov` check for Z 1-96.

   Skip and fail semantics are as R2 states (`CHEMKIT_REQUIRE_RDKIT_CHECK=1`). Any difference fails with the structure, the edges only in ChemKit and the edges only in RDKit. If a hand-pinned synthetic literal disagrees with RDKit, stop and report to the lead; do not re-pin.
8. **Live run.** Through the lane, in slice 01's check environment, with `CHEMKIT_REQUIRE_RDKIT_CHECK=1` and `ETA_TSOPT_REPO` set (`ETA_RXNCAT_REPO` set too, because R2's required mode checks it), run `pytest tests/rdkit_check -q` only. Record the job, platform, rdkit version, the per-set counts and 0 skipped.
9. **US7**: `BOND_RULES` now has exactly three keys; the US7 tests cover the new entry.
10. **Memory and time**: the 1e4-atom run for this rule in the proof (informational).
11. **Ledger**: the `mapping` node description names the three rules; `hypergraph_updater.py` on the changed files.

## 3. Implementation Plan (Task List)

- [ ] Check the preconditions (item 0).
- [ ] Oracle and adapter (item 1); the differential module (item 7); the synthetic literals (item 6).
- [ ] Run the default suite through the lane on the unchanged code and record the new failures; run the live module once to see the oracle working (the rule is missing, so it fails as expected).
- [ ] Registry entry, radii, engine, errors (items 2-5).
- [ ] Default suite and licence gate through the lane (project env); live module through the lane (check env).
- [ ] Memory and time; ledger; proof.

## 4. The Negative Space (Constraints)

- **DO NOT** copy RDKit code; do not import rdkit outside `tests/rdkit_check/` and `tests/oracles/rxncat_perceive_bonds.py`.
- **DO NOT** install rdkit into the project env, or run the licence gate or the whole suite in the check env.
- **DO NOT** keep a divergence list, or narrow the claim, to pass a failing case; report it.
- **DO NOT** change `cordero_scaled`, `pyykko_scaled` or any slice 02-03 pin.
- **DO NOT** read Eta-RxnCat structures here (slice 05), or commit any external coordinates.
- **DO NOT** run anything outside the host heavy-job lane, or push.

## Proof contract

- [ ] The preconditions of item 0 are cited (slice 01 audit, the licence record's outcome, the facts record).
- [ ] `uv run pytest -q` and the licence gate exit 0 through the lane in the project env; the rdkit module is collected and skipped there with R2's reason.
- [ ] `pytest tests/rdkit_check -q` in the check env, through the lane, with `CHEMKIT_REQUIRE_RDKIT_CHECK=1`: exit 0, zero edge differences; platform, rdkit version, per-set counts and 0 skipped recorded.
- [ ] Every R8 synthetic literal passes in the default suite and agrees with live RDKit.
- [ ] R18: the float32 images of ChemKit's rule radii equal RDKit's `GetRcovalent` for Z 1-96.
- [ ] Scale with this rule and Z 97-118 raise as US6 states; `BOND_RULES` has exactly three keys.

## Source material

- `missions/release-0.3.1/SPEC.md` §1, §5.1 R2, R5, R8, R12, R13, R18, §5.4; US5-US7.
- `slices/01-rdkit-check-env/proof/` (licence record, RDKit facts).
- eta-rxncat `bec7fa5:src/eta_rxncat/mapping/report.py` (MIT, TJ).

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- OPR.0.3.1.1 (the check environment, licence record and facts); OPR.0.3.1.3 (the rule API, sets and TSOpt gating pattern).
