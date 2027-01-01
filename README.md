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
- a selectable, closed set of named bond rules for `infer_bonds`, so each caller keeps its own bond graphs: ChemKit's own, Eta-TSOpt's and Eta-RxnCat's RDKit-compatible one (v0.3.1);
- a pre-flight validator that reports physical and chemical faults before an engine run, a three-tier topology diff that tells a harmless relabelling from a real change, and an exact graph key, all in pure Python and numpy (v0.4.0).
- one frozen, JSONL-serialisable `CalculationRecord` for every engine run, and a runner contract that drives externally installed engines in an isolated scratch directory and process group with a hard timeout, failing closed: xTB geometry optimisation and PySCF single-point energies ship, MACE and UMA are deferred (v0.5.0).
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

### Pre-flight validation & topology diff (v0.4.0)
`eta_chemkit.validators` has seven public names, re-exported lazily from `eta_chemkit` (so
`import eta_chemkit` still loads neither `validators` nor `geom`): `preflight`, `ValidationReport`,
`PROFILES`, `diff_topology`, `TopologyDiffResult`, `TIERS` and `graph_key`. It is pure Python and
numpy, with no RDKit. The graph engine is written from McKay and Piperno 2014 only.

- **`preflight(asset, profile="organic", *, active_bonds=(), active_bond_range=(1.40, 2.60),
  bonds="infer", rule="cordero_scaled", scale=None)`** returns a `ValidationReport`. A chemistry
  fault is reported, never raised. Only a caller fault raises `ChemKitError`
  (`INVALID_VALIDATION_INPUT`, or `INVALID_ATOM_INDEX` for an `active_bonds` index outside the
  asset). `asset` may be a `ChemicalAsset` or a mapping of its fields; a mapping that fails the
  asset's own checks is the report's only error and Tier 2 does not run.
  - **Tier 1** (always run, `tiers_run == (1,)` or `(1, 2)`): `NUCLEAR_CLASH` (ERROR, a pair closer
    than 0.50 A, at most 50 payloads per code, then one `REPORT_TRUNCATED` INFO with the omitted
    count) and `CHARGE_MULTIPLICITY_MISMATCH` (ERROR, impossible electron count or parity).
  - **Tier 2** depends on `PROFILES = ("organic", "organometallic", "ts_guess")`:
    `VALENCE_EXCEEDED` (WARNING between the neutral and charged maximum, ERROR above the charged
    maximum for heavy atoms; a hydrogen, and a boron under `bonds="infer"`, is a WARNING only,
    and every valence finding is a WARNING under `ts_guess`),
    `METAL_IN_ORGANIC_PROFILE` (WARNING, `organic` with a metal), `COORDINATION_IMPLAUSIBLE`
    (WARNING, a metal with more than 12 haptic sites) and, for `ts_guess`,
    `ACTIVE_BOND_OUT_OF_RANGE` for an `active_bonds` pair outside `active_bond_range`.
  - **Bond source.** `bonds="infer"` builds the graph with `infer_bonds(rule=, scale=)` (`rule` is
    any key of `BOND_RULES`); `bonds="asset"` uses the asset's own bonds and raises
    `INVALID_VALIDATION_INPUT` when a multi-atom asset has none. `report.bond_source` names the
    source, or is `None` when Tier 2 did not run.
- **`diff_topology(before, after, *, bonds="infer", rule="cordero_scaled", scale=None,
  search_budget=1_000_000)`** returns a `TopologyDiffResult` whose `tier` is one of
  `TIERS = ("IDENTICAL_INDEXED", "EQUIVALENT_RELABELED", "CHEMICALLY_CHANGED")`, with severity
  INFO, WARNING and ERROR in that order.
  - `IDENTICAL_INDEXED`: the same element sequence, the same bond set (and, under
    `bonds="asset"`, equal orders), the same charge and multiplicity.
  - `EQUIVALENT_RELABELED`: the same molecule after a harmless relabelling; `permutation_map`
    (old to new) and `moved_atoms` say which atoms moved, and `moiety_note` names the site.
  - `CHEMICALLY_CHANGED`: a bond broken (`BOND_BROKEN`) or formed (`BOND_FORMED`), a bond order
    changed (`BOND_ORDER_CHANGED`, under `bonds="asset"`), a different composition
    (`COMPOSITION_CHANGED`, returned at once), a different charge or multiplicity
    (`CHARGE_STATE_CHANGED`), a different fragment count (`FRAGMENT_COUNT_CHANGED`), a
    non-isomorphic graph after an engine reorder (`TOPOLOGY_CHANGED`) or an inverted stereocentre
    (`STEREO_INVERTED`). The search stops at `search_budget` with `TOPOLOGY_SEARCH_LIMIT`, never a
    guessed tier.
  - **Reordering `after`.** For `EQUIVALENT_RELABELED`, `result.permutation` is the
    `IndexPermutation` of `permutation_map`; `result.permutation.apply(after)` lists `after`'s
    atoms in `before`'s numbering.
- **`graph_key(asset, *, bonds="infer", rule="cordero_scaled", scale=None, with_state=True,
  search_budget=1_000_000)`** returns `"ck1:"` plus 64 hex digits, equal for isomorphic bond graphs
  under any atom order (and, with `with_state`, the same charge and multiplicity). The canonical
  form is component-wise: the sorted sequence of the components' forms, so the key of a box of
  1,000 waters is fast. The key is of the graph the chosen source gives, so inferred bonds and
  supplied bonds can give different keys for one molecule. Any change to what is hashed bumps the
  `ck1` prefix.
- **Tuples, not lists.** `ValidationReport` and `TopologyDiffResult` hold sequences as tuples
  (`errors`, `warnings`, `broken_bonds`, `issues`, and so on), where the handoff sketched lists: the
  models are frozen values, so a caller compares and hashes them. `active_bonds` may be any
  sequence of integer pairs.

**Limits (v0.4.0).** Each of these is on purpose or known, and none is silent:
- **Index-anchored diff (RT-04, T-2).** `diff_topology` is index-anchored for heavy atoms. At equal
  element order only hydrogens and degree-1 atoms may move, so a reorder that moves heavy atoms is
  `CHEMICALLY_CHANGED` unless it is an automorphism of the indexed graph (a benzene ring rotation
  with the bonds remapped reads `IDENTICAL_INDEXED`). A renumbered benzene or C60 whose indexed
  bonds then differ, or a heavy-atom isomorphism such as semibullvalene's, is `CHEMICALLY_CHANGED`. Order-free
  identity is `graph_key`'s job. When the two element sequences differ by index (an engine reorder),
  any isomorphism is admissible.
- **Graph-only tiers, and the methyl reinterpretation (RT-06, T-1).** The tiers read the bond graph, not
  a rotor angle. The handoff's "methyl H-swap" is realised as one hydrogen exchanged between
  ethane's two methyls (`EQUIVALENT_RELABELED`); a pure 120-degree methyl rotation is
  `IDENTICAL_INDEXED`. This reading of the handoff is TJ's to confirm.
- **Stereo (`STEREO_INVERTED`).** Tetrahedral inversion is judged at a centre whose four
  neighbours give a signed volume of at least 0.2 both before and after; otherwise the centre is
  listed in `stereo_unjudged`. A centre whose image is flat (for example in a transition state) is
  not reported as inverted. A stereocentre that is itself one of a set of interchangeable atoms
  (an engine twin-assignment limit) can be missed. Only tetrahedral centres are judged.
- **H-transfer transition-state guesses** need a caller `active_bond_range` such as `(1.10, 2.60)`;
  the default `(1.40, 2.60)` flags an X...H contact near 1.25 A.
- **Inferred metal-ligand edges flicker.** A slipped Cp can drop one Fe-C edge under
  `bonds="infer"`, and the diff then reports `BOND_BROKEN`. Callers with organometallics should
  pass `bonds="asset"` with their own bonds. The inferred graph also joins two carbon atoms at
  1.77 A (a congested contact) that a chemist would not draw as bonded.
- **Keys of different sources differ.** `graph_key` of the inferred graph and of supplied bonds
  need not match (see above).
- **Valence table and nitro.** `VALENCE_EXCEEDED` uses ChemKit's own table, textbook valences, no
  dataset copied, for H, B, C, N, O, F, Si, P, S, Cl, Br and I only; other elements are not
  checked. Under `bonds="asset"`, draw a nitro group charge-separated (N+ and O-): N(=O)=O counts
  5 on nitrogen, which is an ERROR by design. Under `bonds="infer"` a boron count above its charged
  maximum, as in B2H6, is a WARNING that names possible multicentre bonding.
- **Not in v0.4.0: the van der Waals clash warning.** Slice 08 (`VDW_CLASH`, for a non-bonded
  contact closer than the sum of van der Waals radii) is deferred until TJ approves a radius
  source, so the handoff's van der Waals clause is unmet in this release. `VDW_CLASH` is a
  registered `ErrorCode` but is never emitted, and no van der Waals radius is shipped.
  `preflight` checks for nuclear clashes only.
- **Stereo is shipped:** `STEREO_INVERTED` is emitted by `diff_topology` (slice 07).

```python
from eta_chemkit import ChemicalAsset, diff_topology, graph_key, preflight

water = ChemicalAsset.from_symbols(
    ["O", "H", "H"],
    [[0.0, 0.0, 0.1173], [0.0, 0.7572, -0.4692], [0.0, -0.7572, -0.4692]],
)
report = preflight(water)                    # profile "organic"; never raises for chemistry
assert report.passed and report.tiers_run == (1, 2)

swapped = ChemicalAsset.from_symbols(        # the two hydrogens trade places
    ["O", "H", "H"],
    [[0.0, 0.0, 0.1173], [0.0, -0.7572, -0.4692], [0.0, 0.7572, -0.4692]],
)
result = diff_topology(water, swapped)       # same bond graph on the same indices
assert result.tier == "IDENTICAL_INDEXED"
assert graph_key(water) == graph_key(swapped)
```

### Calculation records & external runners (v0.5.0)
`eta_chemkit.logging` and `eta_chemkit.runners` are two new packages. Five names are re-exported
lazily from `eta_chemkit` (`CalculationRecord`, `append_jsonl`, `read_jsonl`, `XtbRunner`,
`PyscfRunner`), so `import eta_chemkit` still loads none of `runners`, `logging`, `validators` or
`geom`. `"logging"` and `"runners"` are not in `eta_chemkit.__all__`, so a star import never
shadows the standard library's `logging`; `eta_chemkit.logging` is ChemKit's package, not the
standard one. A star import now loads `runners`, `logging` and `validators`.

Every engine is a program or a Python environment that **you** installed. ChemKit ships no engine
code, no model code and no weights, adds no engine as a dependency, downloads nothing, and uses
the CPU only (no GPU, no `device` argument). POSIX only (Linux and macOS).

**What each runner ships.** The contract runs a task only when the engine's public documentation
gives a positive success signal for it (fail closed, below). Anything else raises
`INVALID_RUNNER_INPUT` and starts no process.

| Runner | Ships | Refuses, and why |
|---|---|---|
| `XtbRunner` | `opt` only | `energy`, `gradient`, `hess`: xtb's documentation gives no success signal for them |
| `PyscfRunner` | `energy` only (HF or DFT) | `gradient` and `hess`: the documentation gives no unit or return keys; `opt`: needs geomeTRIC, whose licence awaits TJ's decision |
| `MaceRunner`, `UmaRunner` | nothing: **deferred** | they wait on TJ's decision on ASE (Q-1); there is no such class in v0.5.0, so the handoff's MACE and UMA clause is unmet |

- **`XtbRunner(*, executable=None, gfn=2, opt_level="normal", **contract)`.** `opt` runs
  `xtb input.xyz --gfn <g> --chrg <charge> --uhf <multiplicity - 1> --opt <level>`. The levels are
  `crude sloppy loose normal tight verytight extreme`. It is `CONVERGED` only on xtb's documented
  `*** GEOMETRY OPTIMIZATION CONVERGED AFTER n ITERATIONS ***` line with no `NOT_CONVERGED` file;
  the documented `FAILED TO CONVERGE` line or that file is `MAX_STEPS`. xtb's `SCF_FAILED` is never
  produced, because no documented signal exists.
- **`PyscfRunner(*, python=None, method="HF", basis="def2-svp", xc=None, conv_tol=1e-9,
  max_cycle=100, grid_level=3, max_memory_mb=4000, **contract)`.** `energy` runs a fixed script
  (`run_pyscf.py.tmpl`, byte-identical for every job of one ChemKit version, its sha256 recorded)
  under `python -I`, and every caller value reaches it only through `job.json`. RHF or RKS for a
  singlet, UHF or UKS otherwise. `CONVERGED` needs PySCF's `converged` flag to be `True`; `False`
  is `SCF_FAILED`. The script passes `unit` and `max_memory` to `gto.M` as keywords, which follows
  PySCF's documented "pass all arguments to `build()`" and was not run against a real PySCF.
- **Contract arguments** (every runner): `timeout_s=3600.0`, `keep_scratch=False`,
  `scratch_root=None`, `threads=1`, `preflight="organic"` (`None` skips it),
  `preflight_active_bonds=()`, `diff_budget=1_000_000`. `run(asset, task, *, run_id=None)` returns
  a `CalculationRecord`. A caller fault raises `ChemKitError` (`INVALID_RUNNER_INPUT`); an
  interrupt or an exception raised while the engine runs propagates after the process group is
  killed and scratch is removed; every engine-side outcome is a record, never a silent fallback to
  another engine.
- **Where the engine is.** The argument, then the environment variable (`ETA_CHEMKIT_XTB`,
  `ETA_CHEMKIT_PYSCF_PYTHON`), then, for xtb only, `xtb` on `PATH`. The Python runners never search
  `PATH` and never use `sys.executable`. `settings["location_source"]` records `"argument"`,
  `"env"` or `"path"`. An empty argument or value is a caller fault. A missing engine is a
  `MISSING_OPTIONAL_BACKEND` record that names both ways to point ChemKit at it, and starts no
  process.
- **The statuses** are `CONVERGED`, `SCF_FAILED`, `MAX_STEPS`, `TIMEOUT`,
  `MISSING_OPTIONAL_BACKEND`, `RUNTIME_ERROR` and `PREFLIGHT_FAILED`. Five error codes are new
  (`MAX_STEPS`, `RUNTIME_ERROR`, `ENGINE_OUTPUT_UNPARSEABLE`, `INVALID_RUNNER_INPUT`,
  `INVALID_RECORD`; 52 in all). `PREFLIGHT_FAILED` carries pre-flight's own codes. A run with no
  positive success signal, or a missing or non-finite required value, is `RUNTIME_ERROR` with
  `ENGINE_OUTPUT_UNPARSEABLE`, never `CONVERGED`.
- **Pre-flight first.** `preflight` runs before anything starts; a failed report is a
  `PREFLIGHT_FAILED` record and no process (not even the version probe) is started.
- **Documented, not measured.** No engine was run to build v0.5.0 (every test uses fake
  executables), so each parser is written from the engine's public documentation and pinned to
  the documented markers. A real engine that prints something else gives `RUNTIME_ERROR`,
  `ENGINE_OUTPUT_UNPARSEABLE` or `MISSING_OPTIONAL_BACKEND`, not a wrong `CONVERGED`. A throwaway
  real-engine check is open with TJ (Q-3 B).
- **Known limit: a long xtb `opt`.** The stdout tail is read from the last 16 kB, and the
  success line can fall outside it on a long real run. That fails closed, so a long real
  optimisation may read as `RUNTIME_ERROR`. It needs the real-engine check.
- **Process control.** The engine runs in its own session; the whole process group is killed on a
  timeout, an interrupt, an exception and after a normal exit, and scratch is removed only after
  the group is gone (POSIX only; this is why the runner uses `Popen` and not `subprocess.run`).
  Probe time is outside `timeout_s`. The child sees `CUDA_VISIBLE_DEVICES=""`, the thread
  variables set to `threads`, and temporary-file variables pointing into scratch.
- **Engine caches are yours.** ChemKit does not manage any cache an engine keeps under your home.
  MACE and UMA are deferred, so no model-file rule ships; when they do, the model is a local file
  and ChemKit downloads nothing.
- **Optimisation and topology.** After an `opt` that produced a geometry, the record carries
  `output_asset` and `topology_diff`, computed outside `timeout_s` and `wall_time_s` with **inferred**
  bonds on both sides (an input's explicit bonds are ignored). A `TOPOLOGY_SEARCH_LIMIT` becomes a
  WARNING in `errors`, with no diff and the status unchanged.
- **Local paths in a record.** These fields can carry local paths: `executable_path` (verbatim, as
  provenance), `scratch_dir` (set only with `keep_scratch=True`), `stdout_tail` and `stderr_tail`
  (the scratch path is replaced by `<scratch>`, but the engine's own output is yours), and
  `input_asset.provenance`. ChemKit writes no environment-variable value into a record. A record
  embeds both assets and is a local log: read it before you share it. The engine's `stdout.txt`
  and `stderr.txt` in scratch are unbounded on disk.
- **The log.** `append_jsonl(record, path)` writes one `\n`-terminated line in one `write` under an
  advisory `flock`, with no `fsync`. `read_jsonl(path)` is strict: a malformed or empty line, a
  record whose `record_schema` is not `ck-record/1`, or a torn final line raises `INVALID_RECORD`
  naming the 1-based line. A later schema will be `ck-record/2`, and this reader refuses it.

```python
from eta_chemkit import ChemicalAsset, XtbRunner, append_jsonl, read_jsonl

water = ChemicalAsset.from_symbols(
    ["O", "H", "H"],
    [[0.0, 0.0, 0.1173], [0.0, 0.7572, -0.4692], [0.0, -0.7572, -0.4692]],
)
record = XtbRunner(executable="/path/to/xtb", timeout_s=600).run(water, "opt")
append_jsonl(record, "runs.jsonl")                  # one line per run
assert read_jsonl("runs.jsonl")[-1] == record
print(record.status)          # CONVERGED, MAX_STEPS, TIMEOUT, MISSING_OPTIONAL_BACKEND, ...
```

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

The 12 names of `eta_chemkit.core` (also in `eta_chemkit`) are `ChemicalAsset`, `Bond`, `IndexPermutation`, `FrozenMap`, `ChemKitError`,
`ErrorPayload`, `ErrorCode`, `ERROR_CODES`, `covalent_radius`, `read_xyz`, `read_xyz_trajectory` and `write_xyz`. `eta_chemkit` adds the seven `validators` names, the three `logging` names and the two runners, loaded on first access.

> **Note:** XYZ carries only symbols, coordinates, charge, multiplicity and the `title`. Bonds,
> `atom_map_ids` and other provenance are not written to XYZ. `ChemicalAsset.model_dump_json()`
> and `ChemicalAsset.model_validate_json()` are the lossless form.

> **Note:** A malformed XYZ file raises `ChemKitError`. Its message starts with `line <N>: `, and
> an atom-row fault also names the 0-based atom index in `payload.offending_atom_indices`.

## Directory Structure

- `src/eta_chemkit/` - the package: `core/` holds the structure, permutation, element, error and XYZ modules; `geom/` holds the rigid-geometry functions (v0.2.0) and the Z-matrix and ring-scan modules (v0.3.0); `validators/` holds the pre-flight validator, the graph engine, `graph_key` and the topology diff (v0.4.0); `logging/` holds `CalculationRecord` and its JSONL log, and `runners/` the runner contract and the xtb and PySCF runners (v0.5.0).
- `tests/` - the acceptance suite and the licence-gate test.
- `tools/` - `licence_gate.py`, the exact licence check over the locked and installed environment, and `build_scan_fixtures.py`, which writes scan fixture candidates for review (v0.3.0).
- `docs/` - the roadmap and the living master plan.
- `missions/` and `spec/` - the HACF mission, slice and architecture records.

## Status

Pre-1.0: the public API may change between minor versions.

v0.1.0 is tested on Linux with Python 3.12.16, in the locked environment and in a lowest-direct
environment. Python 3.13 and macOS have not been run. v0.2.0 adds `eta_chemkit.geom`,
covalent radii and bond inference. v0.3.0 adds the Z-matrix round trip, the ring-scan builders and
scans, and the fewest-cut selector. v0.3.1 adds the selectable bond rules. v0.4.0 adds the pre-flight validator, the three-tier topology diff and `graph_key`; its limits are listed above and in `CHANGELOG.md`. v0.5.0 adds calculation records and the runner contract with xtb (`opt`) and PySCF (`energy`); MACE and UMA are deferred, and no engine has been run against it. Not yet
included: `SystemState`, element masses, van der Waals radii (and so the van der Waals clash warning), and the extended XYZ and trajectory
writers.

## Roadmap

The plan is kept in [docs/ROADMAP.md](docs/ROADMAP.md).

### Built
- v0.1.0: Core Foundation & Data Schema
- v0.2.0: Rigid Geometry & Conserved-Core Overlay
  - Cordero B. et al., *Dalton Trans.* **2008**, 2832–2838, [doi:10.1039/b801115j](https://doi.org/10.1039/b801115j)
- v0.3.0: Z-Matrix & Ring/Macrocycle Scan Engine
- v0.3.1: Selectable Bond Rule for `infer_bonds`
- v0.4.0: Validation & Three-Tier Topology Diff (without the van der Waals clash warning, deferred)
- v0.5.0: Calculation Logging & External Runner Contract (xtb `opt` and PySCF `energy`; MACE and UMA deferred)

### Planned
- v0.6.0: Optional Standalone Adapters
- v0.7.0: Deterministic CLI & Agent CodeMode Skill
- v0.9.0: Verification Harness & Ecosystem Integration Plan
- v0.9.1: Eta-RxnCat Audit & Migration
- v0.9.2: Eta-TSOpt Audit & Migration
- v1.0.0: Production Release

## References

- Cordero B. et al., *Dalton Trans.* **2008**, 2832–2838, [doi:10.1039/b801115j](https://doi.org/10.1039/b801115j). Covalent radii, Table 2.
- Pyykkö P., Atsumi M., *Chem. Eur. J.* **2009**, *15*, 186–197, [doi:10.1002/chem.200800987](https://doi.org/10.1002/chem.200800987). Single-bond covalent radii, as transcribed in Eta-TSOpt.
- McKay B. D., Piperno A., *J. Symb. Comput.* **2014**, *60*, 94–112, [doi:10.1016/j.jsc.2013.09.003](https://doi.org/10.1016/j.jsc.2013.09.003). The graph-isomorphism algorithm behind `graph_key` and `diff_topology`, implemented from the paper only.
- No van der Waals source is cited: v0.4.0 ships no van der Waals radius.

## Licence

MIT. See `LICENSE`. The core dependencies are limited to permissive licences, and
`tools/licence_gate.py` checks the locked and installed environment against that rule.
The numpy floor is `>=2.4.1`: earlier numpy releases declare only an ambiguous licence
classifier, which the gate does not accept.
