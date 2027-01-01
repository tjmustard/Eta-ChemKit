# Changelog

All notable changes to this project are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

## [Unreleased]

## [0.6.0] - 2027-01-01

### Added
- **`eta_chemkit.adapters`**: the optional RDKit adapter, `from_smiles`, `from_rdkit_mol` and
  `to_rdkit_mol`, imported as `from eta_chemkit.adapters import ...` (D-5: they are not exported
  from `eta_chemkit`, whose `_LAZY` map is unchanged). RDKit comes from the caller's environment;
  ChemKit depends on nothing new and `uv.lock` is unchanged. The `rdkit` extra stays empty, so
  `pip install eta-chemkit[rdkit]` installs nothing (Q-2 A). Without RDKit each function raises
  `MISSING_OPTIONAL_BACKEND`. Tested with RDKit 2026.09.2 on Linux x86-64; macOS not measured.
  - `from_smiles` embeds with ETKDGv3, seed 61453 (`seed=` overrides it), one thread, and records
    the method, seed, thread count, RDKit version and the count of unspecified stereo elements
    in provenance. The same SMILES, seed, RDKit version and platform give bitwise-identical
    coordinates. Only `randomSeed` and `numThreads` differ from RDKit's ETKDGv3 defaults (R25).
  - `from_rdkit_mol` accepts explicit hydrogens only (D-1; the remedy is
    `Chem.AddHs(mol, addCoords=True)`), kekulises aromatic molecules (D-2) and refuses what a
    `ChemicalAsset` cannot hold (R17).
  - `to_rdkit_mol` keeps the asset's Kekulé form and sets no aromatic flag (R9: every sanitize
    operation except aromaticity perception and radical finding, so radical electrons are not set,
    R15). It refuses a charged asset with no `formal_charges` (R3).
  - Multi-fragment SMILES: fragments are shifted rigidly along +x with a 4.0 Å gap
    (`provenance["fragment_gap"]`); the inter-fragment coordinates are arbitrary.
  - Multiplicity parity is checked in the adapter. `embed_3d=False` gives RDKit depiction
    coordinates (not Å) and refuses a SMILES with specified stereo. A dative `->` bond is refused.
- **Four new `ErrorCode` members** (56 in all): `INVALID_ADAPTER_INPUT`, `INVALID_SMILES`,
  `EMBED_FAILED` and `UNSUPPORTED_STRUCTURE`.
- **`ChemicalAsset.formal_charges`**: optional per-atom formal charges (integers, summing to
  `charge`), `None` by default and omitted from the dump when `None`, so v0.5.0 JSON reproduces
  byte for byte. `IndexPermutation.apply` permutes it. `graph_key` and `diff_topology` ignore it.
- **`ck-record/2`**: a `CalculationRecord` whose input or output asset carries `formal_charges`.
  Any other record stays `ck-record/1`. `read_jsonl` reads both; a v0.5.0 reader refuses a
  `/2` line as an unknown schema. `RECORD_SCHEMAS` names both.

### Changed
- `asset.model_copy(update={"charge": ...})` now checks `formal_charges` and raises
  `INVALID_CHARGE` when the new total disagrees (R6). Likewise
  `record.model_copy(update={"input_asset": charged})` on a `/1` record raises unless the same
  update passes `record_schema="ck-record/2"`.
- `PREFLIGHT_FAILED`'s allowed set is every code except the runner codes, so it grows by the four
  adapter codes (R22).
- The five `len(ErrorCode) == 52` pins became `56` and the four new names were appended to
  `_EXPECTED_CODES`; `names[-6:]` in `tests/test_records.py` became `names[46:52]`, which
  selects the same six names. The version pin moved to `"0.6.0"`. Additions only: no existing test
  changed meaning.
- `__version__` is `"0.6.0"`.

### Notes
- **Not reproducible or not preserved:** coordinates across RDKit versions and platforms, and
  across SMILES that spell one molecule; stereo the SMILES leaves unspecified (the seed decides
  it; counted in `stereo_unspecified`, not judged); `graph_key(bonds="asset")` across Kekulé forms
  (the default `bonds="infer"` does not depend on them); radical sites (the multiplicity rides in
  the `eta_chemkit_multiplicity` molecule property; without it a methyl radical reads back as
  `INVALID_MULTIPLICITY` and a triplet as a singlet); `formal_charges` through XYZ, Z-matrix and
  runner-output geometry, which carry none.
- RDKit's log is blocked per call with its scoped log blocker, which restores the caller's state.
  Embedding can be slow on large or strained molecules; there is no timeout.

### Deferred
- **The OIN-SMILES adapter.** It waits for TJ's go. No `oin` module exists and the `oin` extra
  stays empty.

### Data licence
`python3 .agents/scripts/hyper_data.py release-lines` prints no line for this release: no data file
changed since v0.5.0 (`git diff --stat v0.5.0 -- src/eta_chemkit/core/data/ SOURCES.yml` is empty).
`src/eta_chemkit/core/data/element_data.csv` keeps its v0.5.0 content (`SOURCES.yml` verdict `own`),
and the adapters add no data.

## [0.5.0] - 2027-01-01

### Added
- **`eta_chemkit.logging`**: `CalculationRecord`, a frozen model of one engine run (`record_schema`
  `ck-record/1`), `STATUSES`, and the strict JSONL log `append_jsonl(record, path)` and
  `read_jsonl(path)`. The seven statuses are `CONVERGED`, `SCF_FAILED`, `MAX_STEPS`, `TIMEOUT`,
  `MISSING_OPTIONAL_BACKEND`, `RUNTIME_ERROR` and `PREFLIGHT_FAILED`; a status-to-error-codes table
  is enforced by the model.
- **`eta_chemkit.runners`**: `RunnerContract`, `TASKS`, `XtbRunner` and `PyscfRunner`. The contract
  runs pre-flight, locates and probes the engine, manages scratch, the process group and the
  wall-clock limit, classifies fail-closed, and runs the topology diff after an optimisation.
  - **`XtbRunner` ships `opt` only.** `energy`, `gradient` and `hess` raise `INVALID_RUNNER_INPUT`:
    xtb's documentation gives a success signal only for `--opt`.
  - **`PyscfRunner` ships `energy` only.** `gradient` and `hess` raise `INVALID_RUNNER_INPUT`
    (no documented gradient or Hessian unit, and no documented `harmonic_analysis` keys); `opt`
    raises it too, awaiting TJ's licence decision on geomeTRIC.
  - **`MaceRunner` and `UmaRunner` are not in this release.** They are deferred pending TJ's
    decision on ASE (Q-1); the handoff's MACE and UMA clause is unmet, and user story US10 is
    deferred with them. The decision becomes a v0.5.1 mission.
- **Five new `ErrorCode` members** (52 in all): `MAX_STEPS`, `RUNTIME_ERROR`,
  `ENGINE_OUTPUT_UNPARSEABLE`, `INVALID_RUNNER_INPUT` and `INVALID_RECORD`. The reserved
  `MISSING_OPTIONAL_BACKEND`, `SCF_FAILED` and `TIMEOUT` are now used.
- **`PREFLIGHT_FAILED`**, a status with no code of its own: it carries `preflight`'s codes
  verbatim, and the engine is never started (not even its version probe) on a failed report.
- Five top-level names, loaded lazily through a name-to-module map: `CalculationRecord`,
  `append_jsonl`, `read_jsonl`, `XtbRunner` and `PyscfRunner`. `import eta_chemkit` loads none of
  `runners`, `logging`, `validators` or `geom`.

### Changed
- The four `len(ErrorCode) == 47` pins became `52`, and the five new names were appended to
  `_EXPECTED_CODES` in `tests/test_core_asset.py`. Additions only: no existing test changed
  meaning.
- `__version__` is `"0.5.0"`. `eta_chemkit.__all__` gains the five names above; `"logging"` and
  `"runners"` are not in it, so a star import never shadows the standard `logging`.
- `test_wheel_carries_the_template` builds with `uv build --offline`.

### Fixed
- **A v0.4.0 defect: a `TopologyDiffResult` with a `permutation_map` did not survive
  `model_validate_json`.** `FrozenMap[int, int]` rejected JSON's string keys, so a
  `CalculationRecord` carrying a relabelled diff could not round-trip through JSONL. `FrozenMap`
  integer keys now accept canonical decimal strings on JSON validation (`"1"`, not `"01"`,
  `"+1"`, `" 1"` or a non-integer); serialisation is unchanged. New tests only.

### Notes
- **`Popen` and a process group, not the handoff's `subprocess.run`.** `run`'s timeout kills only
  the direct child; the engine is started in its own session and its whole group is killed on a
  timeout, an interrupt, an exception and after a normal exit, with scratch removed only once the
  group is gone. POSIX only.
- **Fail closed (a condition of Q-3 A).** `CONVERGED` needs the engine's positive, documented
  success signal per engine and task; a missing signal or required value is `RUNTIME_ERROR` with
  `ENGINE_OUTPUT_UNPARSEABLE`. A task with no documented signal is refused, not guessed.
- **Documented, not measured (Q-3 A).** No real engine was run. Every output format is from the
  engine's public documentation, and every test uses fake executables. A throwaway real-engine
  check (Q-3 B) is TJ's to take.
- **Q-1 (ASE in the user's MACE or UMA environment) is unanswered**, so slice 05 is out of this
  release. Nothing ships for MACE or UMA, and no model-file rule is exercised. R5 is
  recorded for when it does.
- **R5, no downloads.** ChemKit downloads nothing. When MACE and UMA ship, the model is a local
  file path, the child runs offline, and engine-side caches are the user's. RT-05's override is
  TJ's.
- **Engine locations.** The argument, then `ETA_CHEMKIT_XTB` or `ETA_CHEMKIT_PYSCF_PYTHON`, then
  `xtb` on `PATH` (xtb only); a Python runner never searches `PATH` or uses `sys.executable`.
- **CPU only**; every child runs with `CUDA_VISIBLE_DEVICES=""`.
- **Records are local logs.** `executable_path`, `scratch_dir` (only with `keep_scratch=True`), the
  stdout and stderr tails (the scratch path is replaced by `<scratch>`) and
  `input_asset.provenance` can carry local paths, and a record embeds both assets. No
  environment-variable value is written. The engine's `stdout.txt` and `stderr.txt` in scratch are
  unbounded.
- **The diff runs outside the timeout**, with inferred bonds on both sides, so an input's explicit
  bonds are ignored.
- **No dependency change and no new package**, so no new bundled SBOM exists to read; the licence
  gate reading bundled SBOMs stays with v0.9.0. `pyproject.toml` and `uv.lock` are unchanged.

### Known limitations
- **A long real xtb `opt` may read as `RUNTIME_ERROR`.** The stdout tail is the last 16 kB, which
  may drop xtb's `CONVERGED` line; that fails closed. The real-engine check (Q-3 B) settles it.
- A same-element swap in `xtbopt.xyz` passes the element-order check; `topology_diff` is the guard.
  A truncated `xtbopt.xyz` ending on a number boundary cannot be detected.
- **PySCF's `gto.M` keywords are inferred from the documentation.** `unit` and `max_memory` are
  passed to `gto.M` as keywords on the strength of "pass all arguments to `build()`"; a real PySCF
  that rejects them gives `RUNTIME_ERROR`, never `CONVERGED`.
- Only `xtb` `opt` and `pyscf` `energy` ship; see Added.

### Data licence
`python3 .agents/scripts/hyper_data.py release-lines` prints no line for this release: no data file
changed. `src/eta_chemkit/core/data/element_data.csv` keeps its v0.4.0 content (`SOURCES.yml`
verdict `own`), and the runners add no data.

## [0.4.0] - 2027-01-01

### Added
- **`eta_chemkit.validators`**, pure Python and numpy with no RDKit, and its seven public names,
  re-exported lazily from `eta_chemkit` so `import eta_chemkit` still loads neither `validators`
  nor `geom`: `preflight`, `ValidationReport`, `PROFILES`, `diff_topology`, `TopologyDiffResult`,
  `TIERS` and `graph_key`.
- **`preflight(asset, profile="organic", *, active_bonds=, active_bond_range=(1.40, 2.60),
  bonds="infer", rule=, scale=)`.** Tier 1 (`NUCLEAR_CLASH` under 0.50 A, capped at 50 payloads per
  code with a `REPORT_TRUNCATED` INFO; `CHARGE_MULTIPLICITY_MISMATCH`) always runs. Tier 2 depends
  on the profile (`organic`, `organometallic`, `ts_guess`): `VALENCE_EXCEEDED` from ChemKit's own
  textbook valence table, `METAL_IN_ORGANIC_PROFILE`, `COORDINATION_IMPLAUSIBLE` (over 12 haptic
  sites) and `ACTIVE_BOND_OUT_OF_RANGE`. A chemistry fault is reported, never raised; a caller
  fault raises `INVALID_VALIDATION_INPUT` or `INVALID_ATOM_INDEX`.
- **`diff_topology(before, after, *, bonds=, rule=, scale=, search_budget=)`** with three tiers:
  `IDENTICAL_INDEXED`, `EQUIVALENT_RELABELED` (with `permutation_map` and the `permutation`
  property, an `IndexPermutation`) and `CHEMICALLY_CHANGED` (with `BOND_BROKEN`, `BOND_FORMED`,
  `BOND_ORDER_CHANGED`, `COMPOSITION_CHANGED`, `CHARGE_STATE_CHANGED`, `FRAGMENT_COUNT_CHANGED`,
  `TOPOLOGY_CHANGED` and `STEREO_INVERTED`). The search is budgeted and raises
  `TOPOLOGY_SEARCH_LIMIT` instead of guessing.
- **`graph_key(asset, *, bonds=, rule=, scale=, with_state=True, search_budget=)`**: an exact key,
  `"ck1:"` plus 64 hex digits, equal for isomorphic bond graphs under any atom order. The graph
  engine is individualisation-refinement written from McKay and Piperno 2014 only.
- **19 new `ErrorCode` members** (47 in all): `INVALID_VALIDATION_INPUT`, `NUCLEAR_CLASH`,
  `CHARGE_MULTIPLICITY_MISMATCH`, `REPORT_TRUNCATED`, `VALENCE_EXCEEDED`, `VDW_CLASH`,
  `METAL_IN_ORGANIC_PROFILE`, `COORDINATION_IMPLAUSIBLE`, `ACTIVE_BOND_OUT_OF_RANGE`,
  `ATOMS_RELABELED`, `BOND_BROKEN`, `BOND_FORMED`, `BOND_ORDER_CHANGED`, `TOPOLOGY_CHANGED`,
  `COMPOSITION_CHANGED`, `CHARGE_STATE_CHANGED`, `FRAGMENT_COUNT_CHANGED`, `STEREO_INVERTED` and
  `TOPOLOGY_SEARCH_LIMIT`. `VDW_CLASH` is registered but never emitted in this release.

### Changed
- `ChemKitError(x)` with a positional argument that is not an `ErrorPayload` now raises
  `TypeError` (M3).
- The element-data loader is keyed by `(quantity, source)`, so a later source of another quantity
  needs only a rule and rows; the covalent tables and `ELEMENT_DATA_SOURCES` behave as before.
- `__version__` is `"0.4.0"`. The top-level `eta_chemkit.__all__` gains the seven validators names;
  `eta_chemkit.core.__all__` is unchanged.

### Notes
- **R6 (RT-06), the methyl reinterpretation (T-1, TJ to confirm).** The handoff's "methyl H-swap" is
  realised as one hydrogen exchanged between ethane's two methyl groups, which is
  `EQUIVALENT_RELABELED`. A pure 120-degree methyl rotation is `IDENTICAL_INDEXED`, because the
  tiers read the bond graph, not a rotor angle. TJ confirms this reading, or asks for a geometric
  rotor check (a later release).
- **R4 (RT-04), heavy atoms never move at equal element order (T-2, TJ to confirm).** `diff_topology` is
  index-anchored for heavy atoms: at equal element order only hydrogens and degree-1 atoms may
  move in `EQUIVALENT_RELABELED`. A reorder that moves heavy atoms is `CHEMICALLY_CHANGED` unless it
  is an automorphism of the indexed graph (a benzene ring rotation with the bonds remapped reads
  `IDENTICAL_INDEXED`); a renumbered benzene or C60 whose indexed bonds then differ, or a
  heavy-atom isomorphism such as semibullvalene's, is `CHEMICALLY_CHANGED`. When the element
  sequences differ by index (an engine reorder), any isomorphism is admissible. Order-independent
  identity is `graph_key`'s job. TJ confirms, or asks for the alternative (any isomorphism plus a
  `HEAVY_ATOMS_RELABELED` warning).
- **The graph key is component-wise** (the sorted sequence of the components' canonical forms), so
  `graph_key` is fast on a box of 1,000 waters; single-component keys are unchanged.
- **Slice 08, the van der Waals clash warning, is deferred.** TJ's source for van der Waals radii
  is pending, so v0.4.0 ships without the organic `VDW_CLASH` warning and the handoff's van der
  Waals clause is unmet. It is a later version's work once TJ approves a source; `VDW_CLASH` stays
  registered and is never emitted. No van der Waals value is shipped.
- **Boron under inferred bonds.** A boron count above its charged maximum (diborane's bridging
  hydrogens) is a WARNING that names possible multicentre bonding, so B2H6 passes `preflight`; with
  caller-given bonds it is an ERROR. TJ was told and may override.
- **Restyle.** Every project `.py` file was brought to one consistent style in a separate commit
  with no semantic change (the AST is identical apart from import order and a few named hand
  edits). ruff is not a project dependency (its 0.17.8 wheel bundles crates outside the safe list), so no lint tooling ships in this release; it returns only on TJ's licence decision.

### Known limitations
- **H-transfer transition-state guesses** need a caller `active_bond_range` such as `(1.10, 2.60)`;
  the default `(1.40, 2.60)` flags an X...H contact near 1.25 A.
- **Inferred metal-ligand edges flicker.** A slipped Cp can drop one Fe-C edge under
  `bonds="infer"`, which the diff reports as `BOND_BROKEN`; use `bonds="asset"` for
  organometallics. The inferred graph also joins two carbon atoms at 1.77 A that a chemist would
  not draw as bonded.
- **Keys of different bond sources differ:** `graph_key` of inferred bonds and of supplied bonds
  need not match.
- **Nitro.** Under `bonds="asset"` a nitro group drawn as N(=O)=O is a `VALENCE_EXCEEDED` ERROR by
  design; draw it charge-separated. Elements outside the valence table (H, B, C, N, O, F, Si, P,
  S, Cl, Br, I) are not checked.
- **Stereo.** Only tetrahedral centres are judged, and only when the signed volume is at least 0.2
  before and after; others are listed in `stereo_unjudged`. A centre whose image is flat (for
  example in a transition state) is not reported as inverted, and a stereocentre that is itself a
  twin can be missed (an engine twin-assignment limit).
- **The diff is index-anchored for heavy atoms** (see R4 above).
- **No van der Waals clash warning** in this release (see above).

### Data licence
`python3 .agents/scripts/hyper_data.py release-lines` output:

It prints no line for this release: no data file changed. `src/eta_chemkit/core/data/element_data.csv`
keeps its v0.3.1 content (`SOURCES.yml` verdict `own`), and no van der Waals value, Eta-TSOpt or
Eta-RxnCat structure is added. The new test geometries are built in code from construction
parameters and are not experimental values.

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
