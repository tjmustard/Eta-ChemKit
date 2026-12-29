<div align="center">
    <img src="assets/brand/icon-256.webp" alt="Eta-ChemKit icon" width="128"/>
    <h1>Eta-ChemKit</h1>
    <h3><em>A validated, immutable chemical structure model and its exchange formats</em></h3>
</div>

<p align="center">
    <img src="assets/brand/banner-1280x720.webp" alt="Eta-ChemKit banner" width="640"/>
</p>

<!-- hacf:pitch -->
<p align="center">
    <strong>Eta-ChemKit (`eta_chemkit`) is a small Python toolkit for one shared molecular structure. It covers the immutable structure model, atom reordering with exact undo, and strict XYZ input and output:</strong>
</p>

- an immutable, validated structure, a reversible atom reordering and strict XYZ I/O, with one structured error taxonomy (v0.1.0).
<!-- /hacf:pitch -->

---

## What is Eta-ChemKit?

Eta-ChemKit gives the Eta chemistry projects one validated representation of a molecular structure.
A structure that is internally inconsistent cannot be constructed. Reordering atoms is reversible,
and every failure carries a machine-readable error code.

## Features

### Core Foundation & Data Schema (v0.1.0)
- **`ChemicalAsset`**: an immutable structure with symbols, atomic numbers, coordinates, charge,
  multiplicity, bonds, atom map ids and provenance. Invalid input raises `ChemKitError`.
- **`IndexPermutation`**: a bijective atom reordering with `from_front_focus`, `apply` and
  `invert`, where `invert(apply(x)) == x`.
- **XYZ I/O**: `read_xyz`, `read_xyz_trajectory` and `write_xyz`. Reading is strict and reports
  line numbers. Writing is deterministic.
- **`ChemKitError`**: one picklable error with a registered `error_code`.

## Get Started

### 1. Prerequisites

- **Python 3.12 or newer** and the [uv](https://docs.astral.sh/uv/) package manager.

### 2. Install

```sh
uv sync
```

## Use

```python
from eta_chemkit import ChemicalAsset, IndexPermutation, read_xyz, write_xyz

water = ChemicalAsset.from_symbols(
    ["O", "H", "H"],
    [[0.0, 0.0, 0.1173], [0.0, 0.7572, -0.4692], [0.0, -0.7572, -0.4692]],
    provenance={"title": "water"},
)
text = write_xyz(water)          # deterministic XYZ text
assert read_xyz(text) == water   # always reads back

perm = IndexPermutation.from_front_focus(3, [2])   # focus atom 2 moves to position 0
moved = perm.apply(water)
assert perm.invert(moved) == water
```

The public names are `ChemicalAsset`, `Bond`, `IndexPermutation`, `FrozenMap`, `ChemKitError`,
`ErrorPayload`, `ErrorCode`, `ERROR_CODES`, `read_xyz`, `read_xyz_trajectory` and `write_xyz`.

> **Note:** XYZ carries only symbols, coordinates, charge, multiplicity and the `title`. Bonds,
> `atom_map_ids` and other provenance are not written to XYZ. `ChemicalAsset.model_dump_json()`
> and `ChemicalAsset.model_validate_json()` are the lossless form.

> **Note:** A malformed XYZ file raises `ChemKitError`. Its message starts with `line <N>: `, and
> an atom-row fault also names the 0-based atom index in `payload.offending_atom_indices`.

## Directory Structure

- `src/eta_chemkit/` - the package: `core/` holds the structure, permutation, element, error and XYZ modules.
- `tests/` - the acceptance suite and the licence-gate test.
- `tools/` - `licence_gate.py`, the exact licence check over the locked and installed environment.
- `docs/` - the roadmap and the living master plan.
- `missions/` and `spec/` - the HACF mission, slice and architecture records.

## Status

Pre-1.0: the public API may change between minor versions.

v0.1.0 is tested on Linux with Python 3.12.16, in the locked environment and in a lowest-direct
environment. Python 3.13 and macOS have not been run. Not yet included: `SystemState`, element
masses and radii, bond inference, and the extended XYZ and trajectory writers.

## Roadmap

The plan is kept in [docs/ROADMAP.md](docs/ROADMAP.md).

### Built
- v0.1.0: Core Foundation & Data Schema

### Planned
- v0.2.0: Rigid Geometry & Conserved-Core Overlay
- v0.3.0: Z-Matrix & Ring/Macrocycle Scan Engine
- v0.4.0: Validation & Three-Tier Topology Diff
- v0.5.0: Calculation Logging & External Runner Contract
- v0.6.0: Optional Standalone Adapters
- v0.7.0: Deterministic CLI & Agent CodeMode Skill
- v0.9.0: Verification Harness & Ecosystem Integration Plan
- v0.9.1: Eta-RxnCat Audit & Migration
- v0.9.2: Eta-TSOpt Audit & Migration
- v1.0.0: Production Release

## Licence

MIT. See `LICENSE`. The core dependencies are limited to permissive licences, and
`tools/licence_gate.py` checks the locked and installed environment against that rule.
The numpy floor is `>=2.4.1`: earlier numpy releases declare only an ambiguous licence
classifier, which the gate does not accept.
