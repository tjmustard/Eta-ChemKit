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

- an immutable, validated structure, a reversible atom reordering and strict XYZ I/O, with one structured error taxonomy (v0.1.0);
- rigid-body geometry on a structure: transforms, measures, Kabsch alignment, a conserved-core overlay, bond inference and covalent radii (v0.2.0);
- Z-matrix round trips and ring-aware bond, angle and dihedral scans, with ring-closure reports, a fewest-cut selector and six structured error codes (v0.3.0);
- a selectable, closed set of named bond rules for `infer_bonds`, so each caller keeps its own bond graphs: ChemKit's own, Eta-TSOpt's and Eta-RxnCat's RDKit-compatible one (v0.3.1).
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

### Rigid Geometry (v0.2.0)
- **`eta_chemkit.geom`**: rigid-body operations on a `ChemicalAsset`. Transforms are `centroid`,
  `translate`, `rotate_rodrigues` and `rotate_quaternion`. Measures are `measure_distance`,
  `measure_angle` and `measure_dihedral`.
- **Alignment**: `kabsch_align` returns the proper rotation that best overlays two point sets,
  with a degeneracy flag for near-collinear or reflection-degenerate sets (`AlignmentResult`).
- **Conserved core**: `map_conserved_core` maps the atoms two structures share (`MappingResult`).
- **Bonds**: `infer_bonds` bonds every pair with `d <= scale * (r_i + r_j)` (default
  `scale=1.20`) and returns order-1.0 bonds. `infer_bonds(a, rule=...)` takes a named rule;
  `rule="rdkit_connectivity"` reproduces RDKit's `DetermineConnectivity` graph in pure numpy for
  Z 1-96 on Linux x86-64, except V and Ra: ChemKit keeps Cordero 2008's 1.53 and 2.21 where RDKit
  holds 1.52 and 2.20, so a pair with V or Ra within about 0.01 A of the limit can differ.
- **`covalent_radius(element, *, source=, variant=)`**: the covalent radius, in angstrom. The
  default `source="cordero2008"` is the Cordero 2008 column for Z 1-96; `source="pyykko2009"` is
  the Pyykko and Atsumi 2009 column for Z 1-118, as transcribed in Eta-TSOpt; `variant="l.s."`
  selects the Cordero low-spin rows for Mn, Fe and Co. The data is packaged with the library and
  loaded on first use. `covalent_radius` is importable from `eta_chemkit` and from `eta_chemkit.core`.

`eta_chemkit.geom` is a separate import: `import eta_chemkit` does not load it.

```python
from eta_chemkit import ChemicalAsset, covalent_radius
from eta_chemkit.geom import infer_bonds, measure_distance

fragment = ChemicalAsset.from_symbols(
    ["C", "C", "H"],
    [[0.0, 0.0, 0.0], [1.34, 0.0, 0.0], [-0.55, 0.93, 0.0]],
)
print(measure_distance(fragment, 0, 1))   # 1.34
print(covalent_radius("C"))               # the Cordero 2008 value for carbon
bonds = infer_bonds(fragment)             # bonds from the covalent radii
```

### Z-Matrix & Ring Scans (v0.3.0)
- **Z-matrix round trip**: `xyz_to_zmatrix` returns one `ZMatrixRow` per atom, in the order you
  give. `zmatrix_to_xyz` places the rows back in Cartesian coordinates.
- **Builders**: `build_focused_zmatrix` (rooted at a focus atom) and `build_double_ended_zmatrix`
  (rooted at center atoms) return a `ScanZMatrix`: its rows, the permutation to the work
  numbering, and the ring bonds the builder opened (`cut_bonds`). A protected bond is never
  opened.
- **Scans**: `scan_bond`, `scan_angle` and `scan_dihedral` take atom indices and a list of
  targets, and return one `ScanFrame` per target. Each frame carries the structure in the input
  numbering, the cut bonds that separate the two sides, a `RingClosure` for each of them (its
  length and its change in length) and the warnings for that frame. `mode="double"` (the default)
  moves both sides of the motion; `mode="single"` moves only the second side.
- **Fewest cuts**: `select_ring_cut_bond` picks the ring bond to cut, with the fewest cuts that
  free the motion, and never a protected bond. The seam is not relaxed: a cut bond is stretched
  or compressed as the rigid motion dictates, and the strain is reported in the frame, never
  repaired.
- **Errors and warnings**: `INVALID_ZMATRIX`, `NO_CUTTABLE_BOND` and `INVALID_SCAN_DEFINITION` are
  raised as `ChemKitError`. `RING_CLOSURE_STRAIN`, `CUT_BOND_FALLBACK` and `ISOLATED_ATOM` are
  returned in `ScanFrame.warnings` and never raised.

### Bond rules (v0.3.1)
`infer_bonds(asset, scale=None, *, rule="cordero_scaled")` takes a rule from the closed set
`eta_chemkit.geom.BOND_RULES` (each a `BondRule`). An unknown rule, or a `scale` with
`rdkit_connectivity`, raises `INVALID_GEOMETRY_INPUT`; an element with no radius in the rule's
source raises `MISSING_ELEMENT_DATA` before any distance is computed. Every rule returns order-1.0
bonds with `i < j`, sorted, and ignores `asset.bonds`. `scale=None` means the rule's own factor.

| Rule | Matches | Radii | Bond when | Z |
|---|---|---|---|---|
| `cordero_scaled` (default) | ChemKit v0.3.0, bit for bit | Cordero 2008 | `d <= 1.20 * (r_i + r_j)` | 1-96 |
| `pyykko_scaled` | Eta-TSOpt `covalent_graph` | Pyykko and Atsumi 2009, as transcribed in Eta-TSOpt | `d <= 1.30 * (r_i + r_j)` | 1-118 |
| `rdkit_connectivity` | Eta-RxnCat `perceive_bonds`, i.e. RDKit's `DetermineConnectivity` | Cordero 2008, low-spin rows for Mn, Fe, Co | `d <= r_i + r_j + 0.45`, with RDKit's floor (0.40 A), cap (5.45 A) and hydrogen passes | 1-96 |

Citations: Cordero B. et al., *Dalton Trans.* **2008**, 2832-2838,
[doi:10.1039/b801115j](https://doi.org/10.1039/b801115j); Pyykko P., Atsumi M., *Chem. Eur. J.*
**2009**, *15*, 186-197, [doi:10.1002/chem.200800987](https://doi.org/10.1002/chem.200800987);
RDKit, release 2026.09.2 (BSD-3-Clause), whose behaviour `rdkit_connectivity` reproduces without
using or copying its code.

Where `rdkit_connectivity` differs from RDKit:
- **Z 97-118** raise `MISSING_ELEMENT_DATA`. RDKit silently uses 1.9 A for them; ChemKit does not
  reproduce a silent fallback.
- **V and Ra.** ChemKit keeps Cordero 2008 Table 2 (V 1.53 A, Ra 2.21 A); RDKit 2026.9.2 holds 1.52
  and 2.20. A pair with V or Ra within about 0.01 A of the limit can differ. Every other element of
  Z 1-96 has an equal float32 radius.
- **Platform.** The equivalence is measured on Linux x86-64, where RDKit's wheel does not contract
  floating-point operations. On other platforms (arm64 macOS builds may contract `a*b+c`) RDKit
  itself can differ by an ulp on a boundary pair; ChemKit matches the Linux x86-64 behaviour.

RDKit is a test-only check environment (`tools/rdkit_check/requirements.txt`, built outside the
repository and never installed into the project environment), not a dependency of ChemKit.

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

The public names (the same 12 in `eta_chemkit` and `eta_chemkit.core`) are `ChemicalAsset`, `Bond`, `IndexPermutation`, `FrozenMap`, `ChemKitError`,
`ErrorPayload`, `ErrorCode`, `ERROR_CODES`, `covalent_radius`, `read_xyz`, `read_xyz_trajectory` and `write_xyz`.

> **Note:** XYZ carries only symbols, coordinates, charge, multiplicity and the `title`. Bonds,
> `atom_map_ids` and other provenance are not written to XYZ. `ChemicalAsset.model_dump_json()`
> and `ChemicalAsset.model_validate_json()` are the lossless form.

> **Note:** A malformed XYZ file raises `ChemKitError`. Its message starts with `line <N>: `, and
> an atom-row fault also names the 0-based atom index in `payload.offending_atom_indices`.

## Directory Structure

- `src/eta_chemkit/` - the package: `core/` holds the structure, permutation, element, error and XYZ modules; `geom/` holds the rigid-geometry functions (v0.2.0) and the Z-matrix and ring-scan modules (v0.3.0).
- `tests/` - the acceptance suite and the licence-gate test.
- `tools/` - `licence_gate.py`, the exact licence check over the locked and installed environment, and `build_scan_fixtures.py`, which writes scan fixture candidates for review (v0.3.0).
- `docs/` - the roadmap and the living master plan.
- `missions/` and `spec/` - the HACF mission, slice and architecture records.

## Status

Pre-1.0: the public API may change between minor versions.

v0.1.0 is tested on Linux with Python 3.12.16, in the locked environment and in a lowest-direct
environment. Python 3.13 and macOS have not been run. v0.2.0 adds `eta_chemkit.geom`,
covalent radii and bond inference. v0.3.0 adds the Z-matrix round trip, the ring-scan builders and
scans, and the fewest-cut selector. v0.3.1 adds the selectable bond rules. Its known limitations are listed in `CHANGELOG.md`. Not yet
included: `SystemState`, element masses, van der Waals radii, and the extended XYZ and trajectory
writers.

## Roadmap

The plan is kept in [docs/ROADMAP.md](docs/ROADMAP.md).

### Built
- v0.1.0: Core Foundation & Data Schema
- v0.2.0: Rigid Geometry & Conserved-Core Overlay
  - Cordero B. et al., *Dalton Trans.* **2008**, 2832–2838, [doi:10.1039/b801115j](https://doi.org/10.1039/b801115j)
- v0.3.0: Z-Matrix & Ring/Macrocycle Scan Engine
- v0.3.1: Selectable Bond Rule for `infer_bonds`

### Planned
- v0.4.0: Validation & Three-Tier Topology Diff
- v0.5.0: Calculation Logging & External Runner Contract
- v0.6.0: Optional Standalone Adapters
- v0.7.0: Deterministic CLI & Agent CodeMode Skill
- v0.9.0: Verification Harness & Ecosystem Integration Plan
- v0.9.1: Eta-RxnCat Audit & Migration
- v0.9.2: Eta-TSOpt Audit & Migration
- v1.0.0: Production Release

## References

- Cordero B. et al., *Dalton Trans.* **2008**, 2832–2838, [doi:10.1039/b801115j](https://doi.org/10.1039/b801115j). Covalent radii, Table 2.
- Pyykkö P., Atsumi M., *Chem. Eur. J.* **2009**, *15*, 186–197, [doi:10.1002/chem.200800987](https://doi.org/10.1002/chem.200800987). Single-bond covalent radii, as transcribed in Eta-TSOpt.

## Licence

MIT. See `LICENSE`. The core dependencies are limited to permissive licences, and
`tools/licence_gate.py` checks the locked and installed environment against that rule.
The numpy floor is `>=2.4.1`: earlier numpy releases declare only an ambiguous licence
classifier, which the gate does not accept.
