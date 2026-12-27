---
id: OPR.0.1.0.4
slice: 04-index-permutation
mission: release-0.1.0
status: active
stage: wip
verified: "2026-12-27 against scaffold (hyper_scope slice create)"
created: "2026-12-27"
intent: "Build IndexPermutation, a validated bijection on 0..n-1 with deterministic front-focus construction and apply/invert that round-trip any ChemicalAsset bitwise."
depends_on: [OPR.0.1.0.3]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: compiled
node_id: permutations
parent: core
hacf_touches: [src/eta_chemkit/core/permutations.py, tests/test_core_asset.py]
hacf_oracle: [[uv, run, pytest, tests/test_core_asset.py, "-q"]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: IndexPermutation

## Intent

Build `IndexPermutation`, a validated bijection on `0..n-1` with deterministic front-focus construction and `apply`/`invert` that round-trip any `ChemicalAsset` bitwise.

## Covers

US7, US8, US9

## 1. The Confidence Mandate

**Score: 9/10.** Semantics are fixed by D-6 (0-based), D-8 (what `apply` does to atoms, bonds, maps and provenance) and R2/R3 (value semantics, `extra="forbid"`). Edge cases settled: an empty focus gives the identity; `n_atoms < 1` is `INVALID_PERMUTATION`; `bool` keys, values or focus indices are `INVALID_PERMUTATION`. No JSON form in v0.1.0. No open questions.

## Mini-requirements

1. US9: constructing from `orig_to_work` and `work_to_orig` that are not mutual inverses, not total over `0..n-1`, not injective, empty, or hold `bool` keys or values raises `INVALID_PERMUTATION`; both maps are `FrozenMap`s; `from_mapping` derives `work_to_orig`; a misspelt keyword raises; pickle, deepcopy, hash and set membership work.
2. US7: `from_front_focus(n, focus)` puts focus atoms at `0..k-1` in input order and keeps the rest in their relative order; empty focus gives the identity; a duplicate, out-of-range or `bool` index, `k > n` or `n < 1` raises `INVALID_PERMUTATION`; repeated calls give equal permutations.
3. US8: `apply` puts original atom `work_to_orig[w]` at work index `w`; remaps bonds through `orig_to_work`, re-orients to `i < j` and re-sorts; permutes `atom_map_ids`; leaves `charge`, `multiplicity` and `provenance` unchanged. `invert` does the same with the maps swapped.
4. US8: `perm.invert(perm.apply(a)) == a` with bitwise-equal coordinates, identical bonds and `atom_map_ids`, for every test asset (at least: water; an asset with bonds, partial `atom_map_ids` and provenance; a random permutation of 12 atoms with a fixed seed); an asset whose atom count differs raises `INVALID_PERMUTATION`.

## 3. Implementation Plan (Task List)

- [ ] Write `src/eta_chemkit/core/permutations.py`: `IndexPermutation(FrozenModel)` with a `mode="before"` validator (bool rejection, totality, injectivity, mutual inverse), `n_atoms`, `from_mapping`, `from_front_focus`, `apply`, `invert`.
- [ ] Build the permuted asset through `ChemicalAsset`'s validator (no `model_construct`).
- [ ] Add this slice's section to `tests/test_core_asset.py`: every US7/US8/US9 case, bitwise coordinate comparison (`==` on the stored float tuples, and `np.array_equal` on `coords_array()`), the `i,j,k,l -> 0,1,2,3` example from the handoff with `focus=[i, j, k, l]`.
- [ ] Run the oracle; write the proof.

## 4. The Negative Space (Constraints)

- **DO NOT** stamp the permutation into provenance (it breaks `invert(apply(a)) == a`, D-8).
- **DO NOT** use 1-based indices anywhere (D-6).
- **DO NOT** compare coordinates with a tolerance in the round-trip tests; the contract is bitwise.
- **DO NOT** add a JSON form of `IndexPermutation`.
- **DO NOT** edit `asset.py` beyond a bug fix recorded in the proof.

## Proof contract

- [ ] `uv run pytest tests/test_core_asset.py -q` exit 0, with the count of this slice's tests recorded.
- [ ] Every US9 invalid construction raises `INVALID_PERMUTATION`, including `bool` keys and values; pickle, deepcopy, hash and set tests pass.
- [ ] US7 tests pass: input-order placement, relative order of the rest, empty focus identity, every error case, determinism.
- [ ] US8 round-trip tests pass bitwise for every listed asset, and the atom-count mismatch raises `INVALID_PERMUTATION`.

## Source material

- `missions/release-0.1.0/SPEC.md` §4 (US7-US9), §5.1 (D-6, D-8, R2, R3), §5.4 (`permutations.py`).
- `docs/handoff/v0.1.0.md` (`from_front_focus`).

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- OPR.0.1.0.3
