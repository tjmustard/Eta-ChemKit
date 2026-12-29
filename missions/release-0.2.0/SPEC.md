---
id: OPR.0.2.0
mission: release-0.2.0
stage: wip
verified: "2026-12-29 against scaffold (hyper_scope mission create)"
created: "2026-12-29"
intent: "Add eta_chemkit.geom (rigid transforms, internal-coordinate measures, proper-rotation Kabsch alignment, covalent-radius bond inference and explicit conserved-core overlay) on top of v0.1.0, with the first shipped element data: Cordero 2008 covalent radii for Z 1-96, typed and cited per value."
depends_on: []
hacf_schema: 1
hacf_type: SuperPRD
hacf_status: compiled
node_id: null
lore_refs: [ADR-0001, ADR-0002, ADR-0005, ADR-0006, ADR-0007, ADR-0008, ADR-0009, ADR-0010]
hacf_source: {draft: spec/active/Draft_PRD.md}
---

# SuperPRD: v0.2.0 Rigid Geometry, Alignment & Conserved-Core Mapping

## Intent

Add `eta_chemkit.geom` (rigid transforms, internal-coordinate measures, proper-rotation Kabsch alignment, covalent-radius bond inference and explicit conserved-core overlay) on top of v0.1.0, with the first shipped element data: Cordero 2008 covalent radii for Z 1-96, typed and cited per value.

## 1. Introduction & Goals

**Problem.** Eta-RxnCat and Eta-TSOpt each carry their own rigid-geometry code (rotations, dihedrals, a Kabsch RMSD, bond perception from covalent radii), and they disagree. Eta-TSOpt types Pyykkö & Atsumi 2009 radii and bonds within 1.30 × the radius sum (`eta_tsopt/coords/constants.py`, `78f16a6`); Eta-RxnCat calls RDKit's `GetRcovalent` plus 0.45 Å with one bond per hydrogen (`eta_rxncat/mapping/report.py`, `f99967e`). v0.3.0 (Z-matrix, ring scans) needs the measures and rotations, and v0.4.0 (topology diff) needs bond inference. v0.1.0 ships symbols and atomic numbers only.

**Solution overview.** A new subpackage `eta_chemkit.geom`, pure numpy, every function taking and returning immutable `ChemicalAsset` values:
- `geom/_checks.py`: the one shared input and index rule (R10, R13) and the numeric guard (R12).
- `geom/transforms.py`: centroid, translation, Rodrigues and quaternion rotation, distance, angle, dihedral.
- `geom/alignment.py`: Kabsch/SVD superposition with a proper-rotation guard, and `AlignmentResult`.
- `geom/mapping.py`: `map_conserved_core` (explicit core pairs) with `MappingResult`, and `infer_bonds` from covalent radii.
- `core/elements.py` gains `covalent_radius`, backed by a packaged CSV of Cordero et al. 2008 covalent radii for Z 1-96, typed from Table 2 with a per-value locator, loaded lazily.

**Audience.** v0.3.0 and v0.4.0; agents writing CodeMode scripts; Eta-RxnCat and Eta-TSOpt at their migrations (v0.9.1, v0.9.2). ChemKit reads those repos and never writes to them.

**Inputs (read-only):** `docs/handoff/v0.2.0.md`, `docs/handoff/Eta-ChemKit_Master_Handoff.md`, `docs/Living_Master_Plan.md`, `missions/release-0.1.0/SPEC.md` and `NOTES.md`, `src/eta_chemkit/core/`, `CHANGELOG.md`, the run record's `## Answers`.

## 2. Confidence Mandate

**Score: 9/10.** The handoff fixes the module list, signatures and acceptance criteria. The red team's 17 findings (F1-F17) each have a recorded resolution in §5.1 (R1-R17); the two mediated high findings (F1 data layout, F2 degeneracy criteria) change contracts that are now written into the slices. One point stays with the person and caps nothing in planning, but gates one slice:

- **F3, EU database right (pending TJ, row `qitem-20261229215559-120f8b53073c8179`; not asked again).** Whether "facts, with citation" also covers extracting Table 2's whole covalent-radius column, and whether `own` is the verdict to record. The lead recommended going ahead as planned (option A). **It gates slice 04 only** (the slice that types and commits the CSV) and slice 05, which depends on it. Slices 01-03 need no data and are ordered first. If TJ answers B (a partial element list) or C (hold the data), the expected replan changes only slices 04 and 05 (§5.3).

**Settled by TJ (quoted; do not re-ask).**
- **v0.2.0 go.** TJ: "A" (row `qitem-20261229214129-9f5f9058b27da028`), to "start v0.2.0 now, typing the cited covalent radii for elements 1 to 96 from the Cordero PDF".
- **OPEN-2, element data.** TJ: "Yes, A ... Staying away from anything that will potentially have legal ramifications" (row `qitem-20261229212849-3c05bbd1cf9d81ff`): one column, covalent radii Z 1-96 from Cordero et al. 2008 (*Dalton Trans.* 2832-2838, doi 10.1039/b801115j), typed, cited per value, listed in `SOURCES.yml` as "facts, with citation"; layout extensible to another source column with no schema change; nothing from CC BY-NC, CC BY-NC-ND or restricted sources (no masses, no vdW radii); Wikidata (CC0) a typo cross-check only; Z 97-118 have no radius and raise, never guess. Any legal question found: stop and tell the advisor.
- **OPEN-3, default rows.** TJ: "A" (row `qitem-20261229214916-59b65040a9cb6ec7`): Csp3 for C, high-spin for Mn, Fe and Co, one row per element; variant rows not typed; "layout can take them later". R1 implements that last clause.
- **Stop line.** 90% weekly until 2027-01-03 02:00Z, then 80% (row `qitem-20261228073009-6a915e5e4cfb74b8`).

**The table is in the paper** (architect's check, values not typed): Cordero et al. 2008, Table 2, "Proposed covalent radii (Å), estimated standard deviation and number of bond distances analyzed", journal page 2835, continued as "Table 2 (Contd.)". Columns `Z`, `Element`, `r` (Å, two decimals), `e.s.d.`, `n`. Every Z 1-96 has a row; C has Csp3, Csp2 and Csp rows; Mn, Fe and Co have l.s. and h.s. rows. The supplement is not the source of the table and is not needed.

**Determinism.** Every v0.2.0 output is deterministic and unit-testable, with one stated exception: when `kabsch_align` flags `degenerate=True`, the rotation about the degenerate axis, and so the coordinates of atoms outside the pair set, are unspecified (R5). The RMSD, `det(R) = +1` and the flag itself remain deterministic. **No novel outputs**: nothing goes to `tests/candidate_outputs/`.

## 3. Scope

### In scope
- `src/eta_chemkit/geom/__init__.py`, `_checks.py`, `transforms.py`, `alignment.py`, `mapping.py`.
- `src/eta_chemkit/core/data/element_data.csv` (R1 layout) and `covalent_radius` in `core/elements.py` (lazy, R8), exported from `eta_chemkit.core`.
- Six new `ErrorCode` members (R14) and the pinned code list updated.
- **C-1** (carried from the v0.1.0 audit): `normalise_symbol('1'*5000)` raises a bare `ValueError`. Fixed per R7 (strip leading zeros, then reject more than three digits), so `"0006"` still reads as `C`.
- **C-2** (carried): ledger nodes for `frozen`, `errors`, `elements` and the new `geom` nodes, with the edges in §5.2, recorded through `hyper_ledger.py` by the builder and auditor of the slice that first touches each file.
- **C-3** (carried, as a gate): licence gate green; no new runtime or development dependency.
- Tests: `tests/test_geom_transforms.py` (the handoff's acceptance file, covering transforms, alignment and mapping) and `tests/test_core_elements.py` (data, loader, C-1, wheel).
- `SOURCES.yml`: one `path` entry for the CSV (R4).
- `__version__ = "0.2.0"` and a `CHANGELOG.md` `[0.2.0]` entry stating the data's provenance and citation.

### Out of scope (v0.2.0)
- Masses and van der Waals radii (restricted sources), so no mass-weighted centroid or alignment.
- Radii for Z 97-118; any second source column (Pyykkö 2009 only when a later slice needs it).
- The Table 2 variant rows other than TJ's defaults (Csp2, Csp, the l.s. rows of Mn, Fe, Co); the e.s.d. and `n` columns. R1 makes room for the variants without a format change.
- Automatic core detection (MCS, substructure, graph isomorphism); symmetry-aware RMSD (v0.4.0).
- Bond orders, aromaticity, valence and hydrogen caps in `infer_bonds` (every bond has order `1.0`).
- Periodic boundaries, weighted Kabsch, batch or trajectory alignment, any radian or bohr API.
- Z-matrix and ring scans (v0.3.0), validation and clash detection (v0.4.0), the CLI (v0.7.0).
- Re-exporting `geom` names from top-level `eta_chemkit`.
- The Living Master Plan, `docs/ROADMAP.md`, and the v0.1.0 `CHANGELOG.md` section (the lead's and scribe's).
- Any write in Eta-RxnCat or Eta-TSOpt; any read of OIN-SMILES.

## 4. User Stories (Atomic)

- **US1 (P0). Measures.** As a scan builder (v0.3.0), I want distance, angle and dihedral of 0-based atom indices with fixed units, ranges and signs. *Acceptance:* `measure_distance` returns Å; `measure_angle` returns degrees in `[0, 180]`; a collinear triple returns `180.0` (or `0.0`) and is **not** an error (R2); `measure_dihedral` returns degrees in `(-180, 180]` with the IUPAC sign and the formula of R2, an exact `-180` becoming `+180`. Pinned values: H2O's angle, a planar zig-zag (`180`), an eclipsed case (`0`), and the ±60° gauche pair of R2. Index faults raise `INVALID_ATOM_INDEX` per R13. A zero-length arm (angle or dihedral), or a near-linear triple in a dihedral (R2), raises `DEGENERATE_GEOMETRY`.
- **US2 (P0). Centroid and translation.** *Acceptance:* `centroid` accepts a `ChemicalAsset` or an `(n, 3)` real array (R10) with `n >= 1`, optionally limited to `indices` (R13), and returns a new `(3,)` `float64` array, the unweighted mean. `translate(asset, v)` returns a new asset with every coordinate shifted by `v` and every other field equal; a `v` that is not a finite real `(3,)` vector raises `INVALID_GEOMETRY_INPUT`.
- **US3 (P0). Rotations.** *Acceptance:* `rotate_rodrigues` and `rotate_quaternion` return a new asset and leave the input unchanged; atoms outside `subset` keep bitwise-identical coordinates. Within the test domain of R11, every pairwise distance in the rotated set is preserved within `1e-12` Å, the axis-angle and the equivalent quaternion agree within `1e-12` Å, and `q` and `-q` agree. A zero, non-finite, underflowing or overflowing axis or quaternion, or a non-finite or `bool` angle or origin, raises `INVALID_GEOMETRY_INPUT` (R10). The default origin is the centroid of the rotated atoms.
- **US4 (P0). Kabsch.** *Acceptance (the handoff's):* a synthetic rotation plus translation of a test asset gives `rmsd < 1e-10` Å; for the mirror image of the reference, `det(R) == +1.0` within `1e-12`. *Additionally (R6):* the mirror test uses the pinned chiral, non-planar asset, its RMSD exceeds `0.1` Å, and it equals the independent Horn-quaternion oracle within `1e-9` Å; `RᵀR = I` within `1e-12`; the aligned asset is the whole mobile asset moved, with bonds, map ids, charge, multiplicity and provenance unchanged; `rmsd` and `max_deviation` come from the moved coordinates over the pairs. Unequal index-list lengths, or `None` indices on assets of different size, raise `LENGTH_MISMATCH`; one or two pairs raise `DEGENERATE_GEOMETRY`; a near-collinear or reflection-degenerate pair set returns a valid result with `degenerate=True` (R5).
- **US5 (P0). Covalent radii.** *Acceptance:* `covalent_radius(z_or_symbol)` returns the shipped Cordero 2008 default-row value in Å for each Z 1-96; Z 97-118 raise `MISSING_ELEMENT_DATA`; an unknown element or a `bool` raises `INVALID_ELEMENT`. The file follows R1 and is validated on first load (R8); a defective or absent file raises `INVALID_ELEMENT_DATA`. `import eta_chemkit` does not read the file. The built wheel contains the file and `covalent_radius` works when imported from the wheel (R15).
- **US6 (P0). Bond inference.** *Acceptance:* `infer_bonds(asset, scale=1.20)` returns the pairs `i < j` with `d_ij <= scale × (r_i + r_j)` as `Bond(i, j, order=1.0)` sorted by `(i, j)`, the same tuple on every call. Pinned graphs: H2O (2), ethane (7), benzene (12), a single atom (`()`), and H2 per R16. It raises `MISSING_ELEMENT_DATA` naming every atom without a radius in `offending_atom_indices` before computing any distance; a `scale` that is not a finite real `> 0` (a `bool` included) raises `INVALID_GEOMETRY_INPUT`. It ignores `asset.bonds`. Blocked computation per R16.
- **US7 (P0). Conserved-core overlay.** *Acceptance:* `map_conserved_core(source, target, cs, ct)` pairs `cs[k]` with `ct[k]`, aligns the whole of `source` onto `target` by those pairs and returns a `MappingResult` (aligned source, pairs, one deviation per pair in Å, core RMSD, the `AlignmentResult`), with the invariants of R14b. A rigidly moved copy gives core RMSD `< 1e-10` Å. A pair whose atomic numbers differ raises `CORE_MISMATCH`. Index rules per R13.
- **US8 (P0). Structured failures only.** As an agent, I want every v0.2.0 failure to be a `ChemKitError` with a registered code. *Acceptance:* no bare `ValueError`, `TypeError`, `ZeroDivisionError`, `FloatingPointError`, `LinAlgError` or numpy warning escapes any public `geom` function or `covalent_radius` for the faults listed (R12); the geom and element tests run with warnings as errors, scoped to those files; `normalise_symbol('1'*5000)` raises `INVALID_ELEMENT` and `normalise_symbol('0006') == 'C'` (R7).

## 5. Technical Specifications

### 5.1 Architecture and trade-offs

The architect's decisions D-1..D-18 (`hacf_source.draft`, preserved outside the repository) stand except where a resolution below changes them. Each slice restates what it needs; a builder never needs the draft. One resolution per red-team finding, walking both the severity ledger (Part A) and the per-section analysis (Part B); Part B raised nothing that is not one of F1-F17 except two nits, folded into R2 and R5.

| ID | Finding | Outcome | Resolution |
|---|---|---|---|
| R1 | F1 (high) | resolved | **Variant-keyed long format.** Header `z,symbol,quantity,source,variant,is_default,value,unit,locator`. `variant` is the Table 2 row label when the paper gives the element more than one row in that source (`Csp3` for C; `h.s.` for Mn, Fe, Co), else empty. The key `(z, quantity, source, variant)` is unique. `is_default` is `true` or `false`; each `(z, quantity, source)` group present has exactly one `true` row. v0.2.0 ships 96 rows, all `is_default=true`. A later Csp2 row or l.s. row is a new row with `is_default=false`; a later source (`pyykko2009`) is new rows; the header never changes. `covalent_radius` returns the default row for `(covalent_radius, cordero2008)`. Mediated under TJ's OPEN-3 "layout can take them later"; the alternatives (overloading `quantity`, parsing `locator`, pseudo-source ids) each bake chemistry into a column that means something else, and were rejected. |
| R2 | F2 (high), Part B §5 nit (D-8 formula) | resolved | **Angle:** raises `DEGENERATE_GEOMETRY` only when an arm `u = x_i - x_j` or `v = x_k - x_j` has norm `< MIN_ARM_LENGTH = 1e-8` Å. Otherwise it returns `degrees(atan2(‖u × v‖, u · v))`; an exactly collinear triple gives exactly `180.0` or `0.0`. **Dihedral:** with `b1 = x_j - x_i`, `b2 = x_k - x_j`, `b3 = x_l - x_k`, raises when any arm norm `< 1e-8` Å, or when `‖b1 × b2‖ / (‖b1‖‖b2‖) < DIHEDRAL_MIN_SIN = 1e-3`, or the same for `b2, b3` (a scale-free criterion: an angle within about 0.057° of 0° or 180°, where coordinate noise of 1e-4 Å already moves the dihedral by degrees). Otherwise `φ = degrees(atan2(‖b2‖ · (b1 · (b2 × b3)), (b1 × b2) · (b2 × b3)))`, with an exact `-180.0` returned as `+180.0`. Pinned: `i=(1,0,0), j=(0,0,0), k=(0,0,1), l=(0.5, √3/2, 1)` gives `+60.0`; `l=(0.5, -√3/2, 1)` gives `-60.0` (both within `1e-12`). The two constants are module-level in `transforms.py`; the error message names the measured quantity. |
| R3 | F3 (high, the person's) | accepted, pending TJ | Row `qitem-20261229215559-120f8b53073c8179`, raised by the lead with recommendation A ("go ahead as planned"). Not decided here, not asked again. Risk R-9. Slice 04 may not start until the run record's `## Answers` carries TJ's F3 answer; slices 01-03 are unaffected. Expected replan on B or C: §5.3. |
| R4 | F4 | resolved | The `SOURCES.yml` entry is: `path: src/eta_chemkit/core/data/element_data.csv`, `git_oid: <blob id of the committed file>`, `verdict: own` (unless TJ's F3 answer says otherwise), `doi: 10.1039/b801115j`, `provenance: "facts, with citation: covalent radii typed from Table 2 of Cordero et al. 2008 (Dalton Trans. 2832-2838)"`, `checked: {by: <builder seat>, on: <date>, how: <TJ's ruling rows OPEN-2, OPEN-3 and F3 by id>}`. No `attribution` key (it is not rendered for `own` and must be a mapping if present); the citation's public surfaces are the source registry in `elements.py`, the CSV's `locator`, and the CHANGELOG. The check command is `python3 .agents/scripts/hyper_data.py validate` (and `--index` after staging). Every edit to the CSV updates `git_oid` in the same commit. |
| R5 | F5, Part B §5 nit (D-10 `d = 0`) | resolved | **Degeneracy flag:** with `s1 >= s2 >= s3` the singular values of `H` and `d = sign(det(V Uᵀ))` (`d = 0` kept as a guard that maps to `+1`), `degenerate = (s2 <= KABSCH_RANK_TOL · s1) or (d < 0 and (s2 - s3) <= KABSCH_RANK_TOL · s1)` with `KABSCH_RANK_TOL = 1e-6` (since `s` scales with squared spread, this flags a pair set whose transverse spread is below about 1e-3 of its length) — all-coincident points (`s1 = 0`) are degenerate. A degenerate result is returned, not raised; its RMSD is still the minimum and `det(R) = +1`, but `R`, `t` and the coordinates of atoms outside the pairs are unspecified (§2 "Determinism" amended). Tests on degenerate sets assert the flag, `det`, orthogonality and the RMSD against the oracle only. |
| R6 | F6 | resolved | The mirror test uses a pinned chiral, non-planar asset with distinct principal spreads (a CHFClBr-shaped tetrahedron, written literally in the test; the test asserts the smallest singular value of its centred coordinates is `> 0.1` Å and the three differ pairwise by `> 0.05`). The oracle is Horn's quaternion method (1987), implemented in the test file only: the largest eigenvalue's eigenvector of the 4×4 symmetric matrix built from `H` gives the best proper rotation; its RMSD must equal `kabsch_align`'s within `1e-9` Å, and the mirror RMSD must exceed `0.1` Å. |
| R7 | F7 | resolved | C-1: strip surrounding whitespace, then if the text is ASCII digits, strip leading zeros (an all-zero string becomes `"0"`); if more than three digits remain, raise `INVALID_ELEMENT` before `int()`. `"0006"` stays `C` (no behaviour change through `read_xyz`), `'1'*5000` and `'0'*5000 + '1'*5000` raise `INVALID_ELEMENT`. C-2's edges include `io_xyz → elements` and `asset → elements`. |
| R8 | F8 | resolved | **Lazy load.** The CSV is read through `importlib.resources` on the first `covalent_radius` (or `infer_bonds`) call, by one cached private loader; nothing reads it at import. An absent, unreadable or invalid file (bad header, duplicate key, not exactly one default per group, symbol not `SYMBOLS[z-1]`, value not finite or outside `[0.2, 2.7]` Å, unit not `angstrom`, empty locator, unknown source id, unknown `is_default` value, a missing Z in 1-96) raises the new code `INVALID_ELEMENT_DATA` with a message naming the line and the fault. |
| R9 | F9 | resolved | **Independent reads.** The builder types the values from Table 2 and records in the proof which reading method it used (the rendered page, or the PDF's text layer). The auditor re-reads all 96 values by the other method and records per-row agreement as a count; if it cannot use the other method, it says so and the check is recorded as same-method (a stated residual risk, not a pass). The Wikidata cross-check counts as a check only if the builder names the Wikidata property used and confirms its statements cite Cordero 2008; otherwise it is recorded as informational. The cross-check is a one-off network read by the builder; neither the package nor the tests reach the network. |
| R10 | F10 | resolved | **One input rule** (in `geom/_checks.py`). An array-like is converted with `numpy.asarray`; its dtype kind must be `i`, `u` or `f` (so `bool`, complex, object and string arrays are rejected), the shape exact, every value finite; coordinate arrays need `n >= 1`. A vector that must be non-zero (axis, quaternion) is scaled by its largest absolute component before the norm is taken, and is rejected unless that component is finite and `> 0`. A scalar (`angle_deg`, `scale`) must be an `int`, `float`, numpy integer or numpy floating value, not `bool` or `numpy.bool_`, and finite. Every violation raises `INVALID_GEOMETRY_INPUT`. A first argument that should be a `ChemicalAsset` and is not raises `INVALID_GEOMETRY_INPUT`. |
| R11 | F11 | resolved | The `1e-12` Å tolerances of US3 hold in the stated test domain: every coordinate and origin in those tests has `|x| <= 50` Å. Docstrings state the tolerance as relative beyond it (about `1e-12 · max(1, max|x|)`); no test asserts outside the domain. |
| R12 | F12, F10(e) | resolved | **Numeric guard.** Every public `geom` function runs its arithmetic inside `numpy.errstate(all="raise")` and converts a `FloatingPointError` to `INVALID_GEOMETRY_INPUT` ("numeric overflow or invalid operation"); a non-finite output coordinate is reported the same way, never as `NON_FINITE_COORDINATE`. `tests/test_geom_transforms.py` and `tests/test_core_elements.py` each set `pytestmark = pytest.mark.filterwarnings("error")`; `pyproject.toml` gets no global filter. |
| R13 | F13 | resolved | **One index rule** (in `geom/_checks.py`), shared by every `geom` function: an index is a Python `int` or numpy integer, never `bool` or `numpy.bool_`; `0 <= i < n` (so `-1` is rejected, not wrapped); no repeats within one argument (measures included: `i, j, k` distinct); an explicitly given list must be non-empty (`None` means all atoms). Each violation raises `INVALID_ATOM_INDEX`. **Fixed check order** for every function: (1) asset or coordinate arguments, in signature order; (2) each index argument in signature order: type, then range, then repeats, then emptiness; (3) the other array and scalar arguments, in signature order (R10); (4) cross-argument lengths (`LENGTH_MISMATCH`); (5) pair count (< 3 pairs: `DEGENERATE_GEOMETRY`); (6) `CORE_MISMATCH`; (7) element data (`MISSING_ELEMENT_DATA`); (8) numeric degeneracy. Tests that pin a code on an input with two faults pin the earlier step. |
| R14 | F14 | resolved | (a) **Codes (D-14 amended):** append `INVALID_ATOM_INDEX`, `INVALID_GEOMETRY_INPUT`, `DEGENERATE_GEOMETRY`, `MISSING_ELEMENT_DATA`, `CORE_MISMATCH`, `INVALID_ELEMENT_DATA` (value = name), giving 22 members; reuse `LENGTH_MISMATCH` and `INVALID_ELEMENT`. (b) **Result invariants:** `core_rmsd` stays (the handoff names a "conserved-core RMSD"); a test pins `result.core_rmsd == result.alignment.rmsd`, `max(result.deviations) == result.alignment.max_deviation`, and `core_rmsd == sqrt(mean(d²))` within `1e-15` relative. `deviations` is documented as "Euclidean distance after alignment, per core pair, in pair order (Å)"; the scalar reading of "per-atom deviation vector" matches both consumers (Part C of the report). |
| R15 | F15 | resolved | **Wheel test** in `tests/test_core_elements.py`, in the default suite: `uv build --wheel --offline --out-dir <tmp_path>` (never `dist/`), then a subprocess `sys.executable -I -c` that puts the built wheel first on `sys.path`, imports `eta_chemkit.core.elements`, asserts its `__file__` lies inside the wheel, and checks `covalent_radius(6)` equals the CSV's C value. Skipped only when `uv` is not on `PATH`, with that reason. |
| R16 | F16 | resolved | (a) H2 is pinned: bonded at 0.741 Å, bonded at `threshold - 1e-6`, not bonded at `threshold + 1e-6`, where `threshold = 1.20 × 2 × covalent_radius("H")`. (b) Distances are computed in row blocks of `_BOND_BLOCK_ROWS = 256` (squared distances, no `(block, n, 3)` difference array), so extra memory is about `256 × n × 8` bytes; a test forces a block of 7 rows on a 300-atom pseudo-random asset (fixed seed) and compares with the direct full-matrix result. The 10⁴-atom run is informational: its time and `tracemalloc` peak go in the proof. |
| R17 | F17, Part B §1 | resolved | All four added to §6: no network from package or tests; no element data at import; `geom` is written fresh from this spec, and any code copied from Eta-RxnCat or Eta-TSOpt names its repository, path and commit in the commit message and the module header; no PDF path, page image or extracted paper text in a proof, NOTES or any tracked file. |

**Lore (PROPOSED, for TJ's approval with `/hyper-lore-approve`):** ADR-0010 (R1 data layout), ADR-0006 (R2 degeneracy criteria), ADR-0007 (R5 Kabsch degeneracy), ADR-0008 (R8 lazy load and `INVALID_ELEMENT_DATA`), ADR-0009 (R10, R12, R13 shared rules and fault order). ADR-0001, ADR-0002 and ADR-0005 (PROPOSED, `origin: agent`) are cited as context; no binding node exists.

Also from Part B §8: the draft's "import time does not regress by more than noise" is replaced by deterministic checks (R8's no-read-at-import test and slice 05's `eta_chemkit.geom not in sys.modules` after `import eta_chemkit`); the import time is recorded, informational only.

### 5.2 Blast radius

`python3 .agents/scripts/hyper_ledger.py impact --nodes asset,core` returns `["asset", "core", "io_xyz", "permutations"]`; `impact --files` over `core/elements.py, errors.py, frozen.py, __init__.py` and `src/eta_chemkit/__init__.py` returns `["core", "eta_chemkit"]` (draft §5.2, reproduced by the red team). `io_xyz` is touched through `elements` (F7): R7 keeps its behaviour.

- **Changed:** `core/elements.py` (C-1, `covalent_radius`), `core/errors.py` (codes), `core/__init__.py` (one export), `src/eta_chemkit/__init__.py` (version), `SOURCES.yml`, `CHANGELOG.md`, `tests/test_core_asset.py` (pinned code list).
- **Read, not changed:** `core/asset.py`, `core/frozen.py`, `core/io_xyz.py`.
- **New ledger nodes (not yet in the ledger; recorded by builder and auditor):** `geom` (Module, member of `eta_chemkit`); `transforms`, `alignment`, `mapping` (Atomic, implementing `geom`); `frozen`, `errors`, `elements` (Atomic, implementing `core`; C-2), the data file under `elements`. Edges: `errors → frozen`; `elements → errors`; `asset → elements`; `io_xyz → elements`; `transforms → asset, errors`; `alignment → transforms, asset, errors`; `mapping → alignment, elements, asset, errors`.

### 5.3 Execution checklist (slice order)

1. `01-errors-and-input-rules`: six codes, C-1, `geom/_checks.py` (R10, R12, R13), C-2 nodes for `frozen`, `errors`, `elements`. No data.
2. `02-transforms`: `transforms.py` (US1-US3). No data.
3. `03-alignment-and-core-overlay`: `alignment.py`, `map_conserved_core` in `mapping.py` (US4, US7). No data.
4. `04-covalent-radii-data`: the CSV, `SOURCES.yml`, `covalent_radius` (US5). **Precondition: TJ's F3 answer in the run record.**
5. `05-bond-inference-and-release`: `infer_bonds` (US6), exports, version, CHANGELOG, the full acceptance run.

Dependencies: 02 on 01; 03 on 02; 04 on 03 (an ordering dependency only: it keeps the data slice after every data-free slice, as the lead asked); 05 on 03 and 04. The lead dispatches one slice at a time.

**Expected replan on F3.** If TJ answers A, nothing changes. If B (a partial element list), slice 04's element list, its coverage check (R8) and the `MISSING_ELEMENT_DATA` range change, and slice 05's pinned molecules are re-checked against the shipped elements. If C (hold the data), slice 04 ships no CSV (or is dropped) and slice 05 is recompiled: whether `infer_bonds` ships without radii is then a decision for TJ. Slices 01-03 change in no case. A replan follows the resolve skill's Replan mode (new R-row, recompile unfinished slices only).

### 5.4 Signatures (from the handoff, types made exact)

```python
# geom/transforms.py
def centroid(coords: ChemicalAsset | ArrayLike, indices: Sequence[int] | None = None) -> np.ndarray
def translate(asset: ChemicalAsset, vector: ArrayLike) -> ChemicalAsset
def rotate_rodrigues(asset: ChemicalAsset, axis: ArrayLike, angle_deg: float,
                     origin: ArrayLike | None = None, subset: Sequence[int] | None = None) -> ChemicalAsset
def rotate_quaternion(asset: ChemicalAsset, quat_wxyz: ArrayLike, origin: ArrayLike | None = None,
                      subset: Sequence[int] | None = None) -> ChemicalAsset
def measure_distance(asset, i: int, j: int) -> float                    # Å
def measure_angle(asset, i: int, j: int, k: int) -> float               # degrees, [0, 180]
def measure_dihedral(asset, i: int, j: int, k: int, l: int) -> float    # degrees, (-180, 180]
# geom/alignment.py
def kabsch_align(mobile, reference, mobile_indices=None, ref_indices=None) -> tuple[ChemicalAsset, AlignmentResult]
# geom/mapping.py
def map_conserved_core(source, target, core_indices_source, core_indices_target) -> MappingResult
def infer_bonds(asset, scale: float = 1.20) -> tuple[Bond, ...]
# core/elements.py
def covalent_radius(element: str | int) -> float                        # Å
```

**Conventions (draft D-5 to D-7, D-10, D-11, D-13, D-17, D-18, unchanged):** indices 0-based (ADR-0005, PROPOSED, context). Rotation origin `None` = unweighted centroid of the rotated atoms (`subset` or all). Rotations are active and right-handed in degrees; Rodrigues `R = I + sinθ K + (1 - cosθ) K²` with a unit axis; quaternions `(w, x, y, z)` Hamilton, `v' = q v q*`, normalised; both build one 3×3 matrix and apply `x' = R (x - o) + o`. Kabsch: centred `P` (mobile), `Q` (reference), `H = PcᵀQc`, `U, S, Vᵀ = svd(H)`, `R = V diag(1, 1, d) Uᵀ`, `t = q̄ - R p̄`, every mobile atom `x' = R x + t`, RMSD from moved coordinates. `AlignmentResult` and `MappingResult` are `FrozenModel`s (ADR-0002, context): `AlignmentResult(rmsd, max_deviation, rotation_matrix: 3×3 tuple row-major, translation_vector: 3-tuple, n_pairs, degenerate)` with `rotation_array()` and `translation_array()` returning read-only copies; `MappingResult(aligned, core_pairs: tuple[(s, t)], deviations: tuple[float], core_rmsd, alignment)`. `infer_bonds` comparison inclusive, no lower cut-off. `eta_chemkit.geom` exports the ten functions and two models; top-level `eta_chemkit` re-exports nothing new; `covalent_radius` exported from `eta_chemkit.core`. Every function is pure; provenance passes through unchanged.

### 5.5 Dependencies and licence checks

No new runtime or development dependency: numpy, pydantic and the standard library. `uv run python -I tools/licence_gate.py` stays green and `uv.lock` should not change; if it does, every new or changed package is licence-checked (licence field and LICENSE only) before any of its code is read, and recorded in the proof.

## 6. Negative Constraints

- **DO NOT** ship any number not typed from Cordero 2008 Table 2 (no Wikidata, Pyykkö, RDKit, Eta-TSOpt table, memory or interpolation).
- **DO NOT** ship masses, vdW radii, Z 97-118 radii, the e.s.d. or `n` columns, or anything from CC BY-NC, CC BY-NC-ND or restricted sources.
- **DO NOT** guess a radius: an element without one raises `MISSING_ELEMENT_DATA`; there is no default radius.
- **DO NOT** commit either PDF, copy text or layout from the paper, or put a PDF path, a page image, extracted paper text or any home path in a tracked file, a slice proof or NOTES (R17).
- **DO NOT** list, search or glob the folder holding the PDFs or any `~` or `~/Documents` tree (the Eta_Scripts clean room); open the two files only by the exact paths in the run record.
- **DO NOT** reach the network from the package or the test suite; the Wikidata cross-check is a one-off by the builder (R17).
- **DO NOT** read the element data at import time (R8).
- **DO NOT** copy code from Eta-RxnCat or Eta-TSOpt without naming the repository, path and commit in the commit message and the module header (R17). Write, branch, commit, test or sync nothing there; read with `git -C <repo> show|log|ls-files` only. Do not read OIN-SMILES.
- **DO NOT** add a runtime or development dependency (SciPy, RDKit, networkx and so on are out).
- **DO NOT** let a reflection through: `det(R) = +1` always.
- **DO NOT** mutate an input asset or array, or return a writable view of an asset's data.
- **DO NOT** let a bare Python or numpy exception, or a numpy warning, escape a public function for a listed fault.
- **DO NOT** start slice 04 before TJ's F3 answer is in the run record.
- **DO NOT** edit `docs/handoff/`, promote anything into `tests/fixtures/`, or push.

## 7. Risks & Mitigation

| ID | Risk | Mitigation |
|---|---|---|
| R-1 | A typing error in one of 96 radii ships silently. | R9: two reads by different methods with per-row counts, the Wikidata check where it is a real check, and R8's range and coverage validation on load. |
| R-2 | ChemKit's bonds (Cordero × 1.20) differ from both consumers', so the v0.9.1 and v0.9.2 migrations change bond graphs. | Recorded for the migration milestones; `scale` is a parameter; R1 can take a Pyykkö column when a slice needs it. Accepted by design (handoff default 1.20); no parity chase in v0.2.0. |
| R-3 | The high-spin default (TJ, OPEN-3) adds bonds in low-spin complexes. | R1 keeps room for the l.s. rows as `is_default=false` data; the advisor's note (v0.4.0's validator should check low-spin complexes for extra bonds) is carried to the lead. |
| R-4 | Borderline distances and degenerate SVDs vary by platform. | Tests avoid knife edges (R16's ±1e-6); degenerate results are flagged and their free coordinates are unspecified (R5). macOS stays `unknown` until v0.9.0's CI matrix. |
| R-5 | The CSV is missing from the wheel. | R15's wheel test in the default suite. |
| R-6 | "Per-atom deviation vector" meant 3-vectors. | Scalars match both consumers (R14b); vectors can be added later, additively. |
| R-7 | The `SOURCES.yml` entry fails the data guard, or goes stale on a CSV edit. | R4's exact entry, `hyper_data.py validate`, and `git_oid` updated in the same commit as any CSV edit. If `own` fails validation, the builder stops and reports; it never picks another verdict. |
| R-8 | `infer_bonds` on 10⁴ atoms is slow or uses too much memory. | R16's blocked computation and its equality test; time and peak memory recorded (informational). |
| R-9 | F3: the EU database right covers the whole-column extraction, and the CSV becomes permanent public history once pushed. | Slice 04 waits for TJ's answer (row `qitem-20261229215559-120f8b53073c8179`); nothing is pushed without TJ's go; B or C triggers §5.3's expected replan of slices 04-05 only. |
| R-10 | C-1's fix changes what `read_xyz` accepts. | R7 strips leading zeros first; a test pins `"0006"` → `C`, directly and through `read_xyz`. |

## 8. Success Metrics

- `uv run pytest tests/test_geom_transforms.py` exits 0 and `uv run pytest` (whole suite) exits 0, counts recorded.
- The synthetic rigid motion gives `rmsd < 1e-10` Å; the mirror test gives `det(R) == +1.0` within `1e-12` and matches the Horn oracle within `1e-9` Å.
- `covalent_radius` returns a value for exactly Z 1-96, and the auditor's independent re-read agrees on 96/96 (method recorded, R9).
- `uv run python -I tools/licence_gate.py` exits 0; `pyproject.toml` `dependencies` unchanged (`pydantic>=2.6`, `numpy>=2.4.1`).
- `uv build` produces a wheel containing `eta_chemkit/core/data/element_data.csv` and `eta_chemkit/geom/`.
- `python3 .agents/scripts/hyper_data.py validate` exits 0 with the new entry.
- `import eta_chemkit` reads no element data and imports no `eta_chemkit.geom` (tested); import time and the 10⁴-atom `infer_bonds` time and peak memory are recorded (informational).

## Slices

<!-- BEGIN HACF GENERATED: slices -->
| id | slice | intent |
|---|---|---|
| OPR.0.2.0.1 | slices/01-errors-and-input-rules | Register the six v0.2.0 error codes, fix C-1 without changing what read_xyz accepts, and build geom/_checks.py, the one index rule, input rule and numeric guard every geom function uses. |
| OPR.0.2.0.2 | slices/02-transforms | Build geom/transforms.py: centroid, translation, Rodrigues and quaternion rotation, and distance, angle and dihedral measures with fixed units, signs and degeneracy criteria. |
| OPR.0.2.0.3 | slices/03-alignment-and-core-overlay | Build kabsch_align with a proper-rotation guard and degeneracy flag, and map_conserved_core, verified against an independent Horn-quaternion oracle. |
| OPR.0.2.0.4 | slices/04-covalent-radii-data | Type Cordero 2008 Table 2 covalent radii for Z 1-96 into a variant-keyed, cited CSV, register it in SOURCES.yml, and add a lazily loaded, validated covalent_radius; gated on the F3 answer from TJ. |
| OPR.0.2.0.5 | slices/05-bond-inference-and-release | Add infer_bonds on the shipped covalent radii with a blocked distance computation, then finish v0.2.0: exports, version, CHANGELOG and the full acceptance and release-gate run. |
<!-- END HACF GENERATED: slices -->

## Status

- compiled
