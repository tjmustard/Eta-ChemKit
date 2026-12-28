# Active Context

## Purpose
The "Now" of this project: what was just done, what is in progress, and any blockers or open questions.

## Usage
Agents read this file first to see where to pick up, and update it after each task.

## Current Sprint Goal
- [x] Mission `release-0.1.0` (v0.1.0 core foundation): all five slices audited PASS, documented.
- [ ] Next milestone: v0.2.0 (rigid transforms, Kabsch/SVD alignment, conserved-core mapping),
  not yet specified. Element masses and radii wait on OPEN-2 (TJ's licence decision for the data).

## Session State
- Branch `feature/v0.1.0-core-foundation`, base `361d7daa`. Commits: one per slice, audit closes
  after each, then the docs commit. Nothing is pushed (`origin` is public; push only on TJ's word).
- Mission `missions/release-0.1.0` is closed: `replans: 0`, `stories: none`.
- Test state at slice 05 audit (sha `9850a6f`, re-audited at `cfc2dac`): 404 passed on the locked
  environment and on a lowest-direct scratch environment (pydantic 2.6.0, numpy 2.4.1); licence
  gate exit 0 in both. Python 3.12.16 was used. Python 3.13 and macOS have not been run.

## Recent Decisions
- Public surface: `ChemicalAsset`, `Bond`, `IndexPermutation`, `FrozenMap`, `ChemKitError`,
  `ErrorPayload`, `ErrorCode`, `ERROR_CODES`, `read_xyz`, `read_xyz_trajectory`, `write_xyz`.
- XYZ is the lossy exchange format. The lossless form is the Pydantic JSON of `ChemicalAsset`.
- numpy floor is `>=2.4.1`, not the planned `>=1.26`. Earlier numpy releases declare only the
  ambiguous "BSD License" classifier, which the gate rejects; 2.4.0 is yanked on PyPI.
- `SystemState` is not in v0.1.0. No milestone up to v0.5.0 defines its fields.
- `CHANGELOG.md` has only `[Unreleased]`. No version was bumped; a release is TJ's call.
- The numpy-floor and gate findings are recorded in `missions/release-0.1.0/NOTES.md`.

## Next Steps
- Lead to review the docs commit and report to TJ. The push is TJ's decision.
- Open: TJ's decision on OPEN-2 (licence for element masses and radii) before v0.2.0.
- Known residue: `elements.normalise_symbol` raises a raw `ValueError` on a digit string past
  Python's int limit. `io_xyz` guards its own calls; `elements.py` is unchanged.
- Known residue: the licence gate cannot pass a lowest-direct environment against the repo
  `uv.lock`, so the lowest-direct run uses a scratch lock (`pytest>=8` in the scratch dev group).

## Field Notes (legacy)
`hyper_lore.py note --legacy` appends field notes below this line.
