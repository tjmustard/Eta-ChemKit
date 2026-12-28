# Changelog

All notable changes to this project are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

## [Unreleased]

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
