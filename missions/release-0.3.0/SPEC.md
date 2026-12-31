---
id: OPR.0.3.0
mission: release-0.3.0
stage: wip
verified: "2026-12-30 against scaffold (hyper_scope mission create)"
created: "2026-12-30"
intent: "Add eta_chemkit.geom zmatrix and ring_scan: a clean-room XYZ <-> Z-matrix round trip with a collinearity guard, focus-first and double-ended Z-matrix builders, a ring-cut selector that never cuts a protected TS partial bond, and bond, angle and dihedral scans whose frames keep the original atom numbering and report ring-closure distance, delta and seam warnings."
depends_on: []
hacf_schema: 1
hacf_type: SuperPRD
hacf_status: compiled
node_id: null
lore_refs: [ADR-0001, ADR-0002, ADR-0005, ADR-0006, ADR-0009, ADR-0011, ADR-0012, ADR-0013, ADR-0014, ADR-0015, ADR-0016, ADR-0017]
hacf_source: {draft: spec/active/Draft_PRD.md}
---

# SuperPRD: v0.3.0 Z-Matrix & Ring/Macrocycle Internal-Coordinate Scan Engine

## Intent

Add `eta_chemkit.geom.zmatrix` and `eta_chemkit.geom.ring_scan` on top of v0.2.0: a clean-room XYZ <-> Z-matrix round trip with a collinearity guard, focus-first and double-ended Z-matrix builders, a ring-cut selector that never cuts a protected TS partial bond, and bond, angle and dihedral scans whose frames keep the original atom numbering and report the ring-closure distance, its delta and seam warnings.

## 1. Introduction & Goals

**Problem.** Eta-RxnCat and Eta-TSOpt both need to drive one internal coordinate inside a molecule: stretch a forming bond, open an angle, or turn a dihedral, including inside 5- and 6-membered rings and macrocycles, and they need the original atom numbering back on every frame. Neither has a Z-matrix or ring-scan module (architect's search at `3cd081c` and `56a8b81`), so v0.3.0 sets the contract and reproduces none. A naive Z-matrix edit inside a ring tears the ring closure without saying so, moves a long lever arm, or renumbers atoms. TJ's direction (12-30) is that ChemKit will later take over scan and geometry work from both repositories; v0.3.0's API is free of their current call sites, and that takeover is planning only, not this mission.

**Solution overview.** Pure numpy plus `eta_chemkit.core`, no new dependency:
- `geom/zmatrix.py`: `ZMatrixRow`, `xyz_to_zmatrix`, `zmatrix_to_xyz`, the collinearity guard and one shared reference-frame predicate (R4).
- `geom/_graph.py` (private): bond-graph construction and normalisation (R17), bridges and blocks (iterative, R10), graph distance, the metal set, the minimal stereocentre (R7), the cut ranking (R12), `select_ring_cut_bond`, the scan cut loop (R3) and the builder forest cut (R2).
- `geom/ring_scan.py`: `build_focused_zmatrix`, `build_double_ended_zmatrix`, `scan_bond`, `scan_angle`, `scan_dihedral`, and the models `ScanZMatrix`, `RingClosure`, `ScanFrame`; it re-exports `select_ring_cut_bond`.
- `tests/_geometry_builders.py`: the project's own analytic fixtures; `tools/build_scan_fixtures.py`: the Q-1 B generator, which also normalises a pinned allow-list of Eta-TSOpt-computed structures into candidates (R1).

**Audience.** Eta-TSOpt (scans around TS partial bonds) and Eta-RxnCat (conformer and ring work) at their migrations (v0.9.1, v0.9.2); agents writing CodeMode scripts; v0.4.0, which reuses `_graph.py`. ChemKit reads those two repositories and never writes to them.

**Inputs (read-only):** `docs/handoff/v0.3.0.md`, `docs/handoff/Eta-ChemKit_Master_Handoff.md`, `docs/Living_Master_Plan.md`, `missions/release-0.2.0/SPEC.md` and `NOTES.md`, `src/eta_chemkit/core/`, `src/eta_chemkit/geom/`, `CHANGELOG.md`, `lore/MAP.md`, the run record's `## Answers`.

## 2. Confidence Mandate

**Score: 9/10.** The handoff fixes the modules, signatures, `ScanFrame` fields and three acceptance criteria. The architect's D-1..D-14 stand except where a resolution in §5.1 changes them; each of the red team's F1-F17 (and every Part B item) has a recorded resolution there, and each slice restates what it needs. Nothing is open for TJ. The one point short of 10: the Eta-TSOpt candidates' exact contents (atom counts, whether a protected-bond record exists beside each) are known only from the lead's survey of commit messages; slice 05 verifies them at the pinned commit and drops a candidate that fails a check (R1), which changes no other slice.

**Settled (quoted; do not re-ask).**
- **v0.3.0 go.** TJ: "1" (advisor relay, row `qitem-20261230184104-712adaa5aea62759`, 12-30 18:41Z), to "start v0.3.0 (Z-Matrix and ring scan engine) now, on the normal release rule, which pushes to the public repo only after its gate passes". Push permission (Q3 "A") covers v0.3.0 only.
- **Q-1, fixture files: B.** TJ: "Chemkit B" (advisor relay, row `qitem-20261230192222-850783651fb6f2a0`, 12-30 19:22Z; question row `qitem-20261230184923-fe016a60f9ae3850`). Tests use the in-code builders; a project generator also writes the XYZ files to `tests/candidate_outputs/` for TJ to promote; **the release does not wait for promotion**; after promotion a test checks the files still match.
- **TSOpt test geometries.** TJ, verbatim (advisor relay, row `qitem-20261230192356-851a04d59b384ca8`, 12-30 19:23Z): "I'm sure you can grab some structures from TS-opt that uses transition state opt, TS-opt, not PS, TS. TS. And because it was doing a lot of scans and other things that really I'd like CamKit to take over for that repo, as well as the reaction cat repo." Advisor reading: structures Eta-TSOpt itself computed, inside Q-1 = B; nothing from a third-party dataset or its labels, nothing from OIN held-out data, nothing from `Eta_Scripts`; read-only on eta-tsopt. Carried out by R1.
- **P-2 (lead ruling, not TJ's).** "A": exclude every held-out path in eta-tsopt (OIN fence ruling, relayed 12-30, same row), and also `benchmarks/sets/**` and anything Transition1x-derived.
- **P-1 (resolver, derived).** "A": metal and stereocentre ends are a preference with a `CUT_BOND_FALLBACK` warning; only protected bonds are never cut. Derived from the handoff's acceptance line, which makes only "Protected TS partial bonds ... never selected"; its module text says the selector chooses the farthest bond "while avoiding" the three kinds, and B would make every metallacycle unscannable. Not asked.
- **Stop line.** 90% weekly until 2027-01-03 02:00Z, then 80% (row `qitem-20261228073009-6a915e5e4cfb74b8`).
- **Boundaries.** MIT, Apache-2.0 or BSD only plus TJ's named exceptions; "Zero RDKit or ASE required" (handoff); never `Eta_Scripts`; OIN-SMILES on hold.

**Determinism.** Every v0.3.0 output is deterministic. No random number generator is used anywhere, tests included: jitter and shuffled orders come from project-owned formulas (R9). The only files routed to `tests/candidate_outputs/` are the generator's deterministic outputs of Q-1 B (builder XYZ files and normalised TSOpt structures), routed there because promotion is TJ's.

## 3. Scope

### In scope
- `src/eta_chemkit/geom/zmatrix.py`, `_graph.py`, `ring_scan.py` (new); `geom/__init__.py` exports (R14: 24 names).
- `core/errors.py`: six new codes (R13), 28 in all; the pinned code list in `tests/test_core_asset.py` updated.
- **C-3** (v0.2.0 NOTES, the R12/R2 conflict), fixed at the root (R11): `numeric_guard` stops trapping underflow, and the measures use scaled norms.
- Tests: `tests/test_zmatrix_ring_scan.py` (the handoff's file), `tests/test_geom_graph.py`, `tests/test_scan_fixtures.py`, `tests/_geometry_builders.py`.
- Q-1 B: `tools/build_scan_fixtures.py` writing to `tests/candidate_outputs/<slice id>/` (builder fixtures, plus pinned Eta-TSOpt candidates when a repository path is given), a manifest, and a promoted-file test that skips until TJ promotes and fails on a partial set (R1, R9).
- `__version__ = "0.3.0"`, `CHANGELOG.md` `[0.3.0]` (with C-3 and the guard change under "Changed"), and the ROADMAP Built/Planned move at release (scribe and lead).
- Ledger nodes `zmatrix`, `graph`, `ring_scan` (Atomic, implementing `geom`), recorded by the builders.
- Release gates (carried): licence gate green, `pyproject.toml` `dependencies` unchanged, every test through the host heavy-job lane.

### Out of scope (v0.3.0)
- Clash and overlap detection, seam relaxation, pre-flight validation (v0.4.0). v0.3.0 only reports the ring closure.
- Full stereochemistry (CIP, R/S, pseudo-asymmetric centres, ring cis/trans, E/Z, 3-coordinate N, P, S).
- Bond orders, aromaticity, SSSR.
- 2D or coupled scans, relaxed scans, engine calls (v0.5.0).
- A Gaussian- or ORCA-format Z-matrix reader or writer.
- Radians, bohr, periodic systems; re-exports from top-level `eta_chemkit`; a public `is_metal` or stereocentre API.
- Element data changes.
- Any write in Eta-RxnCat or Eta-TSOpt; any read of OIN-SMILES; any `Eta_Scripts` access; the off-limits Eta-TSOpt paths of R1.
- Committing anything under `tests/candidate_outputs/`, and the `SOURCES.yml` entries for promoted files (those belong to the commit that adds promoted files, after TJ promotes; R9).
- The Living Master Plan; the v0.2.0 CHANGELOG section.

## 4. User Stories (Atomic)

- **US1 (P0).** As a scan builder, I want an asset turned into Z-matrix rows in a chosen order, and back. *Acceptance:* `xyz_to_zmatrix(asset, order)` returns one `ZMatrixRow` per atom in `order` (default `0..n-1`), references by R15. `zmatrix_to_xyz(rows, charge, multiplicity)` puts atom `row.atom_idx` at index `row.atom_idx`. **Round trip (handoff):** after `kabsch_align` onto the input, RMSD and maximum deviation are each `< 1e-6` Å on every builder fixture (linear chain, branched, cyclic, macrocyclic, metallacycle, the linear set and the near-linear set), for the default order and for the project's shuffled order (R9). Symbols and atomic numbers equal.
- **US2 (P0).** As a caller with linear fragments, I want the Z-matrix to stay defined. *Acceptance:* **Collinearity guard (handoff):** an angle `< 1.0°` or `> 179.0°` is never chosen when a candidate inside `[1.0, 179.0]` exists, for the angle and for the dihedral reference triple (R15). Without one, the fixed fallback of R15 applies, writer and reader share one frame predicate (R4), and the round trip holds for exactly collinear acetylene, CO2, diacetylene plus a bent CH3, and for chains bent by 0.3°, 0.8° and 0.01°.
- **US3 (P0).** As a caller, I want malformed rows rejected with a structured error. *Acceptance:* Each row fault of R14 raises `INVALID_ZMATRIX` naming the row: per-row faults at `ZMatrixRow` construction (a before-validator), cross-row faults in `zmatrix_to_xyz`. No Pydantic `ValidationError` or bare exception escapes for a listed fault.
- **US4 (P0).** As Eta-TSOpt, I want the focus atoms first and my numbering back. *Acceptance:* `build_focused_zmatrix(asset, focus)` returns a `ScanZMatrix` whose `permutation` is `IndexPermutation.from_front_focus(n, focus)`, rows in work numbering with `focus[m]` at row `m` and the chain references of R8. `permutation.invert(zmatrix_to_xyz(rows))` reproduces the input within `1e-6` Å after Kabsch. `cut_bonds` (original numbering) are the forest cut of R2 and never hold a protected bond.
- **US5 (P0).** As a scan builder, I want a Z-matrix rooted at the central bond. *Acceptance:* `build_double_ended_zmatrix(asset, center_atoms=(i,j,k,l))` has rows `j, k, i, l`, then both sides breadth-first (R8). The `l` row's `dihedral_deg` equals `measure_dihedral(i,j,k,l)` within `1e-9`; when that measure raises, the builder raises `DEGENERATE_GEOMETRY`. Same round trip and `cut_bonds` rules as US4.
- **US6 (P0).** As Eta-TSOpt, I want the ring cut far from the action and never on a TS partial bond. *Acceptance:* `select_ring_cut_bond` follows R3 and R12. **Handoff criterion, asserted on outputs:** no protected bond appears in any `select_ring_cut_bond` result, any `ScanZMatrix.cut_bonds` or any `ScanFrame.cut_bonds`, tested by protecting each ring bond of every ring fixture in turn, and on the TS-like fixture including a bond scan along one protected partial bond (R2). Protected bonds alone forming a cycle, or no unprotected candidate, raise `NO_CUTTABLE_BOND`. Tier and fallback behaviour is exercised by the metallacycle, 1,2-dimethylcyclohexane and forced-fallback fixtures (R5). Pinned picks: cyclohexane dihedral `(0,1,2,3)` cuts `(4,5)`; the stereocentre-at-4 case of R12 cuts `(4,5)` with `CUT_BOND_FALLBACK`; the 12-crown-4 pick and the decalin cut set are pinned in tests.
- **US7 (P0).** As a caller, I want bond, angle and dihedral scans that keep my numbering. *Acceptance:* `scan_bond`, `scan_angle`, `scan_dihedral` return one `ScanFrame` per target, in target order, following D-3 as amended by R3 and R6. Each frame's measured coordinate equals its `target_value` within `1e-9` (dihedrals by wrapped difference, R16). **Every frame (handoff):** `symbols`, `atomic_numbers`, `bonds`, `atom_map_ids`, `charge`, `multiplicity`, `provenance` equal the input exactly; each atom matches the rigid-motion prediction within `1e-9` Å; every distance inside each moving set and the fixed set is preserved within `1e-9` Å.
- **US8 (P0).** As a downstream relaxer, I want to know where the ring was opened. *Acceptance:* On the `(8, 14, 16, 2)` fixture (the 18-ring under a literal pinned permutation) and every ring fixture, each frame reports `cut_bonds` (the set of R3 as amended by R19: fewest cuts), one `RingClosure` per cut, and `ring_closure_distance` and `ring_closure_delta` for the cut with the largest `|delta|`. Acyclic: `None`, `None`, `()`. Each cut adds one `RING_CLOSURE_STRAIN` payload; a tier 1-3 cut adds `CUT_BOND_FALLBACK`; a supplied graph that isolates an atom adds `ISOLATED_ATOM` (R6).
- **US9 (P0).** As an agent, I want structured failures only. *Acceptance:* No bare Python or numpy exception, Pydantic error or numpy warning escapes a public function of the new modules for any listed fault; graph code is iterative, and a 5,000-atom ring and chain run through `_graph.py` without `RecursionError` (R10). Test files set `pytestmark = pytest.mark.filterwarnings("error")`.
- **US10 (P1).** As a v0.2.0 caller, I want R2 and R12 to agree (C-3). *Acceptance:* An angle or dihedral with an arm below `MIN_ARM_LENGTH` raises `DEGENERATE_GEOMETRY` for the pinned coordinates `(0,0,0)`, `(1e-160,0,0)`, `(0,1e-160,0)`, `(1e-160,1e-160,0)`; `measure_distance` of the first two returns `1e-160` within relative `1e-12`, no error. Overflow and invalid operations still raise `INVALID_GEOMETRY_INPUT`. Every other v0.2.0 test passes unchanged.

## 5. Technical Specifications

### 5.1 Resolutions (one per red-team finding)

The architect's D-1..D-14 (`hacf_source.draft`; the drafts are preserved outside the repository) stand except where a resolution below changes them. The red team report's Part B raised, beyond F1-F17, only the items folded into R18. Every outcome below is **resolved** or **out of scope**; none is "accepted", so no risk waits on the person.

| ID | Finding | Outcome | Resolution |
|---|---|---|---|
| R1 | F1 (high) + P-2 | resolved | **D-11 and Negative Constraint 6 amended:** fixture coordinates are the project's own (builders) **or** structures Eta-TSOpt computed, under (a)-(f). (a) **Allow-list at pinned commit `56a8b81`** (eta-tsopt, MIT, Thomas J. L. Mustard): `research/cores/v0.6.0/diels_alder_c6_4plus2_v1/ts.xyz` (Diels-Alder TS), `research/cores/v0.7.0/measure-2r/pd_oa_arcl/scan.xyz` (first frame only; aryl ring + Pd), `research/priors/own/sn2_cl_ch3cl/ts.xyz`, `tests/fixtures/pyscf_sn2/ts.xyz`. A candidate is kept only if, at that commit, eta-tsopt's `SOURCES.yml` gives its path the verdict `own` (or a glob covering it does) and its path matches none of: `*heldout*`, `benchmarks/**`, `research/cores/v0.7.0/heldout*`, any `restricted/` entry, `src/eta_tsopt/library/data/**`, `tests/data/eta_contract*`, or anything whose commit message or SOURCES entry names Transition1x. A failing candidate is dropped and the proof says why; nothing outside the list is read. (b) **Read only** through `git -C <repo> show 56a8b81:<path>` (and `git -C <repo> show 56a8b81:SOURCES.yml`, `git -C <repo> log --format=%B -1 56a8b81 -- <path>`); `<repo>` comes from `--tsopt-repo` or `ETA_TSOPT_REPO`, never a tracked path; absent both, the TSOpt part is skipped with a printed note; a given path that is not a git repository or lacks the commit exits 2 naming the fault. (c) **Sidecar** `<name>.provenance.json` per candidate: `repository: "https://github.com/tjmustard/Eta-TSOpt"`, `path`, `commit`, `blob` (the `git rev-parse 56a8b81:<path>` oid), `tsopt_sources_verdict`, `licence: "MIT"`, `frame` (0 for scan.xyz), `protected_bonds`. (d) **Normalised** to ChemKit's XYZ dialect (ADR-0003, context) by a minimal reader in the generator (count line, comment, `symbol x y z` lines) into a `ChemicalAsset`, then `write_xyz`. (e) **Protected bonds** come only from an eta-tsopt record at the same commit beside the structure that names the partial bonds; if none exists, `protected_bonds: null`, and the candidate is not used for the protected-bond property (the in-code TS-like fixture covers US6). (f) **After promotion**, `tests/test_scan_fixtures.py` runs the US1 round trip on every promoted TSOpt file and the US6 property on those whose sidecar names protected bonds. The commit that copies promoted files names source repository, path and commit (attribution rule). |
| R2 | F2 (high) | resolved | **The builders' spanning forest contains every protected bond.** Builder cut (`_graph.forest_cut`): start from G (R17); while G has a cycle, the candidates are its non-bridge edges that are not protected and do not join two atoms adjacent in `focus`/`center_atoms`; cut the best by R12's key (distance measured to the focus atoms), recompute bridges, repeat (at most `|E|` rounds). A cycle left with no candidate raises `NO_CUTTABLE_BOND` (message names the protected or excluded bonds on it). So `ScanZMatrix.cut_bonds` = every ring-opening needed for a tree, while `ScanFrame.cut_bonds` = only the cuts that separate the scan's sides (R3); both are documented and neither ever holds a protected bond. The property is asserted on outputs (US6), including a bond scan along one protected partial bond of the TS-like fixture (the pivot itself is scanned, not cut). |
| R3 | F3 (high) | resolved | **Scan cut loop (`_graph.scan_sides`), computed once from the input (R6).** Let `G` be R17's graph; ends and pivot: bond `(i,j)` → ends `i, j`, remove edge `i-j`; angle `(i,j,k)` → ends `i, k`, remove vertex `j`; dihedral `(i,j,k,l)` → ends `j, k`, remove edge `j-k`. A pivot edge not in `G` is added virtually first (and is then removed, so it only matters for distances). Loop on the current graph `H`: (1) if the ends are disconnected in `H`, stop; (2) recompute the blocks of `H` (bridges count as one-edge blocks) and the block-cut-tree path between the ends; the candidates are the edges of the blocks on that path that are not protected, not already cut, and do not join two atoms adjacent in the scan tuple; (3) none → `NO_CUTTABLE_BOND`; (4) cut the best by R12's key (distances in `G` with the virtual pivot, to the scan's atoms); at most `|E(G)|` rounds. **Minimality pass:** for each cut in reverse cutting order, restore it if the ends stay disconnected without it. `A` is the component of the first end, `B` of the second; every other atom (including atoms attached only through an angle scan's `j`) is fixed, in both modes. Then the side check: a bond scan needs `i ∈ A, j ∈ B`; an angle `i ∈ A, k ∈ B` (`j` fixed); a dihedral `i, j ∈ A` and `k, l ∈ B`; otherwise `INVALID_SCAN_DEFINITION` (R13). Pinned: norbornane needs two cuts; decalin with the dihedral pivot in ring A cuts only ring-A bonds, and its exact cut set is pinned. |
| R4 | F4 (high) | resolved | **One frame predicate, shared by writer and reader** (`zmatrix._frame`): for a reference triple `(a, b, c)` (dihedral_ref, angle_ref, bond_ref), with arms scaled by their largest component, the relative bend sine `s = ‖u × v‖/(‖u‖‖v‖)`, `u = x_a - x_b`, `v = x_c - x_b`. If `s >= ZMATRIX_FRAME_MIN_SIN = 1e-9`, the frame is the real plane and the writer stores the true dihedral by the `measure_dihedral` formula (atan2 form, without its `1e-3` raise; computed in `zmatrix.py`); otherwise the reader uses the fixed perpendicular (`+x`, or `+y` when the axis is within 1° of `x`) and the writer stores `0.0`. Below `1e-9` the earlier atoms deviate from a line by at most about `1e-9` times their extent (below `1e-7` Å for `|x| <= 50` Å), so either branch stays well inside `1e-6` Å. The linear set is built exactly collinear, and the near-linear set (0.3°, 0.8° and 0.01° bends: the red team's measured cases plus one below `measure_dihedral`'s `1e-3` sine) is built exactly to its bend; neither is jittered (a 0.01 Å jitter would swamp a 0.01° bend), and both must pass. R-1 is reworded accordingly. |
| R5 | F5 (high) | resolved | **New fixtures and graph-only tests.** Builders add: cis-1,2-dimethylcyclohexane (D-7 flags ring C1 and C2); a nickelacyclopentane, `Ni(CH2)4` with two PH3 ligands (metal tier; the builder test asserts `infer_bonds` gives exactly the intended graph); a forced-fallback ring: 1-fluoro-3-methylcyclohexane numbered so that F sits on ring atom 2 and CH3 on ring atom 4 (D-7 flags ring atoms 2 and 4; for dihedral `(0,1,2,3)` the only candidate not touching a target atom is `(4,5)`, so the pick carries `CUT_BOND_FALLBACK`). `tests/test_geom_graph.py` also tests tiers, distance ranking and the metal set through `bonds=` on hand-written graphs. Eta-TSOpt's Pd structure adds coverage only after promotion and gates nothing. |
| R6 | F6 (high) | resolved | **G, cuts, A and B are computed once from the input asset** and used for every frame; frames never re-infer bonds. **`bonds=()` (explicitly empty) raises `INVALID_GEOMETRY_INPUT`** ("pass None to use asset.bonds or inference"). When G comes from a supplied `bonds` or from `asset.bonds` and leaves any atom with degree 0 in an asset of `n >= 2`, every frame carries one `ISOLATED_ATOM` `"WARNING"` naming those atoms (an inferred G's isolated atom, such as a counter-ion, is physical and gives no warning). |
| R7 | F7 | resolved | **D-7 on the covalent graph:** computed on G minus the protected and virtual edges. Colour refinement: seed colour = rank of the atomic number among the distinct atomic numbers; each round, signature = `(colour, sorted tuple of neighbour colours)`, new colour = rank of the signature in the sorted list of distinct signatures; stop when the number of colours does not grow (at most `n` rounds). A stereocentre is a non-metal with exactly four neighbours of pairwise distinct final colours. The docstring states that 1-WL can miss real centres (equal colours need not mean equivalence), beside R-3. |
| R8 | F8 | resolved | **Focus and centre rows.** Non-bonded focus or centre atoms are allowed (they are coordinates, not a chain). Focused: row `m` (`m < len(focus)`) has `bond_ref = focus[m-1]`, `angle_ref = focus[m-2]`, `dihedral_ref = focus[m-3]` where defined, with **no guard override**: if the needed angle has an arm below `MIN_ARM_LENGTH`, or the dihedral triple's frame is undefined under R4, raise `DEGENERATE_GEOMETRY`. Double-ended: rows `j, k, i, l` with `k: (j)`, `i: (j, k)`, `l: (k, j, i)`; `l`'s dihedral is `measure_dihedral(i,j,k,l)` and if that measure raises, the builder raises. Later rows: breadth-first over the forest of R2 from all root rows, ordered by `(layer, parent row, original index)`; `bond_ref` = tree parent; `angle_ref` and `dihedral_ref` come first from the parent's own `bond_ref` then `angle_ref`, then the **parent's** placed neighbours in G in row order, then all placed atoms by `(distance to the parent, row)`, each passing the guard of R15, with R15's fallback. A component with no root is attached to the placed atom nearest any of its atoms (ties by row, then original index), as a geometric reference only. |
| R9 | F9 | resolved | (a) A test runs the generator into `tmp_path` (builder part) and compares every file with the builders numerically. (b) The generator writes `MANIFEST.json` (names only); the test module pins the expected builder fixture names. `tests/fixtures/scan/` absent: skip; present: every pinned name must exist (a partial set fails), each compared to the builder within `1e-9` Å after parsing (never bytes); promoted TSOpt files run R1(f). (c) No numpy `Generator`: jitter for coordinate component `m` (0-based over the flattened `(n,3)` array) is `0.01 · (2·frac((m+1)·0.6180339887498949) − 1)` Å; the shuffled order sorts `range(n)` by `((a·7919) mod n, a)`. (d) The `SOURCES.yml` entries for promoted files (builder files `verdict: own`; TSOpt files `verdict: own` with repository, path and commit) are written in the commit that adds them, after TJ promotes; not in v0.3.0. (e) Candidates are never committed: slice 05 adds `tests/candidate_outputs/OPR.0.3.0.*/` to `.gitignore` outside the HACF managed block, and seats stage explicit paths only. |
| R10 | F10 | resolved | **No recursion in graph code**: bridges and blocks by an iterative DFS (explicit stack), BFS for distances and components. A test builds a 5,000-atom ring and a 5,000-atom chain through `bonds=` and runs `select_ring_cut_bond`, `forest_cut` and `scan_sides`; a 2,000-atom ring dihedral scan of 3 frames runs end to end. Times are recorded in the proof (no budget asserted: the host lane's load varies). |
| R11 | F11 | resolved | **Root fix:** `numeric_guard()` uses `np.errstate(over="raise", invalid="raise", divide="raise", under="ignore")`; underflow flushes to zero or subnormal silently, so a 1e-160 arm has norm below `MIN_ARM_LENGTH` and raises `DEGENERATE_GEOMETRY`, as R2 of v0.2.0 says. Arm lengths in `measure_angle`/`measure_dihedral` and `measure_distance` use the scaled norm `m · ‖u/m‖` (`m = max|u|`, 0 when `m = 0`) so the reported distance is accurate. The claim "behaviour changes only for underflow inputs" is established by the whole v0.2.0 suite passing unchanged plus US10's pins. Overflow and invalid still raise `INVALID_GEOMETRY_INPUT`. ADR-0009 (context, PROPOSED) is affected; a new PROPOSED decision records it. |
| R12 | F12 | resolved | **Ranking key** (shared by `select_ring_cut_bond`, R2 and R3), smallest first: `(touches_target, tier, −distance, i, j)`. `touches_target` is 1 if either end is one of the scan's or caller's target atoms (so a seam lands on a target atom only when nothing else is left); `tier` is D-5's 0-3 (metal from D-6, stereocentre from R7); `distance` is the fewest hops in G (with the virtual pivot) from either end to any target atom. This reads the handoff's "farthest ... while avoiding" as avoidance first. Pinned: R5's 1-fluoro-3-methylcyclohexane (stereocentres at ring atoms 2 and 4), dihedral `(0,1,2,3)`: `(4,5)` is chosen with `CUT_BOND_FALLBACK` (stereocentre); plain cyclohexane `(0,1,2,3)` cuts `(4,5)` at tier 0. |
| R13 | F13 | resolved | **Six new codes** (value = name), 28 in all: `INVALID_ZMATRIX`, `NO_CUTTABLE_BOND`, `INVALID_SCAN_DEFINITION`, `RING_CLOSURE_STRAIN` (warning payload), `CUT_BOND_FALLBACK` (warning payload), `ISOLATED_ATOM` (warning payload). `NO_CUTTABLE_BOND` means only "connected sides or a cycle remain and every candidate is protected or excluded"; its `suggested_fix` names the protected/excluded bonds. `select_ring_cut_bond` on targets in no ring also raises `NO_CUTTABLE_BOND` with `expected_range="target atoms on a ring"` and a `suggested_fix` saying no cut is needed; both texts are pinned. `INVALID_SCAN_DEFINITION` is the side-check failure of R3 (nothing to do with cutting). |
| R14 | F14 | resolved | **Per-row checks in a `ZMatrixRow` before-validator** that raises `ChemKitError(INVALID_ZMATRIX)` (the ADR-0001 pattern): `atom_idx` and each `*_ref` an `int` (not `bool`) `>= 0` or (refs) `None`; numerics `int`/`float`, not `bool`, finite; `bond_len >= MIN_ARM_LENGTH`; `angle_deg` finite and in `[0, 180]`; each `(ref, value)` pair both `None` or both set; the refs present form a prefix (bond, then angle, then dihedral); refs distinct from each other and from `atom_idx`; unknown field. `zmatrix_to_xyz` checks cross-row faults: empty list; `atom_idx` set not exactly `0..n-1`; the reference count not `min(row position, 3)`; a reference that is not an earlier row's `atom_idx`. An unknown symbol raises `INVALID_ELEMENT` through `ChemicalAsset`. |
| R15 | F15 | resolved | **Plain `xyz_to_zmatrix` reference order.** `bond_ref`: the earlier row atom nearest the atom (ties: earliest row). `angle_ref`: among earlier rows other than `bond_ref`, sorted by `(distance to bond_ref, row)`, the first with `angle(atom, bond_ref, cand)` in `[1.0, 179.0]`; fallback: the one with the smallest `|angle − 90|`, ties by the same sort. `dihedral_ref`: among earlier rows other than `bond_ref` and `angle_ref`, sorted by `(distance to angle_ref, row)`, the first with `angle(bond_ref, angle_ref, cand)` in `[1.0, 179.0]`; fallback: the largest bend sine at `angle_ref`, ties by the same sort; the stored dihedral then follows R4. |
| R16 | F16 | resolved | Dihedral comparisons in tests and in the scan's own target check use the wrapped difference `abs(((m − t + 180) % 360) − 180)`. |
| R17 | F17 | resolved | **Normalisation** (`_graph.normalise_pairs`): each item is a `Bond` or a 2-sequence of `int` (not `bool`); a pair is sorted to `(min, max)`; `i == j` or a malformed item raises `INVALID_BOND`; an index outside `0..n-1` raises `INVALID_ATOM_INDEX`; `Bond.order` is ignored; duplicates collapse. G = (`bonds` if not `None`, else `asset.bonds` if not empty, else `infer_bonds(asset)`) ∪ `protected_bonds`. A protected pair equal to the scan pivot is allowed: the pivot is scanned, never cut. A protected pair duplicating a `bonds` entry is one edge, protected. |
| R18 | Part B items | resolved | §1: the API is free of Eta-TSOpt/Eta-RxnCat call sites (the architect's search; the takeover is planning only). §3: `tools/` ships in the sdist (hatch's default) and never in the wheel (`packages = ["src/eta_chemkit"]`); the generator covers the TSOpt candidates (R1). CHANGELOG lists C-3 and the guard change under "Changed". §4: US1's order, US8's permutation and US10's coordinates are literal in the tests (R9, US10). §5: an angle scan leaves `j`'s other substituents fixed; spectators stay fixed in both modes; graph distance uses G with the virtual pivot (R3). The `scan_bond` docstring says that scanning one partial bond of a Diels-Alder-like TS with the other protected may cut a covalent bond at tier 0, which is legal and reported. §5.2: `_graph.py` builds G and calls `infer_bonds`, so the edges are `graph → mapping, asset, errors`. §6-§8: folded into §6, §7 and §8 below. |
| R19 | Replan before slice 04: audit of OPR.0.3.0.3 (`slices/03-graph-and-cut-selection/proof/02-qa.md`) | resolved | **Fewest seams first (amends R3's steps 2-4 and narrows R12).** R3's greedy loop is only inclusion-minimal and can open a ring the scan does not need: on `trans_decalin`, dihedral `(6,7,8,9)` cuts `(2,3)` and `(0,5)` and opens ring A, while the bridge `(0,9)` or `(5,6)` alone separates the ends. That moves half the molecule and strains a ring nobody scanned, the "long lever arm" of §1, so "minimal" in R3 and US8 is read as fewest cuts. **Rule:** on `H0` (G with the pivot edge, or the angle's vertex `j`, removed), take the blocks on the block-cut-tree path between the ends, in path order; each has an entry and an exit vertex (the ends or the cut vertices between blocks). Separating one block's entry from its exit separates the ends, so each block is tried alone: R3's greedy loop over that block's usable edges only (not protected, not joining two atoms adjacent in the scan tuple), cutting the best by R12's key until entry and exit are apart within the block, then R3's minimality pass on that block's cuts. A block whose usable edges cannot separate them drops out. The scan's cut set is the surviving block set with the fewest cuts; ties by the sorted tuple of the cuts' R12 keys, smallest first. No surviving block raises `NO_CUTTABLE_BOND` naming the protected and excluded edges on the path. So a usable bridge on the path always beats cutting a ring block, even when it touches a scan atom: R12's `touches_target` now orders cuts of equal count only; a tier 1-3 bridge still carries `CUT_BOND_FALLBACK`. Inside one block the set is inclusion-minimal, not proven minimum for cage blocks (the docstring says so; v0.3.0's fixtures are mono- and bicyclic). `select_ring_cut_bond(..., pivot=)` returns the smallest-key cut of that chosen set (for a bridge it now separates the pivot atoms alone); the selector without `pivot`, `forest_cut` (R2), R3's ends, sides, fixed set and side check are unchanged. **Pins:** `trans_decalin` `(6,7,8,9)` becomes `((0,9), 0)`; the fused 6+5 graph of `test_select_with_pivot_returns_the_first_cut_of_the_scan_loop` (pivot `(2,3)`) becomes `(0,1)` for the selector and `((0,1), 0)` for `scan_sides`; norbornane `((0,6),0),((4,5),0)`, cyclohexane, the decalin ring-A `((4,5),0)` and fusion-bond `((2,3),0),((7,8),0)` pins hold. **Where:** slice 04, as its item 0, before the scans that consume it (it now touches `_graph.py` and `tests/test_geom_graph.py`); no new slice, since the change is one function and its pins and slice 04 is its first consumer. Resolver-derived from §1 and R3's own word "minimal"; not asked. |
| R20 | Replan before slice 04: audit of OPR.0.3.0.2 (`slices/02-zmatrix-and-fixtures/proof/02-qa.md`) | resolved | **The 2,000-atom ring scan runs on an unjittered polygon (amends R10's test).** Slice 02's jitter lowers `ring_polygon(2000)`'s minimum bend sine from 3.1e-3 to 2.4e-5, below `measure_dihedral`'s 1e-3 rule, so R10's 3-frame dihedral scan could raise `DEGENERATE_GEOMETRY` for a reason unrelated to scale. `tests/_geometry_builders.ring_polygon` gains a keyword `with_jitter: bool = True`, passed to `_finish`; the default is unchanged, so every existing caller and slice 02's pins stand. Slice 04's large-n scan uses `ring_polygon(2000, with_jitter=False)` (bend sine `sin(0.18°) ≈ 3.14e-3` at every atom), scans dihedral `(0,1,2,3)`, and first asserts the bend sines at atoms 1 and 2 are `>= 2e-3`, so a builder change fails as a stated precondition and not as a scan fault. Slice 05's informational scan of the jittered `ring_polygon(200)` (minimum bend sine 1.8e-2) is unchanged. |

### 5.2 Blast radius

Ledger in delta mode: `spec/compiled/architecture.yml: hacf.ledger/v2, 12 node(s), 0 removed` (`hyper_ledger.py show`, 2026-12-30).

- `hyper_ledger.py impact --files src/eta_chemkit/geom/__init__.py,src/eta_chemkit/core/errors.py,src/eta_chemkit/geom/transforms.py,src/eta_chemkit/__init__.py,src/eta_chemkit/geom/mapping.py,src/eta_chemkit/core/permutations.py` (red team's run): nodes `core, errors, eta_chemkit, geom, mapping, permutations, transforms`; radius `alignment, asset, core, elements, errors, eta_chemkit, geom, io_xyz, mapping, permutations, transforms`; unmapped none. `geom/_checks.py` (R11) maps to `geom`.

**Changed:** `core/errors.py`, `geom/_checks.py` (R11), `geom/transforms.py` (R11), `geom/__init__.py`, `src/eta_chemkit/__init__.py`, `tests/test_core_asset.py`, `tests/test_geom_transforms.py` (pinned `__all__`), `CHANGELOG.md`, `.gitignore`.
**Read, not changed:** `core/permutations.py`, `core/asset.py`, `core/io_xyz.py`, `geom/alignment.py`, `geom/mapping.py`.
**New nodes (not yet in the ledger; each builder records its own):** `zmatrix → transforms, asset, errors`; `graph → mapping, asset, errors`; `ring_scan → zmatrix, graph, transforms, permutations, asset, errors`.

### 5.3 Execution checklist (slice order)

1. `01-codes-and-numeric-guard`: six codes, R11 (C-3), pinned lists.
2. `02-zmatrix-and-fixtures`: `zmatrix.py` (US1-US3) and `tests/_geometry_builders.py` with every fixture and its graph check.
3. `03-graph-and-cut-selection`: `_graph.py` (R2, R3, R5-R7, R10, R12, R17) and `select_ring_cut_bond` (US6 for the selector).
4. `04-ring-scan`: R19 in `_graph.py` first (fewest-cut block choice, pins moved), then builders, scans and frame models in `ring_scan.py`; exports (US4-US9); the 2,000-atom scan on the unjittered polygon (R20).
5. `05-scan-fixtures-and-release`: the generator, TSOpt candidates, promoted-file test, `.gitignore`, version, CHANGELOG, full acceptance and release gates.

Dependencies: 02 on 01; 03 on 01 and 02 (it uses the builders); 04 on 02 and 03; 05 on 04. One slice at a time.

### 5.4 Signatures

```python
# geom/zmatrix.py
class ZMatrixRow(FrozenModel):
    atom_idx: int; symbol: str
    bond_ref: int | None = None; bond_len: float | None = None
    angle_ref: int | None = None; angle_deg: float | None = None
    dihedral_ref: int | None = None; dihedral_deg: float | None = None
def xyz_to_zmatrix(asset: ChemicalAsset, order: Sequence[int] | None = None) -> list[ZMatrixRow]
def zmatrix_to_xyz(rows: Sequence[ZMatrixRow], charge: int = 0, multiplicity: int = 1) -> ChemicalAsset
COLLINEAR_MIN_DEG = 1.0; COLLINEAR_MAX_DEG = 179.0; ZMATRIX_FRAME_MIN_SIN = 1e-9

# geom/_graph.py (private) — select_ring_cut_bond is public via ring_scan and geom
def select_ring_cut_bond(asset, target_atoms: Sequence[int], protected_bonds=(), *, bonds=None,
                         pivot: tuple[int, int] | None = None) -> Bond

# geom/ring_scan.py
class ScanZMatrix(FrozenModel):
    rows: tuple[ZMatrixRow, ...]; permutation: IndexPermutation
    cut_bonds: tuple[Bond, ...]; focus: tuple[int, ...]; kind: Literal["focused", "double_ended"]
class RingClosure(FrozenModel):
    bond: Bond; distance: float; delta: float
class ScanFrame(FrozenModel):
    asset: ChemicalAsset; target_value: float; cut_bonds: tuple[Bond, ...]
    ring_closure_distance: float | None; ring_closure_delta: float | None
    ring_closures: tuple[RingClosure, ...]; warnings: tuple[ErrorPayload, ...]
def build_focused_zmatrix(asset, focus: Sequence[int], *, bonds=None, protected_bonds=()) -> ScanZMatrix
def build_double_ended_zmatrix(asset, center_atoms: Sequence[int], *, bonds=None, protected_bonds=()) -> ScanZMatrix
def scan_bond(asset, atoms, targets, *, mode="double", bonds=None, protected_bonds=(), strain_tolerance=0.05) -> list[ScanFrame]
def scan_angle(asset, atoms, targets, *, ...same) -> list[ScanFrame]
def scan_dihedral(asset, atoms, targets, *, ...same) -> list[ScanFrame]
```

Every function is pure; the input is never changed; provenance passes through. D-3's motions (double: `A` by `−Δ/2`, `B` by `+Δ/2`; single: `B` by `Δ`), D-8's report, D-9's arguments (plus R6's `bonds=()` rule) and the fault order are restated in the slices. **Fault order** (D-10 extended): (1) asset; (2) atom-index arguments (type, range, repeats); (3) `bonds` and `protected_bonds` (R17); (4) other arguments (`targets`, `mode`, `strain_tolerance`, `order`, focus/centre length); (5) element data when `infer_bonds` is used (`MISSING_ELEMENT_DATA`); (6) geometric degeneracy of the current coordinate; (7) `NO_CUTTABLE_BOND` from the cut loop; (8) `INVALID_SCAN_DEFINITION` from the side check.

### 5.5 Dependencies and licence checks

No new runtime or development dependency (numpy, pydantic, standard library; no SciPy, networkx, RDKit, ASE). `uv run python -I tools/licence_gate.py` stays green and `uv.lock` does not change; if it does, each new or changed package is licence-checked (licence field and LICENSE only) before any of its code is read, recorded in the proof. Reads already done: eta-rxncat LICENSE at `3cd081c` (MIT, Thomas J. L. Mustard); eta-tsopt LICENSE at `56a8b81` (MIT, Thomas J. L. Mustard Ph.D.), each by `git -C <repo> show <commit>:LICENSE`.

## 6. Negative Constraints

- **DO NOT** return a protected bond from `select_ring_cut_bond`, or put one in any `ScanZMatrix.cut_bonds` or `ScanFrame.cut_bonds`.
- **DO NOT** renumber atoms in any returned asset.
- **DO NOT** close or relax the seam, or hide a ring opening: each cut is in `cut_bonds`, `ring_closures` and `warnings`.
- **DO NOT** fall back silently: no cut possible raises `NO_CUTTABLE_BOND`; a less-preferred cut carries `CUT_BOND_FALLBACK`; a supplied graph that isolates atoms carries `ISOLATED_ATOM`.
- **DO NOT** recompute G, the cuts or the sides per frame; they come from the input asset.
- **DO NOT** use recursion in graph code.
- **DO NOT** add a dependency (RDKit, ASE, networkx, SciPy and the like); pure numpy plus `eta_chemkit.core`.
- **DO NOT** take fixture coordinates from any database, paper, SI or other project, except the Eta-TSOpt allow-list of R1, read only by `git show` at `56a8b81`. Never read an eta-tsopt path outside that list, any held-out path, `benchmarks/**`, or anything Transition1x-derived.
- **DO NOT** use a random number generator, or byte-compare generated XYZ files.
- **DO NOT** promote anything into `tests/fixtures/`, or write, read or commit `tests/candidate_outputs/` by hand; only the generator writes there.
- **DO NOT** let a bare Python or numpy exception, a Pydantic error or a numpy warning escape a public function for a listed fault.
- **DO NOT** mutate an input or return a writable view of an asset's data.
- **DO NOT** touch an `Eta_Scripts` folder, search `~` or `~/Documents`, or read OIN-SMILES. Eta-RxnCat and Eta-TSOpt are read-only; copied code names repository, path and commit in the commit message and module header.
- **DO NOT** put a home path or hostname in a tracked file.
- **DO NOT** run tests, the licence gate or a build outside the host heavy-job lane.
- **DO NOT** edit `docs/handoff/` or push; the push follows TJ's release rule after the gate passes.

## 7. Risks & Mitigation

| ID | Risk | Mitigation |
|---|---|---|
| R-1 | The 1e-6 Å round trip fails through NERF accumulation or near-collinear frames. | R4's shared predicate; float64; the near-linear set tests the measured failure mode; the proof records the worst deviation per fixture. |
| R-2 | A large ring-dihedral `Δ` gives a strained seam a caller trusts. | `RING_CLOSURE_STRAIN` severity by `strain_tolerance`; v0.4.0 adds clash checks; ChemKit never relaxes. |
| R-3 | D-7/R7 misses a real stereocentre, so a cut lands beside it. | A preference, stated in the docstring with 1-WL's limits; v0.4.0's stereo check replaces it. |
| R-4 | `infer_bonds` at 1.20 misses a long TS contact. | Protected bonds are always in G; callers can pass `bonds`. |
| R-5 | D-6's metal set differs from Eta-RxnCat's `_METAL_Z`. | Stated in D-6; affects preference only; recorded for the v0.9.1 migration. |
| R-6 | Fused systems need several cuts and more seams. | R19: each block on the ends' path is tried alone and the fewest cuts win, then R3's minimality pass; norbornane and decalin (all three pivots) pin the sets. Cage blocks may get an inclusion-minimal set that is not minimum (stated). |
| R-7 | Host-lane waits stall slices, worst for the large-n tests (R10). | Retry, never bypass; waits recorded; large-n sizes chosen to run in seconds. |
| R-8 | Promoted files and builders drift apart. | R9(b): numeric comparison, partial sets fail. |
| R-9 | Eta-TSOpt moves past `56a8b81` (v0.9.0 in flight) or a candidate's provenance is not `own`. | Pinned commit, `git show` only, per-candidate SOURCES check and drop (R1); nothing gates on TSOpt files. |

## 8. Success Metrics

- `uv run pytest -q` exits 0 through the host lane, counts recorded; `tests/test_zmatrix_ring_scan.py`, `tests/test_geom_graph.py`, `tests/test_scan_fixtures.py` all run.
- Round trip after Kabsch `< 1e-6` Å on every builder fixture in both orders, worst value recorded.
- Every frame of every scan test: identity fields equal, target met within `1e-9` (wrapped for dihedrals), rigid-motion prediction within `1e-9` Å.
- Protected-bond property: zero violations over the selector, both builders and all three scans, on every ring fixture with each ring bond protected in turn and on the TS-like fixture.
- Fused-ring minimality: the decalin and norbornane cut sets equal their pinned sets, and no scan opens a ring block when a usable bridge on the path separates the ends (R19).
- Tier coverage: tests hit tiers 0-3 and `CUT_BOND_FALLBACK`.
- Large-n: the 5,000-atom graph runs and the 2,000-atom ring scan complete, times recorded.
- `uv run python -I tools/licence_gate.py` exits 0; `pyproject.toml` `dependencies` unchanged.
- The wheel contains `eta_chemkit/geom/zmatrix.py`, `_graph.py`, `ring_scan.py` and no `tools/`; `import eta_chemkit` imports no `geom` module.

## Slices

<!-- BEGIN HACF GENERATED: slices -->
| id | slice | intent |
|---|---|---|
| OPR.0.3.0.1 | slices/01-codes-and-numeric-guard | Add v0.3.0's six error codes and fix C-3 at its root: numeric_guard stops trapping underflow and the measures use scaled norms, so a sub-MIN_ARM_LENGTH arm raises DEGENERATE_GEOMETRY even when its components underflow. |
| OPR.0.3.0.2 | slices/02-zmatrix-and-fixtures | Build geom/zmatrix.py (ZMatrixRow, xyz_to_zmatrix, zmatrix_to_xyz) with a deterministic collinearity guard and one reference-frame predicate shared by writer and reader, and the project's own analytic fixture builders, each checked against infer_bonds. |
| OPR.0.3.0.3 | slices/03-graph-and-cut-selection | Build the private geom/_graph.py (graph construction, iterative bridges and blocks, metal set, minimal stereocentre, shared cut ranking, select_ring_cut_bond, the builders' forest cut and the scans' minimal cut loop) so that no protected bond is ever cut. |
| OPR.0.3.0.4 | slices/04-ring-scan | Build geom/ring_scan.py: focus-first and double-ended Z-matrix builders over a forest that keeps every protected bond, and bond, angle and dihedral scans whose rigid motions keep the original numbering and report every cut as a ring closure with seam warnings. |
| OPR.0.3.0.5 | slices/05-scan-fixtures-and-release | Ship Q-1 B (a generator writing the builders' fixtures and pinned Eta-TSOpt-computed structures, read only by git show, as candidates with provenance for TJ to promote, plus a promoted-file test), then version 0.3.0, the CHANGELOG and the release gates. |
<!-- END HACF GENERATED: slices -->

## Status

- compiled
