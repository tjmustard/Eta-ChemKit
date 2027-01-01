---
id: OPR.0.4.0.4
slice: 04-element-data-quantities
mission: release-0.4.0
status: active
stage: wip
verified: "2027-01-01 against scaffold (hyper_scope slice create)"
created: "2027-01-01"
intent: "Make the element-data loader check each row's range, unit and completeness by (quantity, source) and apply the one-default check to every quantity, keeping the covalent radii, covalent_radius and infer_bonds bit-for-bit unchanged and typing no vdW value."
depends_on: []
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: compiled
node_id: elements
parent: core
hacf_touches: [src/eta_chemkit/core/elements.py, tests/test_element_data_quantities.py]
hacf_oracle: [[uv, run, pytest, tests/test_element_data_quantities.py, tests/test_core_elements.py, tests/test_bond_rules.py, "-q"], [uv, run, python, "-I", tools/licence_gate.py]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Element data keyed by quantity and source

## Intent

Make the element-data loader look up each row's value range, unit and completeness by `(quantity, source)`, and apply the exactly-one-default check to every quantity. The packaged covalent radii, `covalent_radius` and `infer_bonds` stay bit-for-bit unchanged, and no vdW value is typed (mission R2).

## Covers

US16

## 1. The Confidence Mandate

**Score: 9/10.** The parser is one function (`_parse_table`, about 60 lines), and R2 fixes the rule table and the tests. The unchanged covalent tests guard against regression. The point short of 10: the source registry gains a quantity per source, and the builder must keep `ELEMENT_DATA_SOURCES`'s public keys and values exactly while doing so.

## Mini-requirements

1. **Rules** (`core/elements.py`): a private mapping `(quantity, source) -> _QuantityRule(range_lo, range_hi, unit, last_z)` holding `("covalent_radius", "cordero2008") -> (0.2, 2.7, "angstrom", 96)` and `("covalent_radius", "pyykko2009") -> (0.2, 2.7, "angstrom", 118)`. A private mapping gives each registered source its quantity. `ELEMENT_DATA_SOURCES` is unchanged.
2. **Parser** (R2): each row is checked against its `(quantity, source)` rule: range, unit, and a row with no rule is `INVALID_ELEMENT_DATA` naming its line. Duplicate keys are checked as today. The exactly-one-default check runs for every `(quantity, source, z)`. Completeness is gap-free from Z 1 to `last_z` for every registered rule, and the fault names `(quantity, source, z)`. The parse stays lazy and cached (ADR-0008). The structure it returns serves `covalent_radius` exactly as today and keeps non-covalent rows for slice 08.
3. **Tests** (`tests/test_element_data_quantities.py`, new): synthetic CSV text through `_parse_table`, with a test-registered rule `("vdw_radius", "test_src") -> (1.0, 4.0, "angstrom", 2)` injected by `monkeypatch`. A 3.4 Å vdW row loads; a covalent row at 3.4 Å fails; a second default vdW row fails; a missing Z 2 vdW row fails; an unregistered `(quantity, source)` fails. Each failure raises `INVALID_ELEMENT_DATA` with its line or key in the message. The packaged CSV parses to the same covalent values as before, and a test compares every `(source, z, variant)` value with `git show c42d96b`'s parse, done at test-writing time and pinned as a checksum.
4. **Unchanged**: every test in `tests/test_core_elements.py` and `tests/test_bond_rules*.py` passes without edits.

## 3. Implementation Plan (Task List)

- [ ] Failing tests (item 3) through the lane; record which fail.
- [ ] Rules and parser (items 1-2).
- [ ] `tests/test_core_elements.py`, `tests/test_bond_rules*.py`, the whole suite and the licence gate through the lane; ledger update (`elements`) and `hypergraph_updater.py --from-diff`; write the proof with `hyper_spec.py proof`.

**Operating notes.** Run every test through the host heavy-job lane (`hacf-host.py job run`). Write each proof item with `python3 .agents/scripts/hyper_spec.py proof`, never by hand: v0.3.1's close lint failed on hand-written proofs. Stage explicit paths only.

## 4. The Negative Space (Constraints)

- **DO NOT** add a vdW source, row, value or `vdw_radius` (slice 08, after TJ's Q-1 letter).
- **DO NOT** change any covalent value, `ELEMENT_DATA_SOURCES`, `covalent_radius`'s signature or behaviour, or the CSV header.
- **DO NOT** edit `element_data.csv` or `SOURCES.yml`.
- **DO NOT** amend a v0.3.1 test.
- **DO NOT** run anything outside the lane, or push.

## Proof contract

- [ ] The new tests fail on the unchanged code (recorded); then `uv run pytest tests/test_element_data_quantities.py tests/test_core_elements.py tests/test_bond_rules.py -q`, the whole suite and the licence gate exit 0 through the lane.
- [ ] A synthetic vdW row at 3.4 Å loads under the test rule, and a covalent row at 3.4 Å fails with `INVALID_ELEMENT_DATA`; the default-count and gap faults for a non-covalent quantity fail, with their keys named.
- [ ] `git diff c42d96b -- tests/test_core_elements.py tests/test_bond_rules.py src/eta_chemkit/core/data/` is empty, and the covalent checksum test passes.

## Source material

- `missions/release-0.4.0/SPEC.md` §5.1 R2; US16.
- `src/eta_chemkit/core/elements.py` (`_parse_table`, `_SOURCE_LAST_Z`, `_RADIUS_RANGE`), `tests/test_core_elements.py`.
- ADR-0008, ADR-0010, ADR-0022 (context, PROPOSED).

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- none (independent of slices 01-03; it must land before slice 08).
