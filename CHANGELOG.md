# Changelog

All notable changes to this project are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

## [Unreleased]

## [0.3.1] - 2027-01-01

### Added
- **Selectable bond rules.** `BondRule` and `BOND_RULES` in `eta_chemkit.geom`, and
  `infer_bonds(asset, scale=None, *, rule="cordero_scaled")`. The closed set is `cordero_scaled`
  (the default, bit for bit v0.3.0), `pyykko_scaled` (Eta-TSOpt's `covalent_graph` rule) and
  `rdkit_connectivity` (Eta-RxnCat's `perceive_bonds` graph, in pure numpy). An unknown rule, a
  non-string rule, or a `scale` with `rdkit_connectivity` raises `INVALID_GEOMETRY_INPUT`; an
  element with no radius in the rule's source raises `MISSING_ELEMENT_DATA` before any distance.
- **`covalent_radius(element, *, source=, variant=)`.** `source` is `"cordero2008"` (default) or
  `"pyykko2009"`; `variant="l.s."` selects the Cordero low-spin rows for Mn, Fe and Co.
- **The Pyykko column** (Z 1-118), as transcribed in Eta-TSOpt (MIT, TJ's own code, commit
  `56a8b81`), and the **Cordero low-spin rows** for Mn, Fe and Co.

### Changed
- `infer_bonds(a, None)` now means the rule's own factor (1.20 for `cordero_scaled`, so v0.3.0
  results are unchanged).

### Notes
- **`rdkit_connectivity` differs from RDKit in two named radii.** ChemKit keeps the Cordero 2008
  Table 2 values for vanadium (1.53 A, RDKit 2026.9.2 holds 1.52) and radium (2.21 A, RDKit holds
  2.20). A pair with V or Ra within about 0.01 A of the limit can differ. Every other element of
  Z 1-96 has an equal float32 radius.
- **`rdkit_connectivity` covers Z 1-96.** Z 97-118 raise `MISSING_ELEMENT_DATA`; RDKit silently uses
  1.9 A there and ChemKit does not reproduce that fallback.
- **Platform.** The equivalence with RDKit is measured on Linux x86-64, where RDKit's manylinux wheel
  does not contract floating-point operations. On other platforms (arm64 macOS builds may contract
  `a*b+c`) RDKit itself can differ by an ulp on a boundary pair; ChemKit matches the Linux x86-64
  behaviour.
- **RDKit is a test-only check environment, never a dependency.** It is pinned in
  `tools/rdkit_check/requirements.txt`, built outside every repository, and runs
  `tests/rdkit_check` live against ChemKit (zero edge differences on the builder structures, the
  seeded and boundary sets, the Eta-TSOpt allow-list and a two-structure Eta-RxnCat allow-list).
  The default suite skips that module. `pyproject.toml` and `uv.lock` dependencies are unchanged.
- Follow-ups from v0.3.0: the top-level `covalent_radius` export is documented (M2), the README
  name lists match `__all__` (L5), and `__version__` is tested against the installed metadata (M9).

### Known limitations
- The Eta-RxnCat allow-list holds two six-atom S_N2 structures; the structures of RxnCat's larger
  cases descend from a paper's supporting information and are excluded by the lineage rule, so
  RxnCat-side equivalence on real catalyst structures is still RxnCat's to prove.

### Data licence
`python3 .agents/scripts/hyper_data.py release-lines` prints no line for this release. The one data
file, `src/eta_chemkit/core/data/element_data.csv`, gained the Pyykko column and the Cordero
low-spin rows; it remains the project's own data (`SOURCES.yml` verdict `own`, facts with citation:
Cordero 2008, doi 10.1039/b801115j, and Pyykko and Atsumi 2009, doi 10.1002/chem.200800987, as
transcribed in Eta-TSOpt at `56a8b81`). No Eta-TSOpt or Eta-RxnCat structure is committed.

## [0.3.0] - 2026-12-31

### Added
- **`eta_chemkit.geom.zmatrix`**: `ZMatrixRow`, `xyz_to_zmatrix` and `zmatrix_to_xyz`, a
  Z-matrix round trip with a collinearity guard.
- **`eta_chemkit.geom.ring_scan`**: ring-aware scans. `build_focused_zmatrix` and
  `build_double_ended_zmatrix` build Z-matrices whose `cut_bonds` list every ring bond no row
  holds, never a protected bond (non-bonded focus or centre atoms count as joined), and `scan_bond`,
  `scan_angle` and `scan_dihedral` return one `ScanFrame` per target with the ring closures,
  `cut_bonds` and warnings of each frame.
- **`select_ring_cut_bond`**: picks the ring bond to cut so a motion is free of the ring, never a
  protected bond, with the fewest cuts.
- **Six error codes**: `INVALID_ZMATRIX`, `NO_CUTTABLE_BOND`, `INVALID_SCAN_DEFINITION`, and the warning codes
  `RING_CLOSURE_STRAIN`, `CUT_BOND_FALLBACK` and `ISOLATED_ATOM`.
- **`tools/build_scan_fixtures.py`**: a generator that writes the test builders' geometries and
  allow-listed structures from TJ's MIT project Eta-TSOpt (read only by `git show` at commit
  `56a8b81`, with a provenance sidecar) as candidates for the person to promote.

### Changed
- `numeric_guard` no longer traps underflow.
- Arm lengths and `measure_distance` use scaled norms, so a 1e-160 arm raises
  `DEGENERATE_GEOMETRY` instead of `INVALID_GEOMETRY_INPUT`.

### Notes
- The fixture files written by the generator await TJ's promotion into `tests/fixtures/scan/`;
  the release does not wait for it, and the promoted-file test skips until then.

### Known limitations
- The fewest-cut search (`select_ring_cut_bond`, R19) is slow on very large single ring blocks:
  about 10 s on a 5000-atom ring, against about 0.05 s before R19. It is likely quadratic in the
  size of one ring block. Real molecules are unaffected, and long chains are unchanged.
- The Eta-TSOpt-derived scan candidates carry no protected (partial TS) bonds. The protected-bond
  behaviour is tested only on synthetic cases.
- The scan candidates wait in `tests/candidate_outputs/` for TJ's promotion.

### Data licence
`python3 .agents/scripts/hyper_data.py release-lines` prints no line for this release. No data file
was added or changed in v0.3.0. The scan candidates are not shipped, and their Eta-TSOpt provenance
is in the Added section above.

## [0.2.0] - 2026-12-30

### Added
- **`eta_chemkit.geom`**: rigid-body geometry on `ChemicalAsset`. Transforms: `centroid`,
  `translate`, `rotate_rodrigues`, `rotate_quaternion`. Measures: `measure_distance`,
  `measure_angle`, `measure_dihedral`. Alignment: `kabsch_align` (proper rotation, with a
  degeneracy flag) and `AlignmentResult`. Core overlay: `map_conserved_core` and
  `MappingResult`. Bonds: `infer_bonds`, which bonds every pair with
  `d <= scale * (r_i + r_j)` (default `scale=1.20`) in blocks of 256 rows, as order-1.0 bonds.
  `eta_chemkit.geom` is not imported by `import eta_chemkit`.
- **`covalent_radius`**: the Cordero 2008 covalent radius in angstrom of an element, read lazily
  from the packaged `eta_chemkit/core/data/element_data.csv` (Z 1-96; carbon is sp3, and Mn, Fe
  and Co are high spin).
- **Error codes**: `INVALID_ATOM_INDEX`, `INVALID_GEOMETRY_INPUT`, `DEGENERATE_GEOMETRY`,
  `MISSING_ELEMENT_DATA`, `CORE_MISMATCH` and `INVALID_ELEMENT_DATA`.

### Fixed
- **C-1**: `normalise_symbol` bounds a run of digits before converting it, so an enormous
  digit string raises `INVALID_ELEMENT` instead of reaching `int()`. What `read_xyz` accepts
  is unchanged.

### Data
- Covalent radii for Z 1-96 typed from Table 2 of Cordero et al., *Dalton Trans.* 2008,
  2832-2838, doi 10.1039/b801115j; facts, with citation. Each row of the data file cites the
  paper and table; no text, layout or other column of the paper is copied. Registered in
  `SOURCES.yml`.

### Data licence
`python3 .agents/scripts/hyper_data.py release-lines` prints no line for this release. Its one
data entry, `src/eta_chemkit/core/data/element_data.csv`, is the project's own data (verdict
`own`) and has no `cases` key, so the release-lines printer has nothing to print for it. The
covalent-radius citation above is its provenance.

## [0.1.0] - 2026-12-28

### Added
- **`eta_chemkit` package**: MIT-licensed, hatchling-built, with `pydantic>=2.6` and
  `numpy>=2.4.1` as its only runtime dependencies, and `requires-python >=3.12`.
- **`ChemicalAsset`**: an immutable structure (symbols, atomic numbers, coordinates, charge,
  multiplicity, bonds, atom map ids, provenance). Invalid structures raise `ChemKitError`
  through every validating path, including `model_copy(update=...)`.
- **`Bond`** and **`FrozenMap`**: a bond with canonical `(i, j)` order, and a read-only mapping
  that pickles, deep-copies and hashes.
- **`IndexPermutation`**: a bijective atom reordering with `from_mapping`,
  `from_front_focus`, `apply` and `invert`, where `invert(apply(x)) == x`.
- **`read_xyz`, `read_xyz_trajectory`, `write_xyz`**: strict XYZ reading with the line number
  in every error message, and deterministic XYZ writing that always reads back.
- **`ChemKitError`**, **`ErrorPayload`** and **`ErrorCode`**: one structured, picklable error
  with a registered machine-readable code.
- **Licence gate** (`tools/licence_gate.py`): checks the locked and installed environment
  against the permitted licence list. It is adapted from Eta-RxnCat, with attribution in the
  file header.
- `README.md` with install, usage, licence and status.

### Data licence
