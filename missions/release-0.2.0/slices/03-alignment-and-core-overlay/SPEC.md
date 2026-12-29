---
id: OPR.0.2.0.3
slice: 03-alignment-and-core-overlay
mission: release-0.2.0
status: active
stage: wip
verified: "2026-12-29 against scaffold (hyper_scope slice create)"
created: "2026-12-29"
intent: "Build kabsch_align with a proper-rotation guard and degeneracy flag, and map_conserved_core, verified against an independent Horn-quaternion oracle."
depends_on: [OPR.0.2.0.2]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: compiled
node_id: alignment
parent: geom
hacf_touches: [src/eta_chemkit/geom/alignment.py, src/eta_chemkit/geom/mapping.py, src/eta_chemkit/geom/__init__.py, tests/test_geom_transforms.py]
hacf_oracle: [[uv, run, pytest, tests/test_geom_transforms.py, "-q"]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Kabsch alignment and conserved-core overlay

## Intent

Build `geom/alignment.py` (`kabsch_align`, `AlignmentResult`) with a proper-rotation guard and a degeneracy flag, and `map_conserved_core` with `MappingResult` in `geom/mapping.py`, verified against an independent Horn-quaternion oracle.

## Covers

US4, US7

## 1. The Confidence Mandate

**Score: 9/10.** The algorithm, the degeneracy criterion, the oracle and the result invariants are fixed below (mission R5, R6, R13, R14b). The handoff's two acceptance numbers (`rmsd < 1e-10`, `det(R) == +1.0` within `1e-12`) are pinned. No data is needed.

## Mini-requirements

Signatures (exact):

```python
def kabsch_align(mobile: ChemicalAsset, reference: ChemicalAsset, mobile_indices: Sequence[int] | None = None, ref_indices: Sequence[int] | None = None) -> tuple[ChemicalAsset, AlignmentResult]
def map_conserved_core(source: ChemicalAsset, target: ChemicalAsset, core_indices_source: Sequence[int], core_indices_target: Sequence[int]) -> MappingResult
```

1. US4, algorithm: paired points `P` (mobile) and `Q` (reference) in pair order; centred `Pc`, `Qc` about their means `p̄`, `q̄`; `H = Pcᵀ Qc`; `U, S, Vᵀ = numpy.linalg.svd(H)`; `d = sign(det(V Uᵀ))`, with `d = 0` kept as a guard mapped to `+1`; `R = V diag(1, 1, d) Uᵀ`; `t = q̄ - R p̄`; every mobile atom moves by `x' = R x + t`. `rmsd` and `max_deviation` are computed from the moved paired coordinates against `Q`, never from the singular-value shortcut. A `LinAlgError` is converted to `INVALID_GEOMETRY_INPUT`; arithmetic runs inside `numeric_guard()`.
2. US4, result: `AlignmentResult` is a `FrozenModel` with `rmsd: float`, `max_deviation: float`, `rotation_matrix` (3×3 tuple of float, row-major), `translation_vector` (3-tuple), `n_pairs: int`, `degenerate: bool`, and methods `rotation_array()` and `translation_array()` returning read-only `float64` copies. It pickles, hashes and compares as a value. The aligned asset is the whole mobile asset moved, with bonds, atom map ids, charge, multiplicity and provenance unchanged.
3. US4, validation in the order of slice 01's `_checks` docstring: both assets (`as_asset`); `mobile_indices`, `ref_indices` (index rule: `bool`, out of range, `-1`, repeats, empty → `INVALID_ATOM_INDEX`); unequal list lengths, or both `None` with different atom counts, or exactly one `None` with the other list's length not equal to that asset's atom count → `LENGTH_MISMATCH`; fewer than 3 pairs → `DEGENERATE_GEOMETRY`.
4. US4, degeneracy (mission R5): with `s1 >= s2 >= s3`, `degenerate = (s2 <= KABSCH_RANK_TOL · s1) or (d < 0 and (s2 - s3) <= KABSCH_RANK_TOL · s1)`, `KABSCH_RANK_TOL = 1e-6`, a module constant in `alignment.py`. All-coincident points (`s1 = 0`) are degenerate. A degenerate set returns a result (never raises): its RMSD is still the minimum and `det(R) = +1`, but `R`, `t` and the coordinates of unpaired atoms are unspecified; the docstring says so.
5. US4, acceptance: a synthetic rotation (non-trivial axis and angle) plus translation of the pinned test asset, aligned back, gives `rmsd < 1e-10` Å. For the mirror image of the reference (coordinates with `x → -x`), `abs(det(R) - 1.0) <= 1e-12`, `RᵀR = I` within `1e-12`, the RMSD exceeds `0.1` Å, and it equals the oracle's RMSD within `1e-9` Å.
6. US4, test asset and oracle (mission R6): the pinned asset is a CHFClBr-shaped tetrahedron written literally in the test file (C at the centre, H, F, Cl, Br at distinct distances); the test first asserts that the singular values of its centred coordinates are all `> 0.1` Å and differ pairwise by `> 0.05`, so the mirror case is neither planar nor reflection-degenerate. The oracle, written in the test file only, is Horn's 1987 quaternion method: build the 4×4 symmetric matrix `N` from `H`, take the eigenvector of its largest eigenvalue as the unit quaternion of the best proper rotation, apply it, and compute the RMSD.
7. US4, degenerate tests: three collinear pairs and three coincident pairs each give `degenerate=True`, `det(R) = +1` within `1e-12`, `RᵀR = I` within `1e-12`, and RMSD equal to the oracle's within `1e-9`; the test asserts nothing about unpaired-atom coordinates. A well-spread set gives `degenerate=False`.
8. US7: `map_conserved_core` validates `source`, `target`, then both core lists with the index rule (non-empty, no repeats, in range), then `LENGTH_MISMATCH` on unequal lengths, then `DEGENERATE_GEOMETRY` on fewer than 3 pairs, then `CORE_MISMATCH` (with `offending_atom_indices` the source indices) when any pair's atomic numbers differ. It aligns the whole `source` onto `target` through `kabsch_align` with those pairs.
9. US7, result (mission R14b): `MappingResult` is a `FrozenModel` with `aligned: ChemicalAsset`, `core_pairs: tuple[tuple[int, int], ...]`, `deviations: tuple[float, ...]` (Euclidean distance after alignment, per core pair, in pair order, Å; the docstring says so), `core_rmsd: float`, `alignment: AlignmentResult`. Tests pin `core_rmsd == alignment.rmsd` (exact), `max(deviations) == alignment.max_deviation` (exact), and `core_rmsd == sqrt(mean(d²))` within `1e-15` relative. A rigidly moved copy of `target` as `source` gives `core_rmsd < 1e-10` Å.
10. `eta_chemkit.geom` exports `kabsch_align`, `map_conserved_core`, `AlignmentResult`, `MappingResult`. No function mutates an input.

## 3. Implementation Plan (Task List)

- [ ] Write `src/eta_chemkit/geom/alignment.py`: `AlignmentResult`, `KABSCH_RANK_TOL`, `kabsch_align`.
- [ ] Write `src/eta_chemkit/geom/mapping.py` with `MappingResult` and `map_conserved_core` (slice 05 adds `infer_bonds` to this file).
- [ ] Export the four names from `geom/__init__.py`.
- [ ] Add alignment and mapping sections to `tests/test_geom_transforms.py`: the pinned asset and its spread assertion, the Horn oracle, mini-requirements 3-9, value semantics (pickle, hash, equality) of both models, inputs unchanged.
- [ ] Record ledger nodes `alignment` and `mapping` (Atomic, `--parent geom`) with `alignment → transforms, asset, errors` and `mapping → alignment, asset, errors` (slice 05 adds `mapping → elements`); run `hypergraph_updater.py`.
- [ ] Run the oracle and the whole suite; write the proof.

## 4. The Negative Space (Constraints)

- **DO NOT** let a reflection through: `det(R) = +1` always.
- **DO NOT** compute the RMSD from singular values, or use the Horn method in the package (it is the test's independent oracle only).
- **DO NOT** assert unpaired-atom coordinates in a degenerate case, or raise on a degenerate set of 3 or more pairs.
- **DO NOT** add weighting, symmetry-aware permutation, or automatic core detection.
- **DO NOT** add `infer_bonds` or import element data in this slice.
- **DO NOT** copy code from Eta-RxnCat or Eta-TSOpt without naming repository, path and commit in the commit message and module header.
- **DO NOT** add a dependency (no SciPy), touch `pyproject.toml` or `uv.lock`, edit `docs/handoff/`, or push.

## Proof contract

- [ ] `uv run pytest tests/test_geom_transforms.py -q` exits 0 and `uv run pytest -q` exits 0; counts recorded.
- [ ] Test shows synthetic rigid motion recovered with `rmsd < 1e-10` Å (value recorded).
- [ ] Test shows the mirror case: `det(R) == +1.0` within `1e-12`, RMSD `> 0.1` Å and equal to the Horn oracle within `1e-9` (values recorded).
- [ ] Tests show the degeneracy flag on collinear and coincident sets and its absence on a spread set.
- [ ] Tests show `LENGTH_MISMATCH`, `DEGENERATE_GEOMETRY` (< 3 pairs), `INVALID_ATOM_INDEX` and `CORE_MISMATCH` cases, and the `MappingResult` invariants.
- [ ] `hyper_ledger.py show` lists `alignment` and `mapping`.

## Source material

- `missions/release-0.2.0/SPEC.md` §5.1 R5, R6, R13, R14b; §5.4 conventions.
- `docs/handoff/v0.2.0.md` (signatures, acceptance criteria).
- Horn, B. K. P. (1987), "Closed-form solution of absolute orientation using unit quaternions", *J. Opt. Soc. Am. A* 4, 629 (the oracle's method, written from the paper's description).
- `src/eta_chemkit/core/frozen.py` (`FrozenModel`); `src/eta_chemkit/geom/_checks.py`, `transforms.py`.

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- OPR.0.2.0.2 (transforms and the `geom` package).
