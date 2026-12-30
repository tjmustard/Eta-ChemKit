# Active Context

## Purpose
The "Now" of this project: what was just done, what is in progress, and any blockers or open questions.

## Usage
Agents read this file first to see where to pick up, and update it after each task.

## Current Sprint Goal
- [x] Mission `release-0.1.0` (v0.1.0 core foundation): all five slices audited PASS, documented.
- [x] Mission `release-0.2.0` (v0.2.0 rigid geometry): all five slices audited PASS
  (OPR.0.2.0.1-5), documented. `replans: 0`, `stories: none`. Merge and ship are open (TJ's call).
- [ ] Next: no milestone is started. Element masses and van der Waals radii are still open
  (OPEN-2, TJ's licence decision for that data).

## Session State
- Branch `feature/v0.2.0-rigid-geometry`, base `088a957` (the plan commit). Feature commits run
  `088a957..HEAD`, one per slice with audit closes, then the docs commit. Nothing is pushed or
  tagged (`origin` is public; push only on TJ's word).
- Test state at slice 05 (proof `missions/release-0.2.0/slices/05-bond-inference-and-release/PROOF.md`,
  builder and auditor QA both PASS): 185 passed for the slice file, 739 passed for the full suite;
  licence gate 0 failures; wheel lists the data file and `geom`. A 1e4-atom `infer_bonds` run took
  0.84 s, 90.2 MB peak. Python 3.13 and macOS have not been run (not rechecked for v0.2.0).

## Recent Decisions
- v0.2.0 public surface: `eta_chemkit.geom` (`centroid`, `translate`, `rotate_rodrigues`,
  `rotate_quaternion`, `measure_distance`, `measure_angle`, `measure_dihedral`, `kabsch_align`,
  `AlignmentResult`, `map_conserved_core`, `MappingResult`, `infer_bonds`). `covalent_radius` is
  exported from `eta_chemkit` and `eta_chemkit.core`. `geom` is not imported by `import eta_chemkit`.
- OPEN-2 answered in part: TJ chose Route A ("ChemKit: A"). The Cordero 2008 covalent radii (Z 1-96)
  are the project's own data, cited to Table 2 per row and registered in `SOURCES.yml`.
- `infer_bonds` bonds pairs with `d <= scale * (r_i + r_j)`, default `scale=1.20`, as order-1.0 bonds.
- Known spec conflict (mission NOTES): coordinates that underflow below ~1e-154 A raise
  `INVALID_GEOMETRY_INPUT`, not `DEGENERATE_GEOMETRY`. A later mission may reconcile the two rules.
- `CHANGELOG.md` has `## [0.2.0] - unreleased`. No version was bumped; the date and release are TJ's call.
- Public surface (v0.1.0): `ChemicalAsset`, `Bond`, `IndexPermutation`, `FrozenMap`, `ChemKitError`,
  `ErrorPayload`, `ErrorCode`, `ERROR_CODES`, `read_xyz`, `read_xyz_trajectory`, `write_xyz`.
- XYZ is the lossy exchange format. The lossless form is the Pydantic JSON of `ChemicalAsset`.
- numpy floor is `>=2.4.1`, not the planned `>=1.26`. Earlier numpy releases declare only the
  ambiguous "BSD License" classifier, which the gate rejects; 2.4.0 is yanked on PyPI.
- `SystemState` is not in v0.1.0. No milestone up to v0.5.0 defines its fields.
- `CHANGELOG.md` has only `[Unreleased]`. No version was bumped; a release is TJ's call.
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
