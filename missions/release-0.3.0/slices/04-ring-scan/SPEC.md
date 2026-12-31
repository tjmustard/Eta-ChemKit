---
id: OPR.0.3.0.4
slice: 04-ring-scan
mission: release-0.3.0
status: active
stage: wip
verified: "2026-12-30 against scaffold (hyper_scope slice create)"
created: "2026-12-30"
intent: "Build geom/ring_scan.py: focus-first and double-ended Z-matrix builders over a forest that keeps every protected bond, and bond, angle and dihedral scans whose rigid motions keep the original numbering and report every cut as a ring closure with seam warnings."
depends_on: [OPR.0.3.0.2, OPR.0.3.0.3]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: ring_scan
parent: geom
hacf_touches: [src/eta_chemkit/geom/ring_scan.py, src/eta_chemkit/geom/__init__.py, src/eta_chemkit/geom/_graph.py, tests/test_zmatrix_ring_scan.py, tests/test_geom_transforms.py, tests/test_geom_graph.py, tests/_geometry_builders.py]
hacf_oracle: [[uv, run, pytest, tests/test_zmatrix_ring_scan.py, tests/test_geom_graph.py, tests/test_geom_transforms.py, "-q"]]
lore_refs: [ADR-0017]
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Focus-first and double-ended builders, bond/angle/dihedral scans and frame reports

## Intent

First amend `_graph.scan_sides` so a scan opens the fewest rings (mission R19). Then build `geom/ring_scan.py`: `build_focused_zmatrix` and `build_double_ended_zmatrix` over a spanning forest that keeps every protected bond, and `scan_bond`, `scan_angle` and `scan_dihedral` whose rigid double- or single-ended motions keep the original numbering and report every cut as a ring closure with its seam warnings.

## Covers

US4, US5, US6, US7, US8, US9

## 1. The Confidence Mandate

**Score: 9/10.** The motions are D-3's (sign-checked by the red team), the graph work is slice 03's with the one amendment of item 0 (mission R19, its new pins computed by hand in the mission log), and the row rules, reports and fault order are fixed below (mission R2, R3, R6, R8, R16, R19, R20). The acceptance is geometric and checked to `1e-9` against a prediction the test computes itself.

## Mini-requirements

Signatures (exact), in `src/eta_chemkit/geom/ring_scan.py`:

```python
class ScanZMatrix(FrozenModel):
    rows: tuple[ZMatrixRow, ...]          # work numbering
    permutation: IndexPermutation         # original <-> work
    cut_bonds: tuple[Bond, ...]           # original numbering, sorted by (i, j)
    focus: tuple[int, ...]                # original numbering
    kind: Literal["focused", "double_ended"]
class RingClosure(FrozenModel):
    bond: Bond; distance: float; delta: float
class ScanFrame(FrozenModel):
    asset: ChemicalAsset                  # original numbering
    target_value: float
    cut_bonds: tuple[Bond, ...]
    ring_closure_distance: float | None
    ring_closure_delta: float | None
    ring_closures: tuple[RingClosure, ...]
    warnings: tuple[ErrorPayload, ...]
def build_focused_zmatrix(asset, focus: Sequence[int], *, bonds=None, protected_bonds=()) -> ScanZMatrix
def build_double_ended_zmatrix(asset, center_atoms: Sequence[int], *, bonds=None, protected_bonds=()) -> ScanZMatrix
def scan_bond(asset, atoms: tuple[int, int], targets: Sequence[float], *, mode="double", bonds=None, protected_bonds=(), strain_tolerance=0.05) -> list[ScanFrame]
def scan_angle(asset, atoms: tuple[int, int, int], targets, *, mode="double", bonds=None, protected_bonds=(), strain_tolerance=0.05) -> list[ScanFrame]
def scan_dihedral(asset, atoms: tuple[int, int, int, int], targets, *, mode="double", bonds=None, protected_bonds=(), strain_tolerance=0.05) -> list[ScanFrame]
```

`ring_scan` re-exports `_graph.select_ring_cut_bond`. Every function is pure; inputs are never mutated; provenance passes through.

0. **Fewest seams first** (mission R19), in `src/eta_chemkit/geom/_graph.py`, done and tested before items 1-11. `scan_sides` keeps its signature, its ends and pivot, its `ScanSides` result, sides, fixed set and side check. Only the choice of cuts changes: on `H0` (G with the pivot edge, or the angle's vertex `j`, removed), list the blocks on the block-cut-tree path between the ends in path order, each with its entry and exit vertex. For each block alone, run the greedy loop over that block's usable edges (not protected, not joining two atoms adjacent in the scan tuple), cutting the best by the shared ranking key until entry and exit are apart within the block, then the reverse-order minimality pass on that block's cuts; a block that cannot be separated drops out. Keep the surviving set with the fewest cuts, ties by the sorted tuple of its cuts' ranking keys, smallest first. None survives: `NO_CUTTABLE_BOND`, naming the protected and excluded edges on the path (the existing message text stays). `select_ring_cut_bond(..., pivot=)` returns the smallest-key cut of that set; without `pivot` it is unchanged; `forest_cut` is unchanged. Iterative only (no recursion), as the rest of `_graph.py`. Docstrings of `scan_sides` and `select_ring_cut_bond` state the rule and that a cage block may get an inclusion-minimal set that is not minimum. **Tests** in `tests/test_geom_graph.py`: re-pin `trans_decalin` dihedral `(6,7,8,9)` to `(((0, 9), 0),)` with its comment rewritten; in `test_select_with_pivot_returns_the_first_cut_of_the_scan_loop` (rename it to say what it now checks) the selector returns `(0, 1)` and `scan_sides` gives `(((0, 1), 0),)`; add a test that no scan cuts a ring block when a usable bridge on the path separates the ends (decalin ring-B dihedral and the fused 6+5 graph), and one where the only bridges on the path are excluded or protected, so a ring block is cut (norbornane `(0,1,2,3)` stays `((0,6),0),((4,5),0)`); keep every other pin. If any other existing pin changes, the builder stops and reports it to the lead rather than re-pinning it.

1. **Fault order** for every public function: (1) asset (`INVALID_GEOMETRY_INPUT`); (2) atom-index arguments (`focus` 2-4 distinct atoms, `center_atoms` exactly 4 distinct, `atoms` the stated length and distinct; type, range, repeats → `INVALID_ATOM_INDEX`); (3) `bonds` and `protected_bonds` (slice 03 `build_graph`/`normalise_pairs`: `INVALID_BOND`, `INVALID_ATOM_INDEX`, explicit empty `bonds` → `INVALID_GEOMETRY_INPUT`); (4) other arguments → `INVALID_GEOMETRY_INPUT`: `targets` a non-empty sequence of finite reals, no `bool`; a bond target `>= MIN_ARM_LENGTH`; an angle target in `[1.0, 179.0]`; `mode` in `{"double", "single"}`; `strain_tolerance` a finite real `>= 0`; (5) `MISSING_ELEMENT_DATA` when bonds are inferred; (6) degeneracy of the current coordinate through `measure_angle`/`measure_dihedral` (`DEGENERATE_GEOMETRY`; an angle scan whose current angle is `> 179.0` or `< 1.0` has no rotation axis and raises it too); (7) `NO_CUTTABLE_BOND`; (8) `INVALID_SCAN_DEFINITION`. All arithmetic runs inside `numeric_guard()`.
2. US4, **focused builder** (mission R2, R8): `permutation = IndexPermutation.from_front_focus(n, focus)`. G = `build_graph`; cuts = `forest_cut(G, roots=focus)`; the tree is G minus the cuts. Row `m < len(focus)` is `focus[m]` with `bond_ref = focus[m−1]`, `angle_ref = focus[m−2]`, `dihedral_ref = focus[m−3]` where `m` allows, and no guard override: an angle with an arm below `MIN_ARM_LENGTH`, or a dihedral triple whose frame is undefined under slice 02's predicate, raises `DEGENERATE_GEOMETRY`. Later rows: breadth-first over the tree from all focus atoms (layer 0), ordered by `(layer, parent row, original index)`; `bond_ref` = tree parent; `angle_ref` then `dihedral_ref` chosen from, in order, the parent's own `bond_ref` and `angle_ref`, the parent's placed neighbours in G in row order, then all placed atoms by `(distance to the parent, row)`, each passing the `[1.0, 179.0]` guard, else slice 02's fallback. A component with no focus atom is attached to the placed atom nearest any of its atoms (ties by row, then original index), its nearest atom first, as a geometric reference only. Rows are written in work numbering (`atom_idx` = work index, references work indices); values come from the input geometry, dihedrals per slice 02's frame predicate. `cut_bonds` = the forest cuts as `Bond`s in original numbering, sorted.
3. US5, **double-ended builder**: `center_atoms = (i, j, k, l)`; work order `j, k, i, l` (a permutation from `IndexPermutation.from_mapping` with `j→0, k→1, i→2, l→3`, the rest by ascending original index); rows `j`; `k: (bond j)`; `i: (bond j, angle k)`; `l: (bond k, angle j, dihedral i)`. The `l` row's `dihedral_deg` equals `measure_dihedral(i, j, k, l)` within `1e-9`; if that measure raises, the builder raises `DEGENERATE_GEOMETRY`. Cuts = `forest_cut(G, roots=(j, k, i, l))`. Later rows as item 2, from the four roots. `kind="double_ended"`, `focus=(i, j, k, l)`.
4. US4/US5 **round trip**: on every ring and acyclic fixture of `tests/_geometry_builders.py` with a valid focus (the first four ring atoms, or four consecutive chain atoms): `permutation.invert(zmatrix_to_xyz(rows))` aligned onto the input with `kabsch_align` is within `1e-6` Å (RMSD and maximum deviation). Neither builder's `cut_bonds` ever holds a protected bond (tested with each ring bond protected in turn, and on `ts_like_diels_alder`).
5. US7, **scan contract** (D-3 with mission R3, R6): G, the cuts and the sides come from `scan_sides(G, kind, atoms)` **once**, on the input; no frame re-infers bonds. `Δ = target − current` (dihedral wrapped into `(−180, 180]`). `mode="double"`: side A moves by `−Δ/2`, side B by `+Δ/2`; `mode="single"`: A fixed, B by `Δ`. Bond: translate along `unit(x_j − x_i)` (B away from A for `Δ > 0`). Angle: rotate about `unit((x_i − x_j) × (x_k − x_j))` through `x_j`. Dihedral: rotate about `unit(x_k − x_j)` through `x_j`. Fixed atoms never move. Each frame's asset is the input with new coordinates only: `symbols`, `atomic_numbers`, `bonds`, `atom_map_ids`, `charge`, `multiplicity`, `provenance` equal the input exactly. `target_value` stores each target, dihedrals normalised to `(−180, 180]`.
6. US8, **frame report** (D-8): for each scan cut `(a, b)`, `RingClosure(bond=Bond(a, b), distance=|x_a − x_b| in the frame, delta=distance − input distance)`, in `(a, b)` order; `cut_bonds` lists the same bonds. `ring_closure_distance`/`ring_closure_delta` are the closure with the largest `|delta|` (ties: smallest `(a, b)`), or `None` with no cut. **Warnings**, in this order: one `RING_CLOSURE_STRAIN` per cut (`measured_value=delta`, `offending_atom_indices=(a, b)`, severity `"WARNING"` if `|delta| > strain_tolerance`, else `"INFO"`); one `CUT_BOND_FALLBACK` `"WARNING"` per cut of tier 1-3, its message naming the reason (stereocentre, metal end, or both); one `ISOLATED_ATOM` `"WARNING"` when `BondGraph.isolated` is not empty (offending indices = those atoms). Warnings are never raised.
7. US7 **tests** (`tests/test_zmatrix_ring_scan.py`, scan section): for bond, angle and dihedral scans in both modes on `n_hexane`, `cyclohexane`, `cyclopentane`, `cyclooctadecane`, `crown_12_4`, `norbornane` and `ts_like_diels_alder` (a bond scan along one protected pair), with at least three targets each: (a) the measured coordinate equals `target_value` within `1e-9` (dihedrals by the wrapped difference `abs(((m − t + 180) % 360) − 180)`); (b) every atom matches the rigid-motion prediction the test computes from `ScanSides` within `1e-9` Å; (c) every distance inside A, inside B and inside the fixed set is preserved within `1e-9` Å; (d) the identity fields equal the input; (e) a dihedral target of `180.0` passes by the wrapped difference.
8. US8 **tests**: `cyclooctadecane_scrambled` dihedral `(8, 14, 16, 2)` over at least 6 targets: every frame keeps the input numbering (symbols and identity fields equal; the scanned dihedral meets its target), reports one cut, its `RingClosure`, `ring_closure_distance` and `ring_closure_delta`, and one `RING_CLOSURE_STRAIN`; `n_hexane` gives `None`, `None`, `()` and no warnings; `fluoro_methyl_cyclohexane` dihedral `(0,1,2,3)` carries `CUT_BOND_FALLBACK` naming the stereocentre; `nickelacyclopentane` carries it naming the metal; a `strain_tolerance` large enough turns a `"WARNING"` into `"INFO"`; `bonds=` missing all of one atom's bonds gives `ISOLATED_ATOM`; the protected property holds on every frame of every scan test.
9. US9: one test per fault of item 1 (the code, and that the earlier step wins on a two-fault input); no bare exception, Pydantic error or numpy warning escapes; a 3-frame dihedral scan of `ring_polygon(2000, with_jitter=False)` through `bonds=`, dihedral `(0, 1, 2, 3)`, targets `10.0, 20.0, 30.0`, completes and meets its targets (time printed for the proof); before scanning, the test asserts the bend sines at atoms 1 and 2 are `>= 2e-3` (mission R20). `tests/_geometry_builders.ring_polygon` gains the keyword `with_jitter: bool = True`, passed to `_finish`; the default is unchanged and nothing else in the builders changes. The test file keeps `pytestmark = pytest.mark.filterwarnings("error")`.
10. **Exports** (D-13): `eta_chemkit.geom` adds `ScanZMatrix`, `RingClosure`, `ScanFrame`, `build_focused_zmatrix`, `build_double_ended_zmatrix`, `select_ring_cut_bond`, `scan_bond`, `scan_angle`, `scan_dihedral`, giving 24 names; the pinned `geom.__all__` test is extended to 24; `import eta_chemkit` still imports no `geom` module.
11. Docstrings state: the two meanings of `cut_bonds` (builder: every ring opening needed for a tree; scan: only the cuts that separate the sides); that ChemKit never relaxes the seam; and, on `scan_bond`, that scanning one partial bond of a Diels-Alder-like TS with the other protected may cut a covalent bond at tier 0, which is legal and reported.

## 3. Implementation Plan (Task List)

- [x] Amend `_graph.scan_sides` and `select_ring_cut_bond(pivot=)` per item 0; re-pin and add the graph tests; run `tests/test_geom_graph.py` through the host lane before going on.
- [x] Add `with_jitter` to `ring_polygon` (item 9).
- [x] Write `src/eta_chemkit/geom/ring_scan.py`: models, the two builders, the three scans on a shared private scan core.
- [x] Export the nine names; extend the pinned `__all__` test to 24.
- [x] Add the builder and scan sections of `tests/test_zmatrix_ring_scan.py` per items 4 and 7-9.
- [x] Record the ledger node `ring_scan` (Atomic, `--parent geom`) with edges `ring_scan → zmatrix, graph, transforms, permutations, asset, errors` and its `files`; update the `graph` node's description for the fewest-cut rule if it states the old one; run `hypergraph_updater.py`.
- [x] Run the oracle and the whole suite through the host lane; write the proof with the worst deviations and the 2,000-atom time.

## 4. The Negative Space (Constraints)

- **DO NOT** put a protected bond in any `cut_bonds`.
- **DO NOT** renumber atoms in any returned asset, recompute G, the cuts or the sides per frame, or relax or close the seam.
- **DO NOT** raise a warning, or drop one; **DO NOT** fall back silently.
- **DO NOT** let a bare exception, Pydantic error or numpy warning escape for a listed fault.
- **DO NOT** add a dependency, touch `pyproject.toml` or `uv.lock`, edit `docs/handoff/`, write `tests/fixtures/` or `tests/candidate_outputs/`, or push.
- **DO NOT** copy code from Eta-RxnCat or Eta-TSOpt without naming repository, path and commit in the commit message and module header.
- **DO NOT** run tests outside the host heavy-job lane.

## Proof contract

- [ ] `uv run pytest tests/test_zmatrix_ring_scan.py -q` and `uv run pytest -q` exit 0 through the host lane; counts recorded.
- [ ] Builder round trips within `1e-6` Å on every tested fixture; the `l` row's dihedral equals `measure_dihedral(i,j,k,l)` within `1e-9`.
- [ ] Every scan frame meets its target within `1e-9`, matches the rigid-motion prediction within `1e-9` Å, and keeps the identity fields; worst values recorded.
- [ ] The `(8, 14, 16, 2)` scan reports its closure on every frame; tier-1 and tier-2 fallback warnings and `ISOLATED_ATOM` are shown.
- [ ] Item 0: `trans_decalin` `(6,7,8,9)` gives `(((0, 9), 0),)`, the fused 6+5 pivot `(2, 3)` gives `(0, 1)` and `(((0, 1), 0),)`, norbornane and the other decalin pins are unchanged; `tests/test_geom_graph.py` passes in full.
- [ ] Zero protected-bond violations across builders and scans.
- [ ] `geom.__all__` has 24 names; the 2,000-atom scan time is recorded; `hyper_ledger.py show` lists `ring_scan`.

## Source material

- `missions/release-0.3.0/SPEC.md` §5.1 D-3, D-8, D-9 (restated here), R2, R3, R6, R8, R13, R16; US4-US9; §5.4.
- `docs/handoff/v0.3.0.md` (the `ScanFrame` fields and acceptance criteria).
- `missions/release-0.3.0/SPEC.md` §5.1 R19 (item 0) and R20 (item 9).
- `slices/03-graph-and-cut-selection/proof/02-qa.md` and `slices/02-zmatrix-and-fixtures/proof/02-qa.md` (the audits that found the two risks).
- `src/eta_chemkit/geom/_graph.py` (slice 03), `geom/zmatrix.py` (slice 02), `geom/transforms.py`, `core/permutations.py` (`from_front_focus`, `from_mapping`, `invert`).

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- OPR.0.3.0.2 (Z-matrix, builders), OPR.0.3.0.3 (`_graph.py`).
