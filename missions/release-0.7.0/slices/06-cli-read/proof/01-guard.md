---
slice: OPR.0.7.0.6
candidate_sha: 72ce13c2aaa064588901a01ade16d1deb7595859
artifact_type: guard
verdict: CLEAR
money_evidence: red 36 failed then 195/195; parts 1-3 and licence gate exit 0; R3 rows marked
---

# Proof: OPR.0.7.0.6 the read-only commands (guard)

Start 8f13da3a714a30619842dfdaeee2756af8158ca0. Built: `cli/models.py` (AlignOutput, ScanOutput, ZMatrixOutput), and `validate`, `diff`, `zmat_convert` in `cli/_commands.py`. Each command calls `_io.check_input` first (lead note 11:08Z).

## Red then green
- Red, tests written first: `uv run pytest -q tests/test_cli.py` -> 36 failed, 159 passed, 2.75 s, 62.5 MB, exit 1 (every new command test; ModuleNotFoundError for `cli.models` and the stub's exit 70).
- Green: 195 passed, 2.71 s, 59.8 MB, exit 0.

## Lane (each `timeout -s KILL 120 /usr/bin/time -v`, one after the other)
- test_cli: 195 passed, 2.71 s, 59.8 MB, exit 0
- part 1: 604 passed, 1 skipped, 25.46 s, 75.7 MB, exit 0
- part 2: 1048 passed, 7 skipped, 31.83 s, 169.8 MB, exit 0
- part 3 with tests/test_cli.py: 466 passed, 23.55 s, 62.7 MB, exit 0 (under 30 s; test_cli stays in part 3)
- `uv run python -I tools/licence_gate.py`: exit 0, 0.06 s, 29.0 MB

## Proof contract
- US6: `validate --json` equals `preflight(...)` (organic default; ts_guess with two bonds); exit 0 passed, 1 not. `ts_guess` without bond and `--active-bond` with organic give INVALID_VALIDATION_INPUT, exit 3. An out-of-range bond index gives the API's own code (INVALID_ATOM_INDEX), exit 3, never 2.
- US7: `diff --json` equals `diff_topology(...)`; exit 1 iff CHEMICALLY_CHANGED (broken-water fixture), else 0. Both inputs are checked before `diff_topology` runs.
- US8: `--to-zmat --json` equals ZMatrixOutput of `xyz_to_zmatrix` with charge and multiplicity (default and explicit flag); `--to-xyz` on that file gives the asset `zmatrix_to_xyz` returns, as JSON and as `write_xyz` text. Both flags: exit 2. Five malformed inputs (not JSON, wrong field type, unknown field, not an object, bad charge) and a non-UTF-8 file give INVALID_ZMATRIX, exit 3, message at most 200 characters, a distinctive marker never on stdout or stderr. An empty row list passes through the API's own code.
- US5: the parametrised test holds all nine rows of item 7; each stdout is one line ending in `\n`, parses with the model its exit code names, and holds no traceback.
- R10 budget test still passes (part of test_cli).

## R3 rows: end-to-end (through `main`) or unit-only (slice 05's `_io` tests)
- R3 (1) malformed ZMatrixOutput: end-to-end.
- R3 (2) path UTF-8 check, and the directory case of (3): directory end-to-end (validate); missing file end-to-end (validate, diff); non-UTF-8 path unit-only.
- R3 (3) 64 MiB ceiling: end-to-end on `zmat --to-xyz` with a sparse 64 MiB + 1 file; FIFO and /dev/zero unit-only.
- R3 (4)-(7) and the OSError-in-check path: unit-only (slice 05), not re-run through these commands.

## Deviation for the auditor
- Older test edited with the lead's approval (row reply 11:09Z, ruling in NOTES): `test_every_unimplemented_command_is_a_stub_that_ends_as_exit_70` lost the validate, diff and zmat convert rows; the align, scan and run rows stay. Nothing else older was touched; `tests/_fake_engines.py` untouched.
- `NOTES.md` lead note included in the commit.

## Ledger
`hyper_ledger.py ensure-node --from-spec`: cli, no change. `hypergraph_updater.py --from-diff 8f13da3 --apply --slice OPR.0.7.0.6 --json`: exit 0; cli dirty. Licence: no new dependency (pydantic already in the tree, imported lazily).
