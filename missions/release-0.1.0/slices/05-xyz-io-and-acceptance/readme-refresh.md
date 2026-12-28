# README refresh gap list - v0.1.0

Working note for the release refresh of v0.1.0 (row qitem-20261228050039-f13b867b). Not proof.

## CHANGELOG items not in the README

- `ChemicalAsset` rejects invalid structures on every validating path, including `model_copy(update=...)`.
- `FrozenMap` and `ChemicalAsset` pickle, deep-copy and hash as values.
- `IndexPermutation.from_front_focus` (focus atoms first, in input order); `from_mapping` raises `INVALID_PERMUTATION` on a non-bijection.
- `ErrorPayload` carries a registered `error_code`; `str(err)` starts with `[<error_code>]`.
- `write_xyz` writes deterministically and atomically when given a path.

Judgment: the README's usage section covers the main path. These are contract details for the CHANGELOG and the API reference, not for the README, so they stay out of it.

## Roadmap changes not in the README

- none. The repository has no `docs/ROADMAP.md`. The v0.1.0 tick and the `SystemState` deferral are in `docs/Living_Master_Plan.md`, and the deferral is already stated in the README's Status section.

## Citations to check (doc seat judgment)

- none. The release section cites no papers.

## Planned citations not carried to Built

- none.

## Standard not adopted

- The README has no `hacf:pitch` marker. It is not adopted, and this refresh does not adopt it. That is TJ's answer to come.
