---
slice: OPR.0.6.0.4
candidate_sha: f36727181a95a29a8231256da71274ee81f41703
artifact_type: guard
verdict: CLEAR
money_evidence: live 246 passed 0 skipped in check env; parts 1, 2, 3 and
  licence gate exit 0 through the lane
---

# OPR.0.6.0.4 guard proof: to_rdkit_mol and the round trips

Start 51948b8bef57f7cc5a9d73dcd3102b3e33e60df9. Branch feature/v0.6.0-adapters. Builder model claude-sonnet-5-5.

## Licence record
No new dependency; nothing added to `tools/rdkit_check/requirements.txt`, `uv.lock` or `pyproject.toml`. The check env is the existing hash-pinned one, rebuilt in the session scratchpad (`uv venv --python 3.12`, then `uv pip install --require-hashes -r tools/rdkit_check/requirements.txt`: exit 0, 13 packages, 0.14 s / 44 MB), outside every repository and `.venv`. RDKit 2026.09.2 (BSD-3-Clause; bundled libraries allowed in this test-only env by TJ's letter "1"). RDKit's source was never opened.

## What changed
- `adapters/rdkit_adapter.py`: `to_rdkit_mol` built (`_check_asset` for R3, R9 and R20; `_build_mol` for steps 3-5); the slice 01 placeholder `_not_built` is removed. Every RDKit call runs in `_guard` under `_Quiet`, so only `ChemKitError` escapes.
- `tests/rdkit_check/test_rdkit_adapter.py`: the module grew from 179 to 246 live tests: US6 both ways, naphthalene's three Kekule forms, R5, R9, R10, R12, R13, R15, the R3/R9/R20 refusals, a sanitize failure, the escape guard, the caller's asset not mutated, determinism, the placeholder gone, no implicit Hs.
- `tests/test_adapters.py`: the slice 01 benign-backend test now sends `to_rdkit_mol('not an asset')` (its pre-import type check, `INVALID_ADAPTER_INPUT`) in place of the placeholder call. This is the edit mini-requirement 4 names; no other older test changed. The row said no older-test edits; this one is in the SPEC, so I made it and flag it for the auditor.

## Red run (tests first)
`CHEMKIT_REQUIRE_RDKIT_CHECK=1 PYTHONPATH=src <chk>/bin/python -m pytest -q tests/rdkit_check/test_rdkit_adapter.py -p no:cacheprovider`: every new `to_rdkit_mol` test failed, the older slice 03 tests passed, exit 1, 1.9 s / 97 MB. I read the FAILED lines and did not capture the summary count. After the build, 245 passed and one test (R10) failed on my own wrong assumption that any two Kekule spellings differ (two of the three are isomorphic); I corrected it to the true statement, and the module went green.

## Commands (lane: `timeout -s KILL 120 /usr/bin/time -v`; wall / peak RSS / exit), run=manual rc=0 each
- Live module, check env, `CHEMKIT_REQUIRE_RDKIT_CHECK=1`: 246 passed, 0 skipped; 1.16 s / 90.6 MB / 0.
- Part 1 (`tests/test_geom_transforms.py tests/test_geom_graph.py tests/test_zmatrix_ring_scan.py`): 604 passed, 1 skipped; 24.4 s / 76.5 MB / 0.
- Part 2 (15 other `tests/test_*.py` + `tests/rdkit_check`): 1042 passed, 7 skipped; 29.9 s / 170.9 MB / 0. Under 45 s.
- Part 3 (`tests/test_records.py tests/test_runner_contract.py tests/test_runners.py tests/test_adapters.py`): 271 passed; 21.5 s / 59.9 MB / 0.
- `uv run python -I tools/licence_gate.py`: 0.06 s / 28.7 MB / 0.
- A first part-1 try exited 4 (usage) because zsh did not split a path variable; no tests ran and nothing was killed. The re-run with explicit paths is the row above.
- `hypergraph_updater.py --from-diff 51948b8 --apply --slice OPR.0.6.0.4 --json` ran; `ensure-node` said "adapters: no change" (glob touch skipped). `hyper_spec.py progress`: executing, then executed.

## Mutations (live module, each restored; the final file equals the built one)
| Mutation | Result |
|---|---|
| `SANITIZE_ALL ^ SANITIZE_SETAROMATICITY` -> `SANITIZE_ALL` | 5 fail (aromatic flags, R9, round trips) |
| `atom.SetNoImplicit(True)` removed | survived until `test_no_implicit_hydrogens_are_added...` was added; then 1 fails |
| `Set3D(not depiction)` -> `Set3D(True)` | 2 fail (R12 depiction) |
| stereo from 3D skipped (`if False`) | 1 fails (flat E/Z alkene) |
| the depiction skip removed (`if True`) | survives: equivalent mutant, because `AssignStereochemistryFrom3D` does nothing on a conformer flagged 2D |
| `SetAtomMapNum` removed | 4 fail |
| provenance JSON not the sorted-key dump | 30 fail |
| `replaceExistingTags=False` | survives: equivalent, because the fresh molecule has no tags |

## Undocumented or assumed behaviour (each has a live test that fails when it breaks)
1. Sanitizing with SANITIZE_ALL minus SANITIZE_SETAROMATICITY keeps a non-default Kekule form and sets no aromatic flag (`test_r9_...`, `test_us6_every_kekule_form...`).
2. A flat conformer flagged 3D still gets E/Z from `AssignStereochemistryFrom3D`; one flagged 2D gets none (the R12 tests).
3. A bare atom stays bare under `SetNoImplicit(True)` (the no-implicit-Hs test).
4. The adapter never calls `SetNumRadicalElectrons` (tested by patching), and the multiplicity rides in `eta_chemkit_multiplicity`, which `from_rdkit_mol` prefers (R15).

## RDKit documentation citations (published API reference, rdkit.Chem.rdchem and rdmolops, and the "Getting Started with the RDKit in Python" page)
`Chem.RWMol`, `RWMol.AddAtom` / `AddBond` / `AddConformer(conf, assignId)` / `GetMol`; `Chem.Atom(int)`, `SetFormalCharge`, `SetNoImplicit`, `SetAtomMapNum`; `Chem.Conformer(n)`, `SetAtomPosition`, `Set3D`; `Chem.SanitizeMol(mol, sanitizeOps=...)` and `Chem.SanitizeFlags` (the Getting Started page's partial-sanitization example); `Chem.AssignStereochemistryFrom3D(mol, confId, replaceExistingTags)`; `Mol.SetProp`. Caveat for the auditor: I cited these from the documented API names and did not re-fetch the pages this session. Every behaviour beyond the documented signature is covered by the live tests above.

## Deviations for the auditor
1. The one older-test edit above (`tests/test_adapters.py`), named by mini-requirement 4.
2. The documentation citations were not re-fetched this session (see the caveat above).
3. R15: RDKit's own sanitization may set radical electrons on an undervalent atom; I did not test what it does, and the adapter sets none itself.
