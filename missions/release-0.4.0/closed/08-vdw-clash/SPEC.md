---
id: OPR.0.4.0.8
slice: 08-vdw-clash
mission: release-0.4.0
status: closed-deferred
stage: wip
verified: "2027-01-01 against scaffold (hyper_scope slice create)"
created: "2027-01-01"
intent: "After TJ's Q-1 letter names the source, add its cited vdw_radius rows under mission R2's (quantity, source) rule, vdw_radius mirroring covalent_radius, and preflight's VDW_CLASH warning with R13's exclusions, R11's count-first cap and a once-per-element MISSING_ELEMENT_DATA warning; droppable, and nothing vdW-valued is typed before the letter."
depends_on: [OPR.0.4.0.2, OPR.0.4.0.4]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: compiled
node_id: validators
parent: eta_chemkit
hacf_touches: [src/eta_chemkit/core/elements.py, src/eta_chemkit/core/data/element_data.csv, SOURCES.yml, src/eta_chemkit/validators/preflight.py, tests/test_vdw_clash.py, tests/_validator_fixtures.py]
hacf_oracle: [[uv, run, pytest, tests/test_vdw_clash.py, tests/test_element_data_quantities.py, tests/test_core_elements.py, "-q"], [uv, run, python, "-I", tools/licence_gate.py]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
closed-on: 2027-01-01
closure-note: Deferred from v0.4.0 by lead ruling 2027-01-01 05:35Z (NOTES); vdW source Q-1 pending TJ. Becomes a v0.4.1 mission when TJ answers.
---

# MiniPRD: van der Waals clash warning (droppable, waits on Q-1)

## Intent

Once TJ's Q-1 letter names a van der Waals source, add its cited rows and `vdw_radius` to the element data under mission R2's `(quantity, source)` rule, and add preflight's `VDW_CLASH` WARNING with R13's exclusions and R11's count-first blocked pairs. An element with no row gives one `MISSING_ELEMENT_DATA` WARNING. Without the letter, the slice does not start, and the lead may drop it (Q-1 C).

## Covers

US15

## 1. The Confidence Mandate

**Score: 9/10.** R2 fixes the rule, the lookup matrix and the provenance, and R11 and R13 fix the check. Slice 04's loader and slice 01's blocked pass are reused. The point short of 10 is the source itself. Its element coverage, variants and table layout are unknown until TJ names it, and they decide the rule's `last_z` and the row locators.

## Mini-requirements

0. **Hard precondition.** TJ's Q-1 letter (advisor row `qitem-20270101034302-dcb18f6d9e9a3257`), relayed by the lead, and the paper at the exact path TJ names. Without both, the slice does not start, and nothing vdW-valued is typed (§6). If TJ answers C, or the lead drops the slice, nothing here is built, and slice 09's README records the handoff's vdW clause as unmet (US15).
1. **Licence and provenance.**
   - Confirm the DOI from the landing page or the Crossref header, never from the data file.
   - Type the rows only from TJ's named source at his path, each with a per-row table locator in the CSV's `locator` column.
   - Extend the `SOURCES.yml` entry for `src/eta_chemkit/core/data/element_data.csv` with the DOI, the table locator and TJ's ruling row in `checked.how`, and update its `git_oid`. `python3 .agents/scripts/hyper_data.py validate --index` must pass.
   - The proof records the source, DOI, locator and how each was read.
2. **Rule** (R2): one `("vdw_radius", <Q-1 id>)` entry in slice 04's rule mapping. Its range brackets the source's own minimum and maximum, both stated in the proof. The unit is `"angstrom"`, and `last_z` is the source's coverage. The source registry gains `<Q-1 id>` with quantity `vdw_radius`. `ELEMENT_DATA_SOURCES` keeps its existing keys and values; adding the new id is the only change, and it is recorded in the proof. Exactly one default row per Z (slice 04's check).
3. **`vdw_radius(element, *, source=<Q-1 id>, variant=None) -> float`** in `core/elements.py` mirrors `covalent_radius`'s lookup matrix (release-0.3.1 R10):
   - an unknown symbol or Z outside 1-118 raises `INVALID_ELEMENT`;
   - an unregistered or non-`str` source, a non-`str` variant, a Z beyond coverage or a missing variant raises `MISSING_ELEMENT_DATA`;
   - a named variant returns its row, the default row included.
   It is not added to `eta_chemkit.core.__all__` or the top-level `__all__` (R18 names no such change). A private non-raising `_vdw_radius_or_none(z)` serves preflight.
4. **`VDW_CLASH`** (US15, R13, R11) in `preflight.py`, in §5.4's order after `COORDINATION_IMPLAUSIBLE`:
   - WARNING for pairs with `d < 0.70 (vdw_i + vdw_j)`.
   - Pairs at hop distance 1 or 2 (`hop_distance` on the Tier 2 graph) are skipped, and so are the active pairs. Under `organometallic` and `ts_guess`, any pair containing a `METAL_Z` atom is skipped.
   - Row blocks over numpy arrays count hits and keep only candidates that can still be in the first 50 by `(i, j)`. Payloads are built for those 50 only. Above 50, one `REPORT_TRUNCATED` INFO payload carries the omitted count and names `VDW_CLASH`.
   - Payload fields: indices `(i, j)`, `measured_value=d`, `expected_range=">= <0.70 (vdw_i + vdw_j)> A"`.
5. **`MISSING_ELEMENT_DATA`**: one WARNING per element with no row, with indices = that element's atoms. Its pairs are skipped. It is emitted after `VDW_CLASH` and before `REPORT_TRUNCATED` (§5.4).
6. **Tests** (`tests/test_vdw_clash.py`, new):
   - `vdw_radius`'s full lookup matrix, and one typed row checked against its locator.
   - The packaged CSV parses; every covalent value and `infer_bonds` result is unchanged (slice 04's checksum).
   - A 1-4 close contact warns, while 1-2 and 1-3 pairs and active pairs never do.
   - Metal pairs are skipped under `organometallic`/`ts_guess` and checked under `organic`.
   - The 51-hit cap, and a missing-row element warning once.
   - The slice 02-03 fixtures' outcomes are unchanged apart from listed new `VDW_CLASH` findings.
   - 10⁴-atom sound-geometry timing (informational, ≤ 2× `infer_bonds`; §8) through the lane.

## 3. Implementation Plan (Task List)

- [ ] Confirm item 0 (the letter and path from the lead). Stop otherwise.
- [ ] Licence and DOI (item 1). Failing tests (item 6) through the lane; record which fail.
- [ ] Rule, rows, `SOURCES.yml` and `vdw_radius` (items 1-3).
- [ ] `VDW_CLASH` and `MISSING_ELEMENT_DATA` (items 4-5).
- [ ] The whole suite, the licence gate and the data guard through the lane; ledger update (`elements`, `validators`) via `hyper_ledger.py` and `hypergraph_updater.py --from-diff`; write the proof with `hyper_spec.py proof`.

**Operating notes.** Run every test and timing through the host heavy-job lane (`hacf-host.py job run`; the standing grant covers measured runs under 60 s and 300 MB). Write each proof item with `python3 .agents/scripts/hyper_spec.py proof`, never by hand: v0.3.1's close lint failed on hand-written proofs. Stage explicit paths only.

## 4. The Negative Space (Constraints)

- **DO NOT** type any vdW value before item 0 holds, or from any source but TJ's at his exact path. Never use a value from memory, another table or another project.
- **DO NOT** read the data file to learn its licence. Use the landing page or the Crossref header.
- **DO NOT** change a covalent value, the CSV header, `covalent_radius` or `infer_bonds`.
- **DO NOT** make any other slice depend on this one, or on vdW data.
- **DO NOT** materialise all pairs or payloads before capping (R11).
- **DO NOT** run anything outside the lane, or push.

## Proof contract

- [ ] Item 0's letter and path are cited (row id, no home path). The DOI, locators, TJ's ruling row and the rule's range against the source's min/max are recorded.
- [ ] The new tests fail before the change (recorded); then `uv run pytest tests/test_vdw_clash.py tests/test_element_data_quantities.py tests/test_core_elements.py -q`, the whole suite and the licence gate exit 0 through the lane.
- [ ] US15: a 1-4 contact below `0.70 (vdw_i + vdw_j)` is one `VDW_CLASH` WARNING. R13's exclusions hold, an element with no row gives one `MISSING_ELEMENT_DATA` WARNING and is skipped, and the cap plus `REPORT_TRUNCATED` holds at 51 hits.

## Source material

- `missions/release-0.4.0/SPEC.md` §5.1 R2, R11, R13; §5.4 (check order, `vdw_radius`); §5.5; §6; US15.
- TJ's Q-1 letter (relayed by the lead) and the source at the exact path it names.
- `src/eta_chemkit/core/elements.py` (`covalent_radius`, slice 04's rules), `src/eta_chemkit/validators/preflight.py`, `src/eta_chemkit/geom/_graph.py` (`hop_distance`, `METAL_Z`), `SOURCES.yml`.

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- OPR.0.4.0.2 (Tier 2 graph, active pairs, the cap); OPR.0.4.0.4 (the `(quantity, source)` loader). Also Q-1 (TJ), which is not a slice.
