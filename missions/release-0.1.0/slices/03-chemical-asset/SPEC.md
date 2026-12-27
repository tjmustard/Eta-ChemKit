---
id: OPR.0.1.0.3
slice: 03-chemical-asset
mission: release-0.1.0
status: active
stage: wip
verified: "2026-12-27 against scaffold (hyper_scope slice create)"
created: "2026-12-27"
intent: "Build Bond and ChemicalAsset so that no validating path can produce an inconsistent structure, every domain fault raises a deterministic ChemKitError code, and an asset behaves as an immutable value."
depends_on: [OPR.0.1.0.2]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: compiled
node_id: asset
parent: core
hacf_touches: [src/eta_chemkit/core/asset.py, tests/test_core_asset.py]
hacf_oracle: [[uv, run, pytest, tests/test_core_asset.py, "-q"]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: ChemicalAsset

## Intent

Build `Bond` and `ChemicalAsset` so that no validating path can produce an inconsistent structure, every domain fault raises a deterministic `ChemKitError` code, and an asset behaves as an immutable value.

## Covers

US3, US4, US5, US6, US13

## 1. The Confidence Mandate

**Score: 9/10.** The mechanism is fixed by R1: one `mode="before"` validator on the raw input runs mission §5.4's steps 0-9 in order and normalises; fields are strict. Immutability and value semantics come from `FrozenModel` and `FrozenMap` (slice 02). Verify at build, pinned by tests: that Pydantic passes a `ChemKitError` raised inside a `mode="before"` validator through unwrapped (D-2, R-3); that strict JSON validation accepts arrays for the tuple fields in `model_validate_json` (US13). Either failing is a stop-and-report.

## Mini-requirements

1. US3: each fault listed in mission US3 raises `ChemKitError` with the §5.4 code; `bool` in any integer field raises that field's domain code; a string coordinate and an unknown keyword raise a Pydantic `ValidationError` (step 0).
2. US3: one input with several faults (mismatched lengths + a bond `(2, 0)` + a `nan` + `multiplicity=0`) raises `LENGTH_MISMATCH`; removing each earliest fault in turn yields the next code in §5.4's order.
3. US4: fields cannot be assigned; `provenance` cannot be mutated and is copied from the input; `coords_array()` is a fresh read-only `(n, 3)` `float64` copy; `pickle`, `deepcopy`, `hash`, set membership work; `model_copy(update={"multiplicity": 0})` raises `INVALID_MULTIPLICITY`; `model_construct` with invalid data raises (or the R7 fallback recorded in slice 02 applies).
4. US5: `coords` accepts `(n, 3)` `float64`, `float32` and `int64` arrays and nested sequences, stored as Python-float triples; `from_symbols` fills `atomic_numbers`; `(n, 2)`, `(n, 4)` and ragged inputs raise `LENGTH_MISMATCH`.
5. US6: bonds are stored sorted by `(i, j)`; assets differing only in input bond order are equal and hash equal. Standalone `Bond(i=2, j=0)` raises `INVALID_BOND`.
6. US13: `ChemicalAsset.model_validate_json(a.model_dump_json()) == a` for an asset with bonds, `atom_map_ids` and provenance; provenance dumps as a JSON object.

## 3. Implementation Plan (Task List)

- [ ] Write `Bond(FrozenModel)` in `src/eta_chemkit/core/asset.py` with its own `mode="before"` check (no `bool`, `0 <= i < j`, finite `order > 0`).
- [ ] Write `ChemicalAsset(FrozenModel)` with the single `mode="before"` normaliser implementing steps 0-9 of mission §5.4 in order: unknown keys; numpy conversion and dtype-kind check (`i`, `u`, `f` only) for coords; shape `(n, 3)`; lengths; elements via `elements.py`; finiteness with `offending_atom_indices`; charge; multiplicity with `measured_value`; bonds (accept `Bond`, `(i, j)`, `(i, j, order)` or a mapping; range, duplicates, sort); atom maps; provenance to `FrozenMap`.
- [ ] Add `n_atoms`, `coords_array()`, `from_symbols()`.
- [ ] Add this slice's section to `tests/test_core_asset.py`: one test per US3 fault, the multi-fault ordering ladder, the pinned pass-through test (`ChemicalAsset(... nan ...)` raises `ChemKitError`, not `ValidationError`), US4 value-semantics tests, numpy dtype tests, bond-order equality, JSON round trip.
- [ ] Record, informationally, construction time of a 10⁴-atom asset (R12).
- [ ] Run the oracle; write the proof.

## 4. The Negative Space (Constraints)

- **DO NOT** put domain checks in per-field validators; field order must never decide the error code (R1).
- **DO NOT** coerce `bool` to `int`, accept string coordinates, or let a domain fault surface as `ValidationError`, bare `ValueError` or `AssertionError`.
- **DO NOT** add physical checks (parity, bond lengths): v0.4.0.
- **DO NOT** add `SystemState`, dummy atoms or isotopes.
- **DO NOT** edit `frozen.py`, `errors.py` or `elements.py` beyond a bug fix recorded in the proof.

## Proof contract

- [ ] `uv run pytest tests/test_core_asset.py -q` exit 0, with the count of this slice's tests recorded.
- [ ] One passing test per US3 fault, each asserting the exact `error_code`, including `bool` in every integer field.
- [ ] The multi-fault ladder test passes and asserts the §5.4 order.
- [ ] The pinned pass-through test passes on the locked Pydantic version (its version recorded).
- [ ] US4 tests pass: no assignment, no provenance mutation, input dict copied, read-only `coords_array`, pickle, deepcopy, hash, set, validating `model_copy`.
- [ ] US5, US6 and US13 tests pass (numpy dtypes, `from_symbols`, shape errors, bond-order equality, JSON round trip).
- [ ] The 10⁴-atom construction time is recorded.

## Source material

- `missions/release-0.1.0/SPEC.md` §4 (US3-US6, US13), §5.1 (R1, R2, R3, R7, D-4, D-5, D-7), §5.4 (`asset.py` and the validation order).
- `docs/handoff/v0.1.0.md` (field list).

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- OPR.0.1.0.2
