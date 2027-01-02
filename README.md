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
- a pre-flight validator that reports physical and chemical faults before an engine run, a three-tier topology diff that tells a harmless relabelling from a real change, and an exact graph key, all in pure Python and numpy (v0.4.0);
- one frozen, JSONL-serialisable `CalculationRecord` for every engine run, and a runner contract that drives externally installed engines in an isolated scratch directory and process group with a hard timeout, failing closed: xTB geometry optimisation and PySCF single-point energies ship, MACE and UMA are deferred (v0.5.0);
- optional RDKit adapters between a SMILES string or an RDKit molecule and the structure, with a seeded, recorded 3D embedding, per-atom formal charges and the `ck-record/2` schema that carries them; the OIN-SMILES adapter is deferred (v0.6.0);
- `eta-chem`, a deterministic command line over the same API (`validate`, `diff`, `align`, `scan dihedral`, `zmat convert`, `run`) whose `--json` output parses as ChemKit models and whose exit status names the model, and an agent skill with a generated API reference (v0.7.0);
- a `bool` in a calculation record's `settings` is written and read back as a `bool` on every supported Pydantic, not as a float (v0.7.1).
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

### Optional adapters (v0.6.0)
`eta_chemkit.adapters` is a new package with three functions that connect a `ChemicalAsset` to
RDKit: `from_smiles`, `from_rdkit_mol` and `to_rdkit_mol`. They are **not** re-exported from
`eta_chemkit`; import them from the subpackage:

```python
from eta_chemkit.adapters import from_smiles, from_rdkit_mol, to_rdkit_mol

ethanol = from_smiles("CCO")                      # explicit hydrogens, 3D (ETKDGv3, seed 61453, one thread)
mol = to_rdkit_mol(ethanol)                       # an rdkit.Chem.Mol with one conformer
assert from_rdkit_mol(mol).symbols == ethanol.symbols
```

`import eta_chemkit` and `import eta_chemkit.adapters` import no RDKit. Each function imports it
when called.

**RDKit comes from your environment.** ChemKit does not depend on RDKit and installs none:
`pip install eta-chemkit[rdkit]` installs nothing extra (the `rdkit` extra is empty, and so is
`oin`). Install RDKit yourself. Without it each function raises `MISSING_OPTIONAL_BACKEND`. Any
other failure of the import (for example a broken install) raises the same code, with the exception
type named and no path in the message. The backend is whatever `import rdkit` resolves to in your
environment. Tested with RDKit 2026.09.2 on Linux x86-64 (CPython 3.12); macOS is not measured.
RDKit's documented API is the only thing the adapter uses, and there is no version floor:
`provenance["rdkit_version"]` records the version that built each asset.

Only `ChemKitError` escapes. The four new codes are `INVALID_ADAPTER_INPUT` (a wrong argument type
or value), `INVALID_SMILES`, `EMBED_FAILED` and `UNSUPPORTED_STRUCTURE`. They are in
`PREFLIGHT_FAILED`'s allowed set (it is every code except the runner codes), which is harmless.
None of the functions changes the molecule or asset you give it.

**`from_smiles(smiles, embed_3d=True, *, seed=61453)`**
- Hydrogens become explicit atoms. Dummy atoms, isotope labels, a reaction SMILES (any `>`, so a
  dative `->` bond is refused too), an empty string and a string over 100,000 characters are refused.
  Error messages quote the first 200 characters and the length; provenance keeps the whole string.
- With `embed_3d=True` it embeds with ETKDGv3, one conformer, **seed 61453 and one thread**. The
  adapter changes only those two parameters from RDKit's documented ETKDGv3 defaults. An
  embedding that RDKit cannot produce is `EMBED_FAILED`. It can be slow on large or strained
  molecules; there is no atom cap and no timeout, so bound the call yourself.
- With `embed_3d=False` you get RDKit's 2D depiction (z = 0), labelled
  `provenance["coords_kind"] = "2d_depiction"`. **Depiction coordinates are in RDKit depiction
  units, not Å**, and are not input for `preflight` or a runner. A SMILES that specifies any stereo
  element is **refused** (`UNSUPPORTED_STRUCTURE`, "use embed_3d=True, or remove the stereo
  marks"), because a flat depiction cannot keep it.
- A SMILES with several fragments (a salt) is embedded, then fragments 2 to n are shifted
  rigidly along +x so each sits 4.0 Å past the previous one's extent (`provenance["fragment_gap"]`
  is `4.0`). The placement is not chemical: inter-fragment coordinates are arbitrary, and every
  distance, angle and stereo label inside a fragment is unchanged.
- The total multiplicity must match the electron count; the parity is checked in the adapter
  (`INVALID_MULTIPLICITY` names the expected parity). The asset's own constructor has no such check;
  an asset-level parity check is a follow-up.

**`from_rdkit_mol(mol, *, conf_id=-1)`**
- **Hydrogens must be atoms** (D-1). A molecule with implicit hydrogens, or with `[nH]` or
  `[NH4+]`, raises `UNSUPPORTED_STRUCTURE`. The remedy is `Chem.AddHs(mol, addCoords=True)`
  before the call.
- Refused, each naming the atom, bond or feature: an unsanitised molecule (sanitise it first),
  dummy atoms, isotopes, query atoms and bonds, enhanced stereo groups, substance groups, a
  conformer that is not 3D when the molecule has a specified stereo element, a specified chiral tag
  or double-bond stereo that disagrees with the conformer, and any bond other than single, double,
  triple or aromatic. A dative bond is refused.
- Aromatic molecules are kekulised on a copy, so the asset's bonds have orders 1.0, 2.0 and 3.0
  (D-2). A bond order of 1.5 is never written.
- `charge` is the sum of the atoms' formal charges and `formal_charges` holds them per atom (below).
  `atom_map_ids` is the atom map numbers, or `None` when all are 0.

**`to_rdkit_mol(asset)`**
- The bonds are the molecule's bonds and **no aromatic flag is set** (D-2, R9): the molecule
  is sanitised with every documented operation except aromaticity perception and radical finding
  (`SANITIZE_SETAROMATICITY`, `SANITIZE_FINDRADICALS`). So a Kekulé form that RDKit would not
  choose (naphthalene's central double bond, say) survives the trip.
- It refuses, as `UNSUPPORTED_STRUCTURE`: a bond order other than 1.0, 2.0 and 3.0 (kekulise
  first); more than one atom and no bonds (build bonds first, for example with `infer_bonds`);
  and **a charged asset with no `formal_charges`** (R3: "per-atom charges unknown"). A neutral
  asset with `formal_charges=None` is built with every formal charge 0. A single atom (an ion) is
  accepted.
- **Radical sites are not carried** (R15). The molecule has no radical electrons set. The
  multiplicity rides in the molecule property `eta_chemkit_multiplicity`, which `from_rdkit_mol`
  trusts as written. If that property is stripped, `from_rdkit_mol` falls back to counting radical
  electrons: a methyl radical then reads back as `INVALID_MULTIPLICITY` and a triplet as a
  singlet. With the property it round-trips. The molecule also carries `eta_chemkit_charge`,
  `eta_chemkit_provenance` (sorted-key JSON) and `eta_chemkit_version`.
- Stereo is assigned from the 3D conformer unless `coords_kind` is `2d_depiction`. A flat 3D asset
  (all z = 0.0) is read as 3D.

**What is and is not reproducible.** The same SMILES string, seed, RDKit version and platform give
bitwise-identical coordinates in any process (one thread, a fixed seed, no clock or hash-seed
input; proven live). Not reproducible, or not preserved:
- coordinates across RDKit versions and across platforms (measured on Linux x86-64 only);
- coordinates across SMILES strings that spell the same molecule;
- stereo the SMILES leaves unspecified: the seed decides it, and it is **counted, not judged**,
  in `provenance["stereo_unspecified"]` (a stereocentre or double bond left unspecified is embedded
  like any other; the comparison of R2 covers specified elements only);
- `graph_key(bonds="asset")` across Kekulé forms: two spellings of one polycyclic aromatic can get
  non-equivalent Kekulé forms and so different keys, while the default `bonds="infer"` does not
  depend on the Kekulé form (naphthalene's central-double-bond form differs from the other two
  under `bonds="asset"`, and all three agree under `"infer"`);
- radical sites, and `formal_charges` through XYZ, Z-matrix and runner-output geometry (below);
- RDKit's own embedding of the molecule `to_rdkit_mol` returns.

**RDKit's log.** Each call runs under RDKit's documented scoped log blocker
(`rdBase.BlockLogs`), which restores the caller's state when the call ends. The adapter never
leaves logging enabled that you disabled. RDKit's log is process-wide, so messages from RDKit calls
in other threads during the call are blocked too.

**`OIN-SMILES` is deferred.** The OIN-SMILES adapter is not in v0.6.0 and there is no `oin`
module. It waits for TJ's go, and the `oin` extra stays empty. `eta_chemkit.adapters` is the seam it
will plug into.

**`formal_charges` and `ck-record/2`.** `ChemicalAsset` has a new optional field, `formal_charges`:
one integer per atom, summing to `charge` (`INVALID_CHARGE` otherwise, `LENGTH_MISMATCH` for a wrong
length). It is `None` by default and omitted from `model_dump()` and JSON when `None`, so a v0.5.0
asset or record reproduces byte for byte. The adapters write `None` when every atom's charge is
0 and a tuple otherwise (a zwitterion's net-zero charges are a tuple).
- `graph_key` and `diff_topology` ignore `formal_charges` (the key stays `ck1`).
- A `CalculationRecord` whose input or output asset carries `formal_charges` is
  **`ck-record/2`**; any other stays `ck-record/1`. **A v0.5.0 reader refuses a `/2` line as an
  unknown schema.** `read_jsonl` here reads both. `RECORD_SCHEMAS` names the two.
- `asset.model_copy(update={"charge": n})` now checks `formal_charges` and raises `INVALID_CHARGE`
  when they disagree. Likewise
  `record.model_copy(update={"input_asset": charged})` on a `/1` record raises a
  `ValidationError` unless the same update passes `record_schema="ck-record/2"`.
- Charge sites are dropped, as `None`, by the XYZ reader, the Z-matrix builders and a runner's
  output geometry (it has no bonds either); the record still carries the input's. A permutation
  (`IndexPermutation.apply`) reorders `formal_charges` with the atoms.

### Command line & agent skill (v0.7.0)

`eta-chem` is a thin command line over the existing public API. It adds no science, no error code and
no chemistry file format. Install it with the optional `[cli]` extra (the command line is built on
[Typer](https://typer.tiangolo.com/), which lives only behind that extra):

```sh
pip install 'eta-chemkit[cli]'
```

Without the extra, `eta-chem` (and `python -m eta_chemkit.cli`) exits 3 with `MISSING_OPTIONAL_BACKEND`
and the fix `pip install 'eta-chemkit[cli]'`: as JSON on stdout when `--json` is in the arguments, else
as `[MISSING_OPTIONAL_BACKEND] ...` on stderr. `--help` and `--version` are included. The base install
holds neither typer nor shellingham.

| Command | Calls | `--json` document | Exit |
|---|---|---|---|
| `eta-chem validate IN [--profile organic\|organometallic\|ts_guess] [--active-bond I,J]...` | `preflight` | `ValidationReport` | 0 passed, 1 not |
| `eta-chem diff BEFORE AFTER` | `diff_topology` | `TopologyDiffResult` | 1 iff `CHEMICALLY_CHANGED`, else 0 |
| `eta-chem align MOBILE REFERENCE [--out F] [--force]` | `kabsch_align` | `AlignOutput` | 0 |
| `eta-chem scan dihedral IN --atoms I,J,K,L --start S --end E --step D [--mode double\|single] [--out-dir DIR] [--force]` | `scan_dihedral` | `ScanOutput` | 0 |
| `eta-chem zmat convert IN [--to-zmat\|--to-xyz]` | `xyz_to_zmatrix`, `zmatrix_to_xyz` | `ZMatrixOutput` (`--to-xyz`: `ChemicalAsset`) | 0 |
| `eta-chem run ENGINE IN [--task T] [--executable P] [--python P] [--profile P\|--no-preflight] [--active-bond I,J]... [--timeout S] [--threads N] [--gfn N] [--opt-level L] [--method M] [--basis B] [--xc X] [--record LOG.jsonl] [--out F] [--force]` | `XtbRunner`, `PyscfRunner` | `CalculationRecord` | 0 iff `CONVERGED`, else 1 |

`--version` prints the package version. Atom indices are 0-based. `--json` writes exactly one JSON line
to stdout and nothing else.

**The `--json` contract is eight models:** five from the API (`ValidationReport`, `TopologyDiffResult`,
`CalculationRecord`, `ChemicalAsset`, `ErrorPayload`) and three that belong to the command line
(`AlignOutput`, `ScanOutput`, `ZMatrixOutput`, in `eta_chemkit.cli.models`). `ZMatrixOutput` is also
what `zmat convert --to-xyz` reads. The default text output is for people and is not a contract.

**Exit codes.** An agent reads the exit code first.

| Exit | Meaning | stdout with `--json` |
|---|---|---|
| 0 | ran; the result is good | the command's model |
| 1 | ran; the result says no (`validate` not passed, `diff` changed, `run` not `CONVERGED`: read `status` and `errors`) | the command's model |
| 2 | usage error (argument shape only) | nothing; the usage is on stderr |
| 3 | a `ChemKitError`, or a bad input or environment | `ErrorPayload` |
| 4 | ran, and the model is complete, but a requested write (`--out`, `--out-dir`, `--record`) failed | the command's model; one `[CODE] message` per failed write on stderr |
| 70 | an unexpected exception (a bug); traceback on stderr | nothing |
| 129, 130, 143 | SIGHUP, SIGINT, SIGTERM; a running engine's process group is killed and its scratch removed | nothing |
| 141 | the reader of stdout closed the pipe | nothing |

For 0, 1 and 4, parse the command's model (for 4, read stderr as well); for 3, parse `ErrorPayload`;
for anything else, read stderr. Usage errors (exit 2) carry no JSON even under `--json`, because no
usage error code exists; this is the default built, and whether to add one is open (Q-A in the
CHANGELOG).

**Limits and rules.**
- `run` covers `xtb` `opt` and `pyscf` `energy` only. `mace` and `uma` return `MISSING_OPTIONAL_BACKEND`
  (exit 3) before the input is read, and `pyscf` `opt` is refused; all three wait for v0.8.0.
  For `run`, exit 1 means the engine ran or could not be started (an absent xtb or PySCF is a
  `MISSING_OPTIONAL_BACKEND` record: read `record.status` and `record.errors`); exit 3 with
  `MISSING_OPTIONAL_BACKEND` means no runner exists. Engines are never installed or run for you, and
  the CLI never falls back from one to another.
- `scan dihedral --mode` is the SDK's `mode`, not the double-ended Z-matrix builder. `double`: side A
  (atoms on i's side) rotates by -Δ/2 and side B by +Δ/2; `single`: only side B rotates by Δ. The default is
  `double`. `--start -180 --end 180 --step 15` gives 24 frames: a last target equal to the first modulo
  360 is dropped. More than 1,000 frames, or a scan that wraps past 360° (two targets that are the same dihedral), is refused.
- **No stdin:** `-` is an ordinary file name. `--` ends the options. Messages show a path as it was
  given. `--force` on an `--out` that is a symlink replaces the link and never writes through it;
  without `--force` any existing path, even a dangling symlink, counts as present. Nothing is
  overwritten without `--force`, and the CLI deletes no file. An input over 64 MiB, or one that is
  not a regular file, is `IO_ERROR`.
- `eta-chem <command> --help` shows that command's help even when a required argument is missing, or
  when extra positionals come before `--help`, as argparse did in the first build. Any other usage
  mistake before `--help`, such as a value that fails its type or a choice, exits 2.
- `eta-chem --help`, `--version` and each `<command> --help` start without loading numpy, pydantic,
  scipy, RDKit or any ChemKit subpackage.
- `import eta_chemkit` is faster: numpy, pydantic and `eta_chemkit.core` load on first use of a name.
  The public names are the same objects. An import fault in `core` now surfaces at first attribute
  access rather than at `import eta_chemkit`.

**The agent skill.** `skills/eta-chemkit/SKILL.md` teaches an agent to write one Python script that
imports `eta_chemkit` (with one runnable example, tested), and `skills/eta-chemkit/API_REFERENCE.md` is
generated from the live API and the command spec by `tools/gen_api_reference.py`. A test fails when
either drifts; regenerate with `uv run python -I tools/gen_api_reference.py` and never edit the file
by hand.

**Tested on** Linux: as of v0.7.1 the suite on Python 3.12, in the locked environment and in a lowest-direct floor environment, with no known failure. The generated reference check and its test on Python 3.13 and 3.14 were last run for v0.7.0. **macOS is unverified**; the
three-command check for a Mac is in the CHANGELOG (`[0.7.0]`) and the Living Master Plan. Windows is not
supported.

### Settings keep their type (v0.7.1)

A `bool` in `CalculationRecord.settings` is written as `true` or `false` on every supported Pydantic.
On Pydantic releases below 2.6.0 it had been written as `1.0` or `0.0` and read back as a float. The
fix is a field serialiser in `logging/records.py`; the annotation and validation are unchanged, and the
`pydantic>=2.6` floor is not raised. Lines already written keep their float and are not migrated.

## Get Started

### 1. Prerequisites

- **Python 3.12 or newer** and the [uv](https://docs.astral.sh/uv/) package manager.

### 2. Install

```sh
uv sync
```

For the `eta-chem` command line, install the optional extra: `pip install 'eta-chemkit[cli]'` (in this
repository `uv sync` installs it as part of the dev group). Without it the base install has no
command line and `eta-chem` says so (exit 3, `MISSING_OPTIONAL_BACKEND`).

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
> `atom_map_ids`, `formal_charges` and other provenance are not written to XYZ. `ChemicalAsset.model_dump_json()`
> and `ChemicalAsset.model_validate_json()` are the lossless form.

> **Note:** A malformed XYZ file raises `ChemKitError`. Its message starts with `line <N>: `, and
> an atom-row fault also names the 0-based atom index in `payload.offending_atom_indices`.

## Directory Structure

- `src/eta_chemkit/` - the package: `core/` holds the structure, permutation, element, error and XYZ modules; `geom/` holds the rigid-geometry functions (v0.2.0) and the Z-matrix and ring-scan modules (v0.3.0); `validators/` holds the pre-flight validator, the graph engine, `graph_key` and the topology diff (v0.4.0); `logging/` holds `CalculationRecord` and its JSONL log, and `runners/` the runner contract and the xtb and PySCF runners (v0.5.0); `adapters/` holds the optional RDKit adapter (v0.6.0); `cli/` holds the `eta-chem` command line and its three output models (v0.7.0).
- `tests/` - the acceptance suite and the licence-gate test.
- `tools/` - `licence_gate.py`, the exact licence check over the locked and installed environment, `build_scan_fixtures.py`, which writes scan fixture candidates for review (v0.3.0), and `gen_api_reference.py`, which generates the skill's API reference (v0.7.0).
- `skills/eta-chemkit/` - the agent skill: `SKILL.md` and the generated `API_REFERENCE.md` (v0.7.0).
- `docs/` - the roadmap and the living master plan.
- `missions/` and `spec/` - the HACF mission, slice and architecture records.

## Status

Pre-1.0: the public API may change between minor versions.

v0.1.0 is tested on Linux with Python 3.12.16, in the locked environment and in a lowest-direct
environment. Python 3.13 and macOS have not been run. v0.2.0 adds `eta_chemkit.geom`,
covalent radii and bond inference. v0.3.0 adds the Z-matrix round trip, the ring-scan builders and
scans, and the fewest-cut selector. v0.3.1 adds the selectable bond rules. v0.4.0 adds the pre-flight validator, the three-tier topology diff and `graph_key`; its limits are listed above and in `CHANGELOG.md`. v0.5.0 adds calculation records and the runner contract with xtb (`opt`) and PySCF (`energy`); MACE and UMA are deferred, and no engine has been run against it. v0.6.0 adds the optional RDKit adapter (tested with RDKit 2026.09.2 on Linux x86-64; macOS not measured) and `formal_charges`; the OIN-SMILES adapter is deferred. v0.7.0 adds the `eta-chem` command line (behind the optional `[cli]` extra), the lazy `import eta_chemkit` and the agent skill; it is tested on Linux (Python 3.12 to 3.14, see above), macOS is unverified and Windows is unsupported. Not yet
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
- v0.6.0: Optional Standalone Adapters (the RDKit adapter and `formal_charges`; OIN-SMILES deferred)
- v0.7.0: Deterministic CLI & Agent CodeMode Skill (`run` covers xtb `opt` and PySCF `energy`; MACE, UMA and PySCF `opt` wait for v0.8.0)
- v0.7.1: Point release: `bool` in `settings` keeps its type on the Pydantic floor (the v0.7.0 known issue, fixed)

### Planned
- v0.8.0: Runner update (PySCF `opt` through geomeTRIC, MACE and UMA through ASE in the user's environment, the van der Waals clash check with Alvarez 2013 radii)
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

`eta-chem` needs the optional `[cli]` extra: typer 0.35.0 (MIT), pinned in `uv.lock`, with its tree, of
which shellingham (ISC) is admitted for that one package by TJ's decision (the gate's `admit` table).
ruff 0.17.8 is a development-only tool: it is in the dev group and `uv.lock` only, never in the wheel, an
extra or the runtime environment, and the gate's dev-only table lists its 25 bundled crates and fails if
ruff ever reaches the wheel or the runtime environment.
