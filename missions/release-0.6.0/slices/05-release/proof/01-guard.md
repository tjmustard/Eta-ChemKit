---
slice: OPR.0.6.0.5
candidate_sha: b56c08f33f4055b7ede1c5c4b1d38f5ed5bf5159
artifact_type: guard
verdict: CLEAR
money_evidence: live 251 passed 0 skipped; parts 1, 2 (1042 passed 7 skipped), 3
  and licence gate exit 0 through the lane; uv.lock equals main
---

# OPR.0.6.0.5 guard proof: release v0.6.0

Start fd92e7c2b081dcd2f1e5974c1ff5100eb0b0da36. Branch feature/v0.6.0-adapters. Builder model claude-sonnet-5-5. No dependency change; `uv.lock` has 0 diff lines against `main`. RDKit's source was not read.

## Gate runs (lane: `timeout -s KILL 120 /usr/bin/time -v`; wall / peak RSS / exit)
- Part 1: 604 passed, 1 skipped; 22.96 s / 76.8 MB / 0.
- Part 2 (15 explicit files + tests/rdkit_check): 1042 passed, 7 skipped; 28.62 s / 170.8 MB / 0. Seven skips, as the SPEC records. An earlier run (1040 passed, 2 failed) showed the stale installed metadata (setup: `uv sync --offline --reinstall-package eta-chemkit`, exit 0) and the lazy-exports pin (lead-approved edit below).
- Part 3: 271 passed; 21.29 s / 59.4 MB / 0 (under 30 s and 300 MB; no part 4). `tests/test_adapters.py` is in it and passes with no rdkit (US8).
- Live module, `CHEMKIT_REQUIRE_RDKIT_CHECK=1 PYTHONPATH=src`, hash-pinned check env (RDKit 2026.09.2, Linux x86-64): 251 passed, 0 skipped; 1.14 s / 90.6 MB / 0.
- Licence gate `uv run python -I tools/licence_gate.py`: 0.06 s / 28.7 MB / 0.

## Older-test edits
`tests/test_core_asset.py:1754` (the per-release pin) and `tests/test_lazy_exports.py:81` (`'0.5.0'` to `'0.6.0'`, lead ruling 09:42Z). `grep -rn "0\.5\.0" tests/` found no other version pin; `chemkit_version="0.5.0"` in test_records.py and test_formal_charges.py is record data, not the package version.

## Checklist: README.md and CHANGELOG.md lines
- Call path `from eta_chemkit.adapters import`: README 347, CHANGELOG 12.
- RDKit from the caller's environment, `[rdkit]` installs nothing (Q-2 A): README 357, CHANGELOG 14-16.
- Tested RDKit 2026.09.2, Linux x86-64: README 362, CHANGELOG 16.
- D-1 with `Chem.AddHs(mol, addCoords=True)`: README 393. D-2 and R9 (Kekule, SETAROMATICITY and FINDRADICALS out): README 400-407, CHANGELOG 25-26.
- R15 radicals and the `eta_chemkit_multiplicity` property: README 416, CHANGELOG 26 and the Notes bullet.
- R3 charged asset with no `formal_charges` refused: README 413, CHANGELOG 26.
- `formal_charges`, R6 drops, R24, `ck-record/2`, v0.5.0 readers refuse /2, `model_copy` limits: README 447-461, CHANGELOG 33-43.
- Fragment placement (+x, 4.0 A, `fragment_gap`), arbitrary coordinates: README 384-385, CHANGELOG 27-28.
- Multiplicity parity in the adapter: README 388, CHANGELOG 29.
- ETKDGv3, seed 61453, one thread, only seed and threads changed (R25), slow embeddings (R19): README 375-377, CHANGELOG 17-20 and Notes.
- Reproducible and not-reproducible lists, stereo counted not judged (R2), R10 Kekule/graph_key: README 425-436, CHANGELOG Notes.
- `embed_3d=False`: depiction coordinates not A, stereo refused (R11), dative `->` refused: README 372-381, CHANGELOG 29-30.
- RDKit log (R18): README 440, CHANGELOG Notes. OIN-SMILES deferred: README 445, CHANGELOG Deferred, `eta_chemkit/adapters/__init__.py` docstring (US9). No `oin` file exists in `src/eta_chemkit/adapters/`.

## Ledger and updater
- `hyper_ledger.py ensure-node --from-spec missions/release-0.6.0/slices/05-release/SPEC.md`: exit 0; skipped `tests/test_core_asset.py` (owned by `core`); appended `missions/release-0.6.0/NOTES.md` to node `eta_chemkit`'s files; nothing dropped. The ledger is tracked and staged with the commit.
- `hypergraph_updater.py --from-diff fd92e7c... --apply --slice OPR.0.6.0.5 --json`: exit 0. Dirty: core, eta_chemkit. Blast radius: adapters, core, eta_chemkit, logging, runners, validators. Unmapped: the mission PROGRESS and slice files and the untracked spec/archive paths. Lore stale mark: ADR-0040 (`lore/MAP.md` and `lore_hypergraph.yml` rewritten; no copy-aside grant, so the write stands).

## Deviations
- The lead's brief said `embed_3d=False` warns on dropped stereo; SPEC R11 and the code refuse. Docs follow the code (the lead's 09:42Z ruling did not change it).
- The live module ran in an env borrowed from an earlier session's scratchpad; its RDKit is 2026.09.2.
