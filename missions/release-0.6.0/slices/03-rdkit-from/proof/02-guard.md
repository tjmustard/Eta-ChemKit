---
slice: OPR.0.6.0.3
candidate_sha: e4e028eaf41d0227fc25772b17fccfabcf7bb464
artifact_type: guard
verdict: CLEAR
money_evidence: live 179 passed 0 skipped; U1-U3 each fail under mutation in the
  full run; parts 1, 2, 3 and licence gate exit 0 through the lane
---

# OPR.0.6.0.3 guard proof, iteration 2: the three audit FAIL items

Start e2264bac840da2e1eeab7e7051c83d2efaf9c01d (slice Start); iteration 1 commit 91cdcd22951eadab75536338c75f16af4e67e4e5. Builder model claude-sonnet-5-5. No dependency change; the check env is the hash-pinned one rebuilt earlier in the scratchpad (outside every repository and `.venv`), RDKit 2026.09.2, Linux x86-64. No RDKit source read.

## Fixes
- **U1** `_stereo_scan` now runs `Chem.FindPotentialStereo` on a copy (`Chem.Mol(mol)`), so nothing writes `_chiralAtomRank` or computed properties onto the caller's molecule. `test_from_rdkit_mol_leaves_the_callers_molecule_alone` (6 molecules: polycyclic aromatic, R/S, E/Z, unspecified centre, salt, radical) and `test_a_refused_molecule_is_not_touched_either` compare `mol.ToBinary(Chem.PropertyPickleOptions.AllProps)`, the conformer bytes and the bond types before and after.
- **U2** `fragment_gap` is in `_ADAPTER_KEYS`, so an inherited one is stripped (R13). `from_rdkit_mol` writes its own `fragment_gap` only when the input has more than one fragment AND the geometry it reads has from_smiles' placement (consecutive fragment x extents 4.0 A apart within 1e-6). Reason: `from_rdkit_mol` never moves atoms, so an unconditional "4.0" on an arbitrary user geometry would be a false claim; a salt from `from_smiles` gets exactly one fresh `fragment_gap`, as the row asks. Test `test_fragment_gap_is_an_adapter_key_r13`: round trip gives `4.0`; a single molecule with an inherited gap loses it; an overlapped multi-fragment geometry carrying an inherited gap loses it and gets none.
- **U3** `test_r18_the_adapter_blocks_rdkit_logs_and_restores_them` runs fresh subprocesses (order cannot mask it): a control run shows RDKit's own "Failed parsing SMILES" line reaches stderr; the adapter run (bad SMILES, a salt, a molecule) gives `rdBase.LogStatus()` unchanged, and stderr holds exactly one such line, the final plain call after the adapter returned (so the adapter blocked its own parse error and restored logging). This replaces the order-dependent test and also pins R18's "blocks the log".

## Mutations (full module run, check env; each restored afterwards; final file equals the fixed one)
| Mutation | Result |
|---|---|
| `FindPotentialStereo(mol)` on the caller's mol (U1 reverted) | 7 failed, 172 passed (all six parametrised cases and the refused-molecule test) |
| `_Quiet.__exit__` keeps the blocker in a module list (never released) | 1 failed (`test_r18_...`), 178 passed |
| `_Quiet.__enter__` does not block | 1 failed (`test_r18_...`), 178 passed |
| `fragment_gap` removed from `_ADAPTER_KEYS` | 1 failed (`test_fragment_gap_is_an_adapter_key_r13`), 178 passed |
Unmutated: 179 passed. Note I did not re-run the iteration-1 code against the new U1 test as a separate checkout; the U1 mutation above is the same defect (scanning the caller's molecule) on the fixed file.

## Commands (lane `timeout -s KILL 120 /usr/bin/time -v`; wall / peak RSS / exit), run=manual rc=0 each
- Live: `CHEMKIT_REQUIRE_RDKIT_CHECK=1 PYTHONPATH=src <rdenv>/bin/python -m pytest -q -rs -p no:cacheprovider tests/rdkit_check/test_rdkit_adapter.py`: 179 passed, 0 skipped; 1.02 s / 90.5 MB / 0.
- Part 1: 604 passed, 1 skipped; 22.39 s / 76.7 MB / 0.
- Part 2 (explicit paths, incl. tests/test_formal_charges.py and tests/rdkit_check): 1042 passed, 7 skipped; 29.21 s / 170.7 MB / 0 (under 45 s).
- Part 3: 271 passed; 21.51 s / 59.5 MB / 0 (under 30 s).
- Licence gate `uv run python -I tools/licence_gate.py` (timeout-wrapped): exit 0.

## Ledger
`ensure-node --from-spec`: no change. `hypergraph_updater.py --from-diff e2264ba --apply --slice OPR.0.6.0.3 --json`: exit 0, nodes adapters, blast radius adapters, code graph stale_index (not blocking). `hyper_spec.py progress --event executing` (with `escape_tracking: v1`) then `executed`: exit 0. The auditor's uncommitted `audit_failed` marks (mission PROGRESS, slice PROGRESS, slice SPEC) are committed with this fix.

## For the auditor
- U2: my from_rdkit_mol sets `fragment_gap` only for from_smiles' placement (above); say if you want it unconditional for any multi-fragment input.
- The proof-contract boxes stay unticked.
