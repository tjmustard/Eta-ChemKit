# Active Context

## Purpose
The "Now" of this project: what was just done, what is in progress, and any blockers or open questions.

## Usage
Agents read this file first to see where to pick up, and update it after each task.

## Current Sprint Goal
- [x] Mission `release-0.1.0` (v0.1.0 core foundation): all five slices audited PASS, documented.
- [x] Mission `release-0.2.0` (v0.2.0 rigid geometry): all five slices audited PASS
  (OPR.0.2.0.1-5), documented. `replans: 0`, `stories: none`. Merge and ship are open (TJ's call).
- [x] Mission `release-0.3.0` (v0.3.0 Z-matrix and ring scan engine): all five slices audited PASS
  (OPR.0.3.0.1-5), documented. `replans: 1` (e85dc6a), `stories: STORY-0001`. Merge and ship are
  open (TJ's call).
- [x] Mission `release-0.7.1` (v0.7.1 point release: the `bool` in `settings` keeps its type on the
  Pydantic floor): both slices audited PASS, documented. `replans: 0`, `stories: none`. The current
  release is v0.7.1; v0.8.0 (the runner update) is next and not started. This file was not kept
  current for v0.4.0 to v0.7.0; `docs/Living_Master_Plan.md` is the record for those.
- [ ] Next: v0.8.0 is not started. Open: element masses and van der Waals radii (OPEN-2, TJ's
  licence decision); a faster fewest-cut search for very large ring blocks (a later release).

## Session State
- Branch `feature/v0.7.1-floor-fix`, cut from `9ac7b16` (v0.7.0). Nothing is pushed or tagged; the
  lead tags and pushes after its release gate, on TJ's word.
- Older branch history, for reference: `feature/v0.3.0-zmatrix-ring-scan`, base `a98a1c4` (the plan commit on `main`). Feature
  commits run `a98a1c4..HEAD`, one per slice with audit closes, then the docs commit. Nothing is
  pushed or tagged (`origin` is public; push only on TJ's word).
- `CHANGELOG.md` has `## [0.3.0] - 2026-12-31` and an empty `[Unreleased]`. The release section
  was set by the lead's release row; nothing is tagged.

## Recent Decisions
- v0.3.0 public surface: `eta_chemkit.geom` adds `xyz_to_zmatrix`, `zmatrix_to_xyz`, `ZMatrixRow`,
  `build_focused_zmatrix`, `build_double_ended_zmatrix`, `ScanZMatrix`, `scan_bond`, `scan_angle`,
  `scan_dihedral`, `ScanFrame`, `RingClosure` and `select_ring_cut_bond`. `ErrorCode` adds
  `INVALID_ZMATRIX`, `NO_CUTTABLE_BOND`, `INVALID_SCAN_DEFINITION`, `RING_CLOSURE_STRAIN`,
  `CUT_BOND_FALLBACK` and `ISOLATED_ATOM`. The last three are warnings in `ScanFrame.warnings`.
- Scans open only the cuts that separate the two sides, the fewest (R19). The seam is never relaxed:
  strain is reported in the frame, not repaired.
- Known limitation: the fewest-cut search is about 10 s on a 5000-atom single ring block, against
  about 0.05 s before R19. Lead ruling: not a v0.3.0 blocker (see CHANGELOG `Known limitations`).
- Scan fixture candidates come from TJ's MIT project Eta-TSOpt at commit `56a8b81`, read only by
  `git show`, and wait in `tests/candidate_outputs/` for TJ's promotion. They carry no protected bonds.
- v0.2.0 public surface: `eta_chemkit.geom` (`centroid`, `translate`, `rotate_rodrigues`,
  `rotate_quaternion`, `measure_distance`, `measure_angle`, `measure_dihedral`, `kabsch_align`,
  `AlignmentResult`, `map_conserved_core`, `MappingResult`, `infer_bonds`). `covalent_radius` is
  exported from `eta_chemkit` and `eta_chemkit.core`. `geom` is not imported by `import eta_chemkit`.
- OPEN-2 answered in part: TJ chose Route A ("ChemKit: A"). The Cordero 2008 covalent radii (Z 1-96)
  are the project's own data, cited to Table 2 per row and registered in `SOURCES.yml`.
- `infer_bonds` bonds pairs with `d <= scale * (r_i + r_j)`, default `scale=1.20`, as order-1.0 bonds.
- Known spec conflict (mission NOTES): coordinates that underflow below ~1e-154 A raise
  `INVALID_GEOMETRY_INPUT`, not `DEGENERATE_GEOMETRY`. A later mission may reconcile the two rules.
- Public surface (v0.1.0): `ChemicalAsset`, `Bond`, `IndexPermutation`, `FrozenMap`, `ChemKitError`,
  `ErrorPayload`, `ErrorCode`, `ERROR_CODES`, `read_xyz`, `read_xyz_trajectory`, `write_xyz`.
- XYZ is the lossy exchange format. The lossless form is the Pydantic JSON of `ChemicalAsset`.
- numpy floor is `>=2.4.1`, not the planned `>=1.26`. Earlier numpy releases declare only the
  ambiguous "BSD License" classifier, which the gate rejects; 2.4.0 is yanked on PyPI.
- `SystemState` is not in v0.1.0. No milestone up to v0.5.0 defines its fields.
- The numpy-floor and gate findings are recorded in `missions/release-0.1.0/NOTES.md`.

## Next Steps
- Lead to review the docs commit and report to TJ. The push is TJ's decision.
- Open: TJ's decision on the licence for element masses and van der Waals radii (OPEN-2, remaining part).
- Known residue: the `normalise_symbol` fix (C-1) in v0.2.0 bounds a digit run; a digit string
  past Python's int limit now raises `INVALID_ELEMENT`, so the v0.1.0 raw `ValueError` residue is closed.
- Known residue: the licence gate cannot pass a lowest-direct environment against the repo
  `uv.lock`, so the lowest-direct run uses a scratch lock (`pytest>=8` in the scratch dev group).

## Field Notes (legacy)
`hyper_lore.py note --legacy` appends field notes below this line.
</content>
