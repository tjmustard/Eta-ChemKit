---
slice: OPR.0.7.0.7
candidate_sha: 80289f8d342959f560f5978bcb57c3b5d5ae62ce
artifact_type: guard
verdict: CLEAR
money_evidence: red 7 failed then 289/289; parts 1-3 and gate exit 0; negative
  int lists exit 3, R7 verbatim in any locale, already-written cleaned
swimlane_sha: 80289f8d342959f560f5978bcb57c3b5d5ae62ce
---

# Proof: OPR.0.7.0.7 iteration 2, negative integer lists, verbatim R7 help, clean already-written (guard)

Start b824a5879427a9c1479d0966bd7f25268b84af92 (iteration 1 close); first build be0fc8e; audit FAIL 1/5 (three items). Fix commit 80289f8. Touched `cli/main.py`, `cli/_io.py`, `tests/test_cli.py` and the ledger files.

## Fix
1. `main._join_negative_numbers` now also joins `int_pair` and `int_quad` options (`--atoms`, `--active-bond`): `-1,0,1,3` becomes `--atoms=-1,0,1,3` when every comma part is an integer, so the API gives `INVALID_ATOM_INDEX` (exit 3). `-1,abc` and a wrong-length list stay exit 2 (argparse or the converter).
2. `--mode` help carries R7's sentence verbatim with the Greek delta. `_io.setup_streams` reconfigures stdout to UTF-8 before argparse prints, so help exits 0 under `PYTHONIOENCODING=ascii` and `LC_ALL=C`; a closed pipe is still 141.
3. The "already written:" line goes through `_io.clean`.

## Red then green
- Red, tests first: `uv run pytest -q tests/test_cli.py` -> 7 failed, 282 passed, 2.73 s, 74.1 MB, exit 1 (negative atoms, negative active-bond, R7 help in three locales, unescaped already-written under json and plain).
- Green: 289 passed, 2.60 s, 61.9 MB, exit 0. New tests: negative `--atoms` and `--active-bond` (separate and joined) give exit 3 with the API code; `-1,abc` and wrong-length lists stay exit 2 with empty stdout; the exact R7 sentence in `scan dihedral --help` (COLUMNS=2000) under ascii, C locale and utf-8, exit 0, no traceback; help into a closed pipe under ascii is 141 with empty stderr; a `--out-dir` holding ESC with frame_0002 failing shows no raw ESC on stderr or stdout, plain or `--json`.

## Lane (each `timeout -s KILL 120 /usr/bin/time -v`, one after the other)
- test_cli: 289 passed, 2.60 s, 61.9 MB, run=manual rc=0
- part 1: 604 passed, 1 skipped, 22.69 s, 75.8 MB, run=manual rc=0
- part 2: 1048 passed, 7 skipped, 29.64 s, 170.0 MB, run=manual rc=0
- part 3 with tests/test_cli.py: 560 passed, 23.45 s, 65.1 MB, run=manual rc=0
- `uv run python -I tools/licence_gate.py`: run=manual rc=0
No part over 50 s, no kill.

## Ledger
`hypergraph_updater.py --from-diff b824a58 --apply --slice OPR.0.7.0.7 --json`: exit 0, node `cli`. Progress executing then executed: exit 0. The auditor's audit_failed marks (mission PROGRESS, slice PROGRESS, SPEC) are committed with the fix. Slice 11's requirements are in the mission NOTES.

## Deviations
None beyond iteration 1's, which the audit accepted, except item 2 of iteration 1 (ASCII help) and item 3 (`--atoms -1,...`), both now fixed.
