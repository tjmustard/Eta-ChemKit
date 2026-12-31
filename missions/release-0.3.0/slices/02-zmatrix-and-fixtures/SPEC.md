---
id: OPR.0.3.0.2
slice: 02-zmatrix-and-fixtures
mission: release-0.3.0
status: active
stage: wip
verified: "2026-12-30 against scaffold (hyper_scope slice create)"
created: "2026-12-30"
intent: "Build geom/zmatrix.py (ZMatrixRow, xyz_to_zmatrix, zmatrix_to_xyz) with a deterministic collinearity guard and one reference-frame predicate shared by writer and reader, and the project's own analytic fixture builders, each checked against infer_bonds."
depends_on: [OPR.0.3.0.1]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: zmatrix
parent: geom
hacf_touches: [src/eta_chemkit/geom/zmatrix.py, src/eta_chemkit/geom/__init__.py, tests/_geometry_builders.py, tests/test_zmatrix_ring_scan.py, tests/test_geom_transforms.py]
hacf_oracle: [[uv, run, pytest, tests/test_zmatrix_ring_scan.py, tests/test_geom_transforms.py, "-q"]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Z-matrix round trip, collinearity guard and the project's fixture builders

## Intent

Build `geom/zmatrix.py` (`ZMatrixRow`, `xyz_to_zmatrix`, `zmatrix_to_xyz`) with a deterministic collinearity guard and one reference-frame predicate shared by writer and reader, and `tests/_geometry_builders.py`, the project's own analytic fixtures, each checked against `infer_bonds`.

## Covers

US1, US2, US3

## 1. The Confidence Mandate

**Score: 9/10.** The row model, reference rules, placement and faults are fixed below (mission D-2, D-4 as amended by R4, R14, R15). The red team measured the one known failure mode (near-collinear frames, 2e-3 to 5e-3 Å); the shared predicate removes it and the near-linear fixtures test it. Fixture geometry is the builder's own, checked by assertion.

## Mini-requirements

Signatures (exact), in `src/eta_chemkit/geom/zmatrix.py`:

```python
COLLINEAR_MIN_DEG = 1.0
COLLINEAR_MAX_DEG = 179.0
ZMATRIX_FRAME_MIN_SIN = 1e-9

class ZMatrixRow(FrozenModel):
    atom_idx: int
    symbol: str
    bond_ref: int | None = None
    bond_len: float | None = None          # angstrom
    angle_ref: int | None = None
    angle_deg: float | None = None         # degrees, [0, 180]
    dihedral_ref: int | None = None
    dihedral_deg: float | None = None      # degrees

def xyz_to_zmatrix(asset: ChemicalAsset, order: Sequence[int] | None = None) -> list[ZMatrixRow]
def zmatrix_to_xyz(rows: Sequence[ZMatrixRow], charge: int = 0, multiplicity: int = 1) -> ChemicalAsset
```

Indices are 0-based (ADR-0005); lengths Å; angles degrees; dihedrals use `measure_dihedral`'s sign (IUPAC) and range `(-180, 180]`.

1. US1, definitions: `angle_deg = angle(atom, bond_ref, angle_ref)` (the angle at `bond_ref`) and `dihedral_deg = dihedral(dihedral_ref, angle_ref, bond_ref, atom)`.
2. US1/US2, **reference order** for `xyz_to_zmatrix` (geometry only; no bond graph, no element data). Row 0: no references. Row 1: `bond_ref` = row 0's atom. For row `r >= 2`: `bond_ref` = the earlier row atom nearest the atom (ties: earliest row). `angle_ref`: among earlier rows other than `bond_ref`, sorted by `(distance to bond_ref, row)`, the first whose `angle(atom, bond_ref, cand)` lies in `[1.0, 179.0]`; if none does, the one with the smallest `|angle − 90|`, ties by the same sort. For `r >= 3`, `dihedral_ref`: among earlier rows other than `bond_ref` and `angle_ref`, sorted by `(distance to angle_ref, row)`, the first whose `angle(bond_ref, angle_ref, cand)` lies in `[1.0, 179.0]`; if none does, the one with the largest bend sine at `angle_ref` (item 3), ties by the same sort.
3. US2, **one frame predicate**, a private function used by both writer and reader: for a reference triple `(a, b, c)` = `(dihedral_ref, angle_ref, bond_ref)`, let `u = x_a − x_b`, `v = x_c − x_b`, each divided by its largest absolute component; the bend sine is `s = ‖u × v‖ / (‖u‖‖v‖)` (`0` if either arm is zero). **Defined** when `s >= ZMATRIX_FRAME_MIN_SIN`. Writer: if defined, store the true dihedral by the `measure_dihedral` atan2 formula (computed in `zmatrix.py`, without `measure_dihedral`'s `1e-3` raise); else store `0.0`. Reader: if defined, the reference plane is the real one; else the fixed perpendicular: `n = unit(p × bc)` with `p = +x`, or `p = +y` when `|bc · x̂| > cos(1°)`, where `bc = unit(x_c − x_b)`.
4. US1, **placement** in `zmatrix_to_xyz`: row 0 at the origin; row 1 at `(0, 0, bond_len)`; row 2 in the `xz` half-plane with `x > 0` (or on the z-axis when its angle is `0` or `180`); later rows by NERF from `(a, b, c)` and the frame of item 3, such that `dihedral(a, b, c, new)` equals the stored value (a test asserts this sign convention directly). Output: atom `row.atom_idx` at index `row.atom_idx`, symbols from the rows, no bonds, no map ids, empty provenance, `charge` and `multiplicity` from the arguments (validated by `ChemicalAsset`).
5. US3 (mission R14), **per-row faults** in a `ZMatrixRow` before-validator raising `ChemKitError` with `INVALID_ZMATRIX` and a message naming `atom_idx` and the field (the ADR-0001 pattern; no Pydantic `ValidationError` escapes for these): an unknown field; `atom_idx` or a `*_ref` not an `int` or a `bool`, or negative; a numeric field not `int`/`float`, a `bool`, or not finite; `bond_len < MIN_ARM_LENGTH` (imported from `transforms`); `angle_deg` outside `[0, 180]`; a `(ref, value)` pair with one `None` and one set; refs present not forming a prefix (bond, then angle, then dihedral); refs not distinct from each other or equal to `atom_idx`.
6. US3, **cross-row faults** in `zmatrix_to_xyz`, `INVALID_ZMATRIX` naming the row position: an empty sequence; an item that is not a `ZMatrixRow`; the `atom_idx` set not exactly `0..n−1`; the number of references not `min(position, 3)`; a reference that is not the `atom_idx` of an earlier row. An unknown symbol raises `INVALID_ELEMENT` through `ChemicalAsset`.
7. `xyz_to_zmatrix` faults: a non-asset → `INVALID_GEOMETRY_INPUT`; `order` not a permutation of `0..n−1` (wrong length, repeats, out of range, a `bool` or non-integer) → `INVALID_ATOM_INDEX`. Both functions run their arithmetic inside `numeric_guard()`; the input is never mutated.
8. **Fixture builders** in `tests/_geometry_builders.py`: `@dataclass(frozen=True) class Fixture: name: str; asset: ChemicalAsset; bonds: frozenset[tuple[int, int]]; ring_atoms: tuple[int, ...]; protected: tuple[tuple[int, int], ...] = ()`, and `FIXTURES: dict[str, Callable[[], Fixture]]` with exactly these names: `n_hexane`, `dimethylbutane_22`, `cyclopentane`, `cyclohexane`, `crown_12_4`, `cyclooctadecane`, `cyclooctadecane_scrambled`, `norbornane`, `trans_decalin`, `dimethylcyclohexane_cis12`, `fluoro_methyl_cyclohexane`, `nickelacyclopentane`, `ts_like_diels_alder`, `acetylene`, `co2`, `diacetylene_methyl`, `near_linear_0p3`, `near_linear_0p8`, `near_linear_0p01`. Plus `ring_polygon(n: int, symbol="C") -> Fixture` and `chain(n: int, symbol="C") -> Fixture` (heavy atoms only, for large-n graph tests). Every geometry is built analytically in the module: zig-zag chains, puckered rings and crown polygons, hydrogens on local bisector frames (C–H 1.09 Å). Ring atoms are numbered `0..m−1` in ring order unless stated. Specifics:
   - `cyclooctadecane_scrambled` is `cyclooctadecane` renumbered by a literal permutation tuple written in the module, chosen so that four consecutive ring atoms land at indices `(8, 14, 16, 2)`; `ring_atoms` lists ring order in the new numbering.
   - `fluoro_methyl_cyclohexane` is 1-fluoro-3-methylcyclohexane with F on ring atom 2 and CH3 on ring atom 4.
   - `nickelacyclopentane` is `Ni(CH2)4(PH3)2`, Ni being ring atom 0 and the CH2 carbons ring atoms 1-4.
   - `ts_like_diels_alder` is a butadiene-like C4H6 and an ethylene-like C2H4 placed so the two terminal-carbon contacts are `2.2` Å; those two pairs are `protected`, are not in `bonds` and are not inferred; with them the six carbons form a ring.
   - `acetylene`, `co2`, `diacetylene_methyl` (H–C≡C–C≡C–CH3, heavy atoms exactly on the z-axis) are exactly collinear where linear. `near_linear_0p3`, `near_linear_0p8`, `near_linear_0p01` are a four-atom heavy chain whose first three atoms bend by 0.3°, 0.8° and 0.01° from linear, plus a fifth atom at a true dihedral of 60° to the chain.
9. **Jitter** (mission R9; no random number generator): every fixture except the linear and near-linear sets adds, to flattened coordinate component `m` (0-based over the `(n, 3)` array), `0.01 · (2·frac((m+1)·0.6180339887498949) − 1)` Å.
10. **Builder checks** (one parametrised test over `FIXTURES`): `infer_bonds(asset)` equals `bonds` exactly; each bond length is within `0.05` Å of the builder's target; no two non-bonded heavy atoms are closer than `1.2 ×` their covalent-radius sum (the `protected` pairs excepted); the D-7 expectations are not tested here (slice 03 does).
11. US1, **round trip** in `tests/test_zmatrix_ring_scan.py`: for every fixture in `FIXTURES`, for the default order and for the shuffled order (`range(n)` sorted by `((a·7919) mod n, a)`): `zmatrix_to_xyz(xyz_to_zmatrix(asset, order))` aligned onto the input with `kabsch_align` has RMSD and maximum deviation each `< 1e-6` Å; symbols and atomic numbers equal. The worst value is printed in the test output for the proof.
12. US2: tests show the guard choosing a non-collinear `angle_ref`/`dihedral_ref` when the nearest candidate is collinear (a hand-placed case), the fallback on `acetylene` and `co2`, and the round trip on all six linear and near-linear fixtures. A test pins the row of `near_linear_0p01`'s fifth atom: its frame is defined (bend sine about `1.7e-4`) and its stored dihedral is `60.0` within `1e-6`.
13. US3: one test per fault in items 5-7, each asserting the code and that the message names the row.
14. `eta_chemkit.geom` exports `ZMatrixRow`, `xyz_to_zmatrix`, `zmatrix_to_xyz` (15 names); the pinned `geom.__all__` test in `tests/test_geom_transforms.py` is extended. `tests/test_zmatrix_ring_scan.py` sets `pytestmark = pytest.mark.filterwarnings("error")`.

## 3. Implementation Plan (Task List)

- [x] Write `src/eta_chemkit/geom/zmatrix.py`: constants, `ZMatrixRow` with its before-validator, the frame predicate, the writer, the NERF reader.
- [x] Export the three names; extend the pinned `__all__` test.
- [x] Write `tests/_geometry_builders.py` with `Fixture`, `FIXTURES`, `ring_polygon`, `chain` and the jitter formula.
- [x] Write `tests/test_zmatrix_ring_scan.py` (Z-matrix section): builder checks, round trips, guard, faults.
- [x] Record the ledger node `zmatrix` (Atomic, `--parent geom`) with edges `zmatrix → transforms, asset, errors` and its `files`; run `hypergraph_updater.py`.
- [x] Run the oracle and the whole suite through the host lane; write the proof with the worst round-trip deviation per fixture.

## 4. The Negative Space (Constraints)

- **DO NOT** take any coordinate from a database, paper, SI or other project; build every fixture analytically here.
- **DO NOT** use a random number generator, `numpy.random` included.
- **DO NOT** call `measure_dihedral` where its `1e-3` sine rule could raise inside the writer; use the predicate of item 3.
- **DO NOT** add a Gaussian/ORCA format, radians or bohr.
- **DO NOT** mutate an input, or return a writable view of an asset's data.
- **DO NOT** add a dependency, touch `pyproject.toml` or `uv.lock`, edit `docs/handoff/`, write `tests/fixtures/` or `tests/candidate_outputs/`, or push.
- **DO NOT** run tests outside the host heavy-job lane.

## Proof contract

- [x] `uv run pytest tests/test_zmatrix_ring_scan.py -q` and `uv run pytest -q` exit 0 through the host lane; counts recorded.
- [x] Every fixture passes its builder check (exact `infer_bonds` graph, lengths, non-bonded distances).
- [x] The round trip is `< 1e-6` Å on every fixture in both orders; the worst value per fixture is recorded.
- [x] Tests show the guard's non-collinear choice, the fallback, the `near_linear_0p01` pin and the NERF sign convention.
- [x] Every fault of items 5-7 raises its code; no `ValidationError` escapes.
- [x] `hyper_ledger.py show` lists `zmatrix`.

## Source material

- `missions/release-0.3.0/SPEC.md` §5.1 R4, R9, R14, R15; US1-US3; §5.4.
- `docs/handoff/v0.3.0.md` (signatures, the 1e-6 Å criterion, the guard).
- `src/eta_chemkit/geom/transforms.py` (`MIN_ARM_LENGTH`, the dihedral formula), `geom/alignment.py` (`kabsch_align`), `geom/mapping.py` (`infer_bonds`), `geom/_checks.py`, `core/frozen.py`, `core/asset.py` (the before-validator pattern).

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- OPR.0.3.0.1 (`INVALID_ZMATRIX`; the underflow-safe guard).
