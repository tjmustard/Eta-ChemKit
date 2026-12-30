---
id: OPR.0.2.0.2
slice: 02-transforms
mission: release-0.2.0
status: active
stage: wip
verified: "2026-12-29 against scaffold (hyper_scope slice create)"
created: "2026-12-29"
intent: "Build geom/transforms.py: centroid, translation, Rodrigues and quaternion rotation, and distance, angle and dihedral measures with fixed units, signs and degeneracy criteria."
depends_on: [OPR.0.2.0.1]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: transforms
parent: geom
hacf_touches: [src/eta_chemkit/geom/transforms.py, src/eta_chemkit/geom/__init__.py, tests/test_geom_transforms.py]
hacf_oracle: [[uv, run, pytest, tests/test_geom_transforms.py, "-q"]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Rigid transforms and internal-coordinate measures

## Intent

Build `geom/transforms.py`: centroid, translation, Rodrigues and quaternion rotation, and distance, angle and dihedral measures, with fixed units, sign conventions and degeneracy criteria, all pure over immutable `ChemicalAsset` values.

## Covers

US1, US2, US3

## 1. The Confidence Mandate

**Score: 9/10.** Signatures come from the handoff; conventions, formulas and the degeneracy criteria are fixed below (mission R2, R10-R13). Every function validates through slice 01's `geom/_checks.py` in its documented check order. No data is needed.

## Mini-requirements

Signatures (exact):

```python
def centroid(coords: ChemicalAsset | ArrayLike, indices: Sequence[int] | None = None) -> np.ndarray
def translate(asset: ChemicalAsset, vector: ArrayLike) -> ChemicalAsset
def rotate_rodrigues(asset, axis: ArrayLike, angle_deg: float, origin: ArrayLike | None = None, subset: Sequence[int] | None = None) -> ChemicalAsset
def rotate_quaternion(asset, quat_wxyz: ArrayLike, origin: ArrayLike | None = None, subset: Sequence[int] | None = None) -> ChemicalAsset
def measure_distance(asset, i: int, j: int) -> float                    # Å
def measure_angle(asset, i: int, j: int, k: int) -> float               # degrees, [0, 180]
def measure_dihedral(asset, i: int, j: int, k: int, l: int) -> float    # degrees, (-180, 180]
```

1. US2: `centroid` accepts a `ChemicalAsset` or an `(n, 3)` real array with `n >= 1` (`as_real_array`), optionally limited to `indices` (`check_indices`; empty, repeated, out-of-range, `bool` → `INVALID_ATOM_INDEX`), and returns a new `(3,)` `float64` array: the unweighted mean. The caller's array is never modified.
2. US2: `translate(asset, v)` returns a new asset whose coordinates are `x + v`, every other field equal (bonds, map ids, charge, multiplicity, provenance). `v` must be a finite real `(3,)` vector, else `INVALID_GEOMETRY_INPUT`.
3. US3: Rotations are active and right-handed, in degrees. Rodrigues: unit axis `k` (`as_nonzero_direction`), `R = I + sinθ K + (1 - cosθ) K²` with `K` the cross-product matrix of `k`. Quaternion `(w, x, y, z)`, Hamilton convention, `v' = q v q*`, normalised with `as_nonzero_direction`, turned into one 3×3 matrix. Both apply `x' = R (x - o) + o` to the rotated atoms only. `origin=None` means the unweighted centroid of the rotated atoms (`subset` if given, else all); an explicit origin is a finite real `(3,)` vector. `subset` follows the index rule and must not be empty. Atoms outside `subset` keep bitwise-identical coordinates. Rotating a subset may break or form bonds; this slice does not check that.
4. US3 (tolerances in the test domain: every coordinate and origin `|x| <= 50` Å, mission R11): pairwise distances inside the rotated set preserved within `1e-12` Å; `rotate_rodrigues(a, k, θ)` and `rotate_quaternion(a, (cos(θ/2), sin(θ/2)·k))` agree within `1e-12` Å; `q` and `-q` agree within `1e-12` Å; a 90° turn about `+z` maps `(1, 0, 0)` to `(0, 1, 0)` within `1e-12` (pins handedness). Faults: zero, non-finite, `bool`, complex or wrong-shape axis or quaternion; a `bool`, non-finite or string angle; a bad origin → `INVALID_GEOMETRY_INPUT`.
5. US1: `measure_distance` returns `‖x_j - x_i‖` in Å. `i`, `j` (and `k`, `l` for the others) follow the index rule and must be distinct (`check_distinct`) → `INVALID_ATOM_INDEX`.
6. US1 (mission R2): `measure_angle` with `u = x_i - x_j`, `v = x_k - x_j`: if `‖u‖` or `‖v‖ < MIN_ARM_LENGTH = 1e-8` Å raise `DEGENERATE_GEOMETRY`; otherwise return `degrees(atan2(‖u × v‖, u · v))`. A collinear triple is **not** an error: `(0,0,0), (1,0,0), (2,0,0)` returns exactly `180.0`; `(2,0,0), (0,0,0), (1,0,0)` returns exactly `0.0`.
7. US1 (mission R2): `measure_dihedral` with `b1 = x_j - x_i`, `b2 = x_k - x_j`, `b3 = x_l - x_k`: raise `DEGENERATE_GEOMETRY` if any arm norm `< 1e-8` Å, or `‖b1 × b2‖ / (‖b1‖‖b2‖) < DIHEDRAL_MIN_SIN = 1e-3`, or `‖b2 × b3‖ / (‖b2‖‖b3‖) < 1e-3`. Otherwise `φ = degrees(atan2(‖b2‖ · (b1 · (b2 × b3)), (b1 × b2) · (b2 × b3)))`; an exact `-180.0` is returned as `+180.0`. Sign is IUPAC/Klyne-Prelog. The error message names the measured quantity (arm length or sine).
8. US1 pinned values (within `1e-12` unless stated): `i=(1,0,0), j=(0,0,0), k=(0,0,1), l=(0.5, √3/2, 1)` → `+60.0`; `l=(0.5, -√3/2, 1)` → `-60.0`; eclipsed `l=(1,0,1)` → `0.0`; planar zig-zag (trans) `l=(-1,0,1)` → `180.0` (and never `-180.0`); H2O built from a stated bond length and angle returns that angle within `1e-10`; a dihedral whose `i, j, k` are collinear raises `DEGENERATE_GEOMETRY`; a near-linear `i, j, k` (angle 179.99°, sine about 1.7e-4) raises; an angle of 179.9° (sine about 1.7e-3) returns a finite dihedral.
9. US8: every public function runs its arithmetic inside `numeric_guard()`; huge but finite inputs that overflow (for example `translate` by `(1e308, 0, 0)` on an atom at `1e308`) raise `INVALID_GEOMETRY_INPUT`, never `NON_FINITE_COORDINATE` or a warning. No input asset or array is mutated (tested by comparing before and after, and checking returned arrays are not views of inputs).
10. `MIN_ARM_LENGTH` and `DIHEDRAL_MIN_SIN` are module-level constants in `transforms.py`. `eta_chemkit.geom` exports the seven functions.

## 3. Implementation Plan (Task List)

- [x] Write `src/eta_chemkit/geom/transforms.py` with the seven functions and two constants, using `_checks` in the documented order.
- [x] Export the seven names from `src/eta_chemkit/geom/__init__.py`.
- [x] Add a transforms section to `tests/test_geom_transforms.py` covering mini-requirements 1-9, every coordinate within `|x| <= 50` Å.
- [x] Record the ledger nodes `geom` (Module, `--parent eta_chemkit`) and `transforms` (Atomic, `--parent geom`), with `transforms → asset, errors` and the `files` globs; run `hypergraph_updater.py`.
- [x] Run the oracle and the whole suite; write the proof.

## 4. The Negative Space (Constraints)

- **DO NOT** use `arccos` for the angle or dihedral, or treat a linear angle as an error.
- **DO NOT** use a degeneracy threshold other than the two constants, or put them anywhere but `transforms.py`.
- **DO NOT** mutate an input asset or array, or return a writable view of an asset's data.
- **DO NOT** add mass weighting, radians or bohr.
- **DO NOT** import element data or `covalent_radius`.
- **DO NOT** copy code from Eta-RxnCat or Eta-TSOpt without naming repository, path and commit in the commit message and module header.
- **DO NOT** add a dependency, touch `pyproject.toml` or `uv.lock`, edit `docs/handoff/`, or push.

## Proof contract

- [x] `uv run pytest tests/test_geom_transforms.py -q` exits 0 and `uv run pytest -q` exits 0; counts recorded.
- [x] Tests pin the ±60°, 0°, 180° dihedrals, the exact `180.0`/`0.0` linear angles, and H2O's angle.
- [x] Tests show the dihedral degeneracy at 179.99° raising and at 179.9° returning a value.
- [x] Tests show distance preservation, Rodrigues-quaternion agreement, `q`/`-q` agreement and the `+z` handedness pin, all within `1e-12` in the `|x| <= 50` Å domain.
- [x] Tests show every listed input fault raising its code, overflow raising `INVALID_GEOMETRY_INPUT`, and inputs unchanged.
- [x] `hyper_ledger.py show` lists `geom` and `transforms`.

## Source material

- `missions/release-0.2.0/SPEC.md` §5.1 R2, R10-R13; §5.4 conventions.
- `docs/handoff/v0.2.0.md` (signatures).
- `src/eta_chemkit/geom/_checks.py` (slice 01); `src/eta_chemkit/core/asset.py` (`ChemicalAsset`, `coords_array`, `model_copy`).

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- OPR.0.2.0.1 (codes and `_checks.py`).
