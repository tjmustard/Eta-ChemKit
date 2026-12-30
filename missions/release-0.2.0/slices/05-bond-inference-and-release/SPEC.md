---
id: OPR.0.2.0.5
slice: 05-bond-inference-and-release
mission: release-0.2.0
status: active
stage: wip
verified: "2026-12-29 against scaffold (hyper_scope slice create)"
created: "2026-12-29"
intent: "Add infer_bonds on the shipped covalent radii with a blocked distance computation, then finish v0.2.0: exports, version, CHANGELOG and the full acceptance and release-gate run."
depends_on: [OPR.0.2.0.3, OPR.0.2.0.4]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: audit_failed
node_id: mapping
parent: geom
hacf_touches: [src/eta_chemkit/geom/mapping.py, src/eta_chemkit/geom/__init__.py, src/eta_chemkit/__init__.py, CHANGELOG.md, tests/test_geom_transforms.py, tests/test_core_asset.py]
hacf_oracle: [[uv, run, pytest, "-q"], [uv, run, python, "-I", tools/licence_gate.py]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Bond inference and the v0.2.0 release gates

## Intent

Add `infer_bonds` to `geom/mapping.py` on the shipped covalent radii with a blocked distance computation, then finish v0.2.0: exports, version, CHANGELOG, and the full acceptance and release-gate run.

## Covers

US6, US8

## 1. The Confidence Mandate

**Score: 9/10.** The bond rule, pinned graphs, error order and memory bound are fixed below (mission R13, R16), as are the release gates (mission §8). This slice depends on slice 04's data; if TJ's F3 answer was B or C, this slice is recompiled before it starts (mission §5.3).

## Mini-requirements

1. US6: `infer_bonds(asset: ChemicalAsset, scale: float = 1.20) -> tuple[Bond, ...]` returns every pair `i < j` with `d_ij <= scale × (r_i + r_j)` (inclusive), `r` from `covalent_radius`, as `Bond(i, j, order=1.0)` sorted by `(i, j)`; the same tuple on every call. No lower distance cut-off. It ignores `asset.bonds`.
2. US6, validation order: `asset` (`as_asset`); `scale` (`as_real_scalar(..., positive=True)`: `bool`, `0`, negative, `nan`, `inf`, a string → `INVALID_GEOMETRY_INPUT`); then element data: if any atom has no radius (Z 97-118), raise `MISSING_ELEMENT_DATA` with `offending_atom_indices` listing **every** such atom, before computing any distance. An `INVALID_ELEMENT_DATA` from the loader propagates unchanged.
3. US6, blocked computation (mission R16): squared distances in row blocks of `_BOND_BLOCK_ROWS = 256` (a module constant), using no `(block, n, 3)` difference array, inside `numeric_guard()`. A test monkeypatches the block to 7 rows on a 300-atom pseudo-random asset (fixed seed, coordinates within `|x| <= 50` Å, elements drawn from Z 1-36) and asserts the result equals a direct full-matrix computation written in the test.
4. US6, pinned graphs at the default scale: H2O → 2 bonds; ethane → 7; benzene (with H) → 12; a single atom → `()`. H2 (mission R16): bonded at 0.741 Å; with `threshold = 1.20 × 2 × covalent_radius("H")`, bonded at `threshold - 1e-6` and not bonded at `threshold + 1e-6`. Each molecule's geometry is written literally in the test from stated bond lengths and angles.
5. US6, informational: one 10⁴-atom run (fixed seed) outside the default suite (a script or a test marked and deselected by default, the builder's choice, recorded); its wall time and `tracemalloc` peak go in the proof.
6. Exports: `eta_chemkit.geom.__all__` holds exactly `centroid`, `translate`, `rotate_rodrigues`, `rotate_quaternion`, `measure_distance`, `measure_angle`, `measure_dihedral`, `kabsch_align`, `infer_bonds`, `map_conserved_core`, `AlignmentResult`, `MappingResult` (a test pins the sorted list). Top-level `eta_chemkit` re-exports nothing new; a subprocess test asserts `eta_chemkit.geom` is not in `sys.modules` after `import eta_chemkit`.
7. US8, release: `__version__ = "0.2.0"` in `src/eta_chemkit/__init__.py` (and the version test updated); `CHANGELOG.md` gains a `[0.2.0]` section listing the new modules and codes, the C-1 fix, and the data's provenance and citation ("Covalent radii for Z 1-96 typed from Table 2 of Cordero et al., *Dalton Trans.* 2008, 2832-2838, doi 10.1039/b801115j; facts, with citation"). The v0.1.0 section is not edited.
8. US8, sweep: a test walks every public `geom` function and `covalent_radius` with one input per listed fault (reusing the earlier sections' cases where they exist) and asserts each raises `ChemKitError` with a registered code, under the file's warnings-as-errors mark.

## 3. Implementation Plan (Task List)

- [x] Add `infer_bonds` and `_BOND_BLOCK_ROWS` to `src/eta_chemkit/geom/mapping.py`.
- [x] Add the bond-inference section and the export, import-isolation and fault-sweep tests to `tests/test_geom_transforms.py`.
- [x] Bump `__version__`; add the CHANGELOG `[0.2.0]` section.
- [x] Add the `mapping → elements` edge with `hyper_ledger.py ensure-node --id mapping --depends-on elements`; run `hypergraph_updater.py`.
- [x] Run the release gates of mission §8 and record each command, exit code and count; record the import time and the 10⁴-atom run (informational).

## 4. The Negative Space (Constraints)

- **DO NOT** guess a radius or fall back to a default; there is none.
- **DO NOT** add bond orders, aromaticity, valence or hydrogen caps; every bond has order `1.0`.
- **DO NOT** add a lower distance cut-off or clash check (v0.4.0).
- **DO NOT** re-export `geom` names from top-level `eta_chemkit`.
- **DO NOT** edit the v0.1.0 CHANGELOG section, the Living Master Plan or `docs/ROADMAP.md`.
- **DO NOT** copy code from Eta-RxnCat or Eta-TSOpt without naming repository, path and commit in the commit message and module header.
- **DO NOT** add a dependency, edit `docs/handoff/`, promote anything into `tests/fixtures/`, or push.

## Proof contract

- [ ] `uv run pytest tests/test_geom_transforms.py -q` exits 0 and `uv run pytest -q` exits 0; counts recorded.
- [ ] Tests show the pinned graphs (H2O, ethane, benzene, single atom, H2 at both sides of its threshold) and the blocked-versus-direct equality.
- [ ] Tests show `MISSING_ELEMENT_DATA` naming every unsupported atom, and the `scale` faults.
- [ ] Tests pin the 12-name `geom.__all__` and show `eta_chemkit.geom` absent after `import eta_chemkit`.
- [ ] `uv run python -I tools/licence_gate.py` exits 0; `pyproject.toml` `dependencies` unchanged.
- [ ] `uv build` wheel lists `eta_chemkit/core/data/element_data.csv` and `eta_chemkit/geom/` (listing recorded).
- [ ] `python3 .agents/scripts/hyper_data.py validate` exits 0.
- [ ] `eta_chemkit.__version__ == "0.2.0"`; the CHANGELOG `[0.2.0]` section exists with the citation.
- [ ] Import time, and the 10⁴-atom time and peak memory, recorded (informational).

## Source material

- `missions/release-0.2.0/SPEC.md` §5.1 R13, R16; §5.3 (expected replan); §8 (release gates).
- `docs/handoff/v0.2.0.md` (`infer_bonds` signature, default `scale=1.20`).
- `src/eta_chemkit/core/elements.py` (`covalent_radius`, slice 04); `src/eta_chemkit/geom/_checks.py`, `mapping.py` (slice 03).

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- OPR.0.2.0.3 (`mapping.py`, `map_conserved_core`).
- OPR.0.2.0.4 (`covalent_radius` and the shipped data).
