# Changelog

All notable changes to this project are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

## [Unreleased]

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
