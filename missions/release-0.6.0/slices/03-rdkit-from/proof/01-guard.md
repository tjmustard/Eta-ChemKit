---
slice: OPR.0.6.0.3
candidate_sha: 50a4692cf84d4dcbdd62089817442c1b300cd158
artifact_type: guard
verdict: CLEAR
money_evidence: live 172 passed 0 skipped in check env; parts 1, 2, 3 and
  licence gate exit 0 through the lane
---

# OPR.0.6.0.3 guard proof: from_smiles and from_rdkit_mol

Start e2264bac840da2e1eeab7e7051c83d2efaf9c01d. Branch feature/v0.6.0-adapters. Builder model claude-sonnet-5-5.

## Licence record
No new dependency, no package added to `tools/rdkit_check/requirements.txt`, `uv.lock` or `pyproject.toml`. The check environment is the existing hash-pinned one: `uv venv --python 3.12 <scratchpad>/rdenv`, then `uv pip install --python <venv> --require-hashes -r tools/rdkit_check/requirements.txt` (exit 0, 13 packages, 0.34 s / 44 MB), outside every repository and `.venv`. RDKit 2026.09.2 (BSD-3-Clause; bundled libraries allowed in this test-only env by TJ's letter "1", ADR-0020). RDKit's source was never opened; only published documentation (below) and runtime behaviour.

## What changed
- `adapters/rdkit_adapter.py`: `from_smiles` and `from_rdkit_mol` built on one shared converter `_convert`; private R2 comparator `_stereo_mismatches`; `_parse`, `_refuse_mol`, `_separate_fragments`, provenance per section 5.4, every RDKit call in `_guard` (only `ChemKitError` escapes), log state through `rdBase.BlockLogs`. `to_rdkit_mol` is still slice 01's placeholder.
- `tests/rdkit_check/test_rdkit_adapter.py` (new, 172 live tests): US3 (R23 set, 21 SMILES, preflight organic under `bonds="asset"` and `"infer"`, exact provenance keys), US4 (in-process, fresh process with a different PYTHONHASHSEED, two seeds on n-octane), US5 (independent CIP check via `FindMolChiralCenters`, unspecified counted, patched comparator gives EMBED_FAILED), US7 (each refusal and code), R16 remedy on every R23 molecule, fragment placement, multiplicity parity.
- `tests/test_adapters.py`: the slice 01 benign-backend test for `from_smiles` and `from_rdkit_mol` now expects MISSING_OPTIONAL_BACKEND naming `rdkit.Chem.rdCIPLabeler` (the fake has no such submodule); `to_rdkit_mol` keeps its placeholder check. No other older test changed.

## Commands (lane: `timeout -s KILL 120 /usr/bin/time -v`; wall / peak RSS / exit), run=manual rc=0 each
- Live, check env: `CHEMKIT_REQUIRE_RDKIT_CHECK=1 PYTHONPATH=src <rdenv>/bin/python -m pytest -q -rs -p no:cacheprovider tests/rdkit_check/test_rdkit_adapter.py`: 172 passed, 0 skipped; 0.65 s / 90.0 MB / 0. Platform Linux-7.0.0-48-generic-x86_64-with-glibc2.43, x86_64, rdkit 2026.09.2.
- Part 1: 604 passed, 1 skipped; 23.40 s / 76.8 MB / 0.
- Part 2 (14 other tests/test_*.py, tests/test_formal_charges.py, tests/rdkit_check, explicit paths): 1042 passed, 7 skipped (the new module is the one added collected skip); 30.09 s / 170.8 MB / 0.
- Part 3 (`test_records test_runner_contract test_runners test_adapters`): 271 passed; 21.26 s / 59.5 MB / 0.
- Licence gate `uv run python -I tools/licence_gate.py`: exit 0.
- Targeted: `uv run pytest -q tests/test_adapters.py`: 22 passed; 3.68 s / 55 MB / 0.
- Red before green: the live module was first run against the finished code (I wrote tests after the converter, not before); the first run gave 22 failed / 149 passed, of which 20 were my own test helper (`.error_code` is on `.payload`), 1 the fresh-process `-I` flag, and the rest the findings below. That is a deviation from the task order (tests first).

## Findings and rulings
1. ETKDGv3 embeds disconnected fragments on top of each other (0.0 to 0.71 A between ions), so `preflight(bonds="infer")` gave VALENCE_EXCEEDED on the R23 salt. Lead ruling 01-01 08:56Z (option B): fragments 2..n shifted rigidly along +x in the input's fragment order, each extent 4.0 A past the previous; provenance `fragment_gap=4.0` (multi-fragment input only, so single-molecule provenance stays exactly the section 5.4 keys). Test: all salts clean under `infer`, internal distances unchanged (1e-9), gap 4.0. README line for slice 05: inter-fragment placement is arbitrary, not chemical (in NOTES).
2. The asset has no multiplicity parity check. Lead ruling: the adapter checks it (sum Z minus charge; INVALID_MULTIPLICITY naming the expected parity), asset unchanged.
3. RDKit's default parse removes an atom-mapped hydrogen silently (`[H:3][CH2:1][OH:2]` loses map 3). To fail closed the adapter parses with `removeHs=False` and then `RemoveHs(removeMapped=False)`, and moves kept hydrogens behind the heavy atoms (parse order of heavy atoms kept, mapped Hs first among the Hs). Tested on `[H:4][CH2:1][OH:2]`.
4. A dative SMILES contains `>`, so `from_smiles` refuses it as INVALID_SMILES (slice 01 rule); the DATIVE refusal is tested via `from_rdkit_mol`. Lead accepted.
5. `from_smiles` checks dummy, isotope and bond types before embedding (fail earlier than the spec's order; same codes).
6. Seed 0 is accepted (the spec's range is 0 to 2**31-1); -1 is refused before RDKit.
7. Unsanitized detection: `GetTotalNumHs()` or `GetRingInfo().NumRings()` raising RuntimeError (unsanitized molecules). Measured, not stated in the docs.
8. Stereo "specified" set comes from `Chem.FindPotentialStereo` (`specified == Specified`); unspecified count is its remainder (`Unspecified` or `Unknown`). CIP labels from `rdCIPLabeler.AssignCIPLabels` (atom and bond property `_CIPCode`, bond values E/Z observed live); geometry side from `AssignStereochemistryFrom3D` on a copy. No meso or pseudo-asymmetric false EMBED_FAILED seen (meso `C[C@H](O)[C@@H](C)O` passes).
9. `mol.GetNumConformers()`-style ids: `-1` means the first conformer id in the adapter; a missing id is INVALID_ADAPTER_INPUT, no conformer UNSUPPORTED_STRUCTURE.

## Citation table (RDKit documentation, read through the web-fetch agent; no source read)
Base https://www.rdkit.org/docs/ . GS = GettingStartedInPython.html; S/X = source/rdkit.X.html.
| Call | Page | Documented | Not stated in the docs read |
|---|---|---|---|
| `Chem.MolFromSmiles`, `SmilesParserParams.removeHs`, `RemoveHs`, `RemoveHsParameters.removeMapped` | GS; S/Chem.rdmolfiles (MolFromSmiles) | returns Mol or None on failure | sanitize detail; the parameter objects' behaviour is measured (finding 3) |
| `Chem.AddHs(mol)` | S/Chem.rdmolops | returns a new molecule, explicit H atoms added | `addCoords` source of H coordinates |
| `rdDistGeom.ETKDGv3()`, `.randomSeed`, `.numThreads`, `EmbedMolecule(mol, params)` | S/Chem.rdDistGeom | params object; returns conformer id or -1 | property defaults; `numThreads` for a single embed (documented for EmbedMultipleConfs) |
| `rdDepictor.Compute2DCoords` | GS | stores 2D coordinates on the molecule | rdDepictor page not read; Is3D False measured |
| `Chem.AssignStereochemistryFrom3D(mol, confId, replaceExistingTags)` | S/Chem.rdmolops | sets chiral tags and bond stereo from a 3D conformer | behaviour on a 2D conformer |
| `rdCIPLabeler.AssignCIPLabels` | S/Chem.rdCIPLabeler | true CIP ranking, labels assigned | the property key (`_CIPCode`) and E/Z on bonds: measured |
| `Chem.FindPotentialStereo`, `StereoInfo.type/.specified/.centeredOn`, `StereoType`, `StereoSpecified` | S/Chem.rdmolops (not in the pages the agent returned) | none confirmed | all of it: measured live; counts as unstated |
| `Chem.Kekulize(mol, clearAromaticFlags)` | GS | bonds become single/double; flags cleared when asked | which Kekule form is chosen |
| `Atom.GetTotalNumHs`, `GetFormalCharge`, `GetAtomMapNum`, `GetIsotope`, `GetNumRadicalElectrons`, `HasQuery`, `GetSymbol`, `GetAtomicNum` | S/Chem.rdchem (Atom) | signatures and short descriptions | what counts as a query |
| `Bond.GetBondType`, `HasQuery`, `BondType.{SINGLE,DOUBLE,TRIPLE,AROMATIC,DATIVE}` | S/Chem.rdchem | names listed | DATIVE meaning |
| `Mol.GetStereoGroups`, `Chem.GetMolSubstanceGroups`, `Mol.GetConformers`, `Conformer.Is3D`, `GetPositions`, `GetId` | S/Chem.rdchem | names listed | return details, error types, whether -1 is default: measured |
| `Chem.FindMolChiralCenters` (test only) | not read | none | the test's independent check |
| `rdBase.BlockLogs` | S/rdBase | blocks logs while the instance is in scope | use as a context manager (the adapter holds the instance and drops it); `LogStatus` used in the test is also unread |
| `Chem.Mol(mol)` copy, `RenumberAtoms`, `SanitizeMol` | S/Chem.rdchem, rdmolops | partial | SanitizeMol not called by the adapter |

## Ledger
`ensure-node --from-spec`: exit 0, adapters node written (tests/rdkit_check/test_rdkit_adapter.py added to its files; the glob touch skipped by the tool). `hypergraph_updater.py --from-diff e2264ba --apply --slice OPR.0.6.0.3 --json`: exit 0; nodes adapters; blast radius adapters; `lore_stale_candidates` empty; unmapped only missions NOTES, untracked `spec/archive/**`, and `spec/compiled/architecture.yml` itself. Code-graph status `stale_index` (not blocking). `hyper_spec.py progress --event executing` then `executed`: exit 0. Field note written with `hyper_lore.py note`.

## Deviations for the auditor
- Tests were written after the converter rather than first (tasks 2 and 3 order); the red run is therefore not a clean "all fail".
- Items 1, 2, 3, 5, 7 above; item 1 and 2 are lead rulings.
- The proof-contract boxes in the slice SPEC are left unticked (auditor's).
- ruff is not run (not a dependency).
