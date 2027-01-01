---
slice: OPR.0.6.0.4
candidate_sha: 87d5b436e810e475ab8b3d278b488b2785488779
artifact_type: guard
verdict: CLEAR
money_evidence: live 251 passed 0 skipped; FINDRADICALS restored fails 4; parts
  1, 2, 3 and licence gate exit 0 through the lane
---

# OPR.0.6.0.4 guard proof, iteration 2: R15 radicals (audit FAIL 1 of 5)

Start 51948b8bef57f7cc5a9d73dcd3102b3e33e60df9 (slice Start); iteration 1 commit f8b5df7fa2bf6e2df96f37e17fc96e54d95f440c. Builder model claude-sonnet-5-5. No dependency change; the check env is the hash-pinned one in the session scratchpad, RDKit 2026.09.2, Linux x86-64. RDKit's source was not read.

## The fix (lead ruling 09:30Z, option A)
- `_sanitize_ops` in `rdkit_adapter.py`: `SANITIZE_ALL ^ SANITIZE_SETAROMATICITY ^ SANITIZE_FINDRADICALS`, with a docstring citing both flags (`Chem.SanitizeFlags`, RDKit's Getting Started page and API reference; cited by name, not re-fetched this session). R9 is amended that way. `to_rdkit_mol` now sets no radical electrons at all: the multiplicity rides in `eta_chemkit_multiplicity`.
- Live pins (`test_r15_the_returned_molecule_carries_no_radical_electrons_and_the_multiplicity_round_trips`, four assets: methyl, singlet CH2, triplet CH2, triplet O2): `sum(GetNumRadicalElectrons()) == 0` on the returned Mol; the property equals the multiplicity; `from_rdkit_mol` gives the same multiplicity with `multiplicity_source == "property"` and the asset back in every field but provenance. `test_r15_the_sanitize_flags_...` pins the flag set itself. The iteration 1 patch test stays as a second, weaker pin.

## Red run (tests first)
`CHEMKIT_REQUIRE_RDKIT_CHECK=1 PYTHONPATH=src <chk>/bin/python -m pytest tests/rdkit_check/test_rdkit_adapter.py -p no:cacheprovider -q`: 4 failed, 247 passed, exit 1 (1.10 s / 96 MB). Failing: methyl, singlet CH2, triplet CH2 and the flag-set pin. Triplet O2 passed before the fix (its valence is complete, so RDKit finds no radicals); it guards the multiplicity round trip only.

## Mutation
Restoring FINDRADICALS in `_sanitize_ops`: 4 failed (methyl, singlet CH2, triplet CH2, flag-set pin), 247 passed. Restored; the file equals the fix (251 passed).

## Commands (lane: `timeout -s KILL 120 /usr/bin/time -v`; wall / peak RSS / exit), run=manual rc=0 each
- Live module, `CHEMKIT_REQUIRE_RDKIT_CHECK=1`: 251 passed, 0 skipped; 1.18 s / 90.8 MB / 0. The stereo, Kekule, R9 and R12 tests are inside it and pass.
- Part 1: 604 passed, 1 skipped; 23.5 s / 76.3 MB / 0.
- Part 2: 1042 passed, 7 skipped; 29.2 s / 170.6 MB / 0.
- Part 3: 271 passed; 21.4 s / 59.5 MB / 0.
- Licence gate: 0.06 s / 28.5 MB / 0.
- `hypergraph_updater.py --from-diff 51948b8 --apply --slice OPR.0.6.0.4 --json` ran; `hyper_spec.py progress` executing, then executed.

## Deviations
None new. The one older-test edit and the uncited-by-fetch documentation note of proof 01 stand. The auditor's `audit_failed` marks on the mission PROGRESS, the slice PROGRESS and the SPEC, and the lead's NOTES ruling, are in this commit as asked.
