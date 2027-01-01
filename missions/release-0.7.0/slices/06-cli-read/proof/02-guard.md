---
slice: OPR.0.7.0.6
candidate_sha: fa343dc7f007c4ec2acde26135d2cac7d7e198d4
artifact_type: guard
verdict: CLEAR
money_evidence: red 11 failed then 207/207; parts 1-3 and gate exit 0; no input
  echo, control chars escaped
---

# Proof: OPR.0.7.0.6 iteration 2, no input echo in --to-xyz errors (guard)

Start 8f13da3a714a30619842dfdaeee2756af8158ca0; first build 08fae3b; audit FAIL 1/5 (an unknown key reached the error message and stderr as a raw escape).

## Fix (cli/ only)
1. `_commands._safe_location`: the error location keeps integer indexes and the field names of `ZMatrixOutput` and `ZMatrixRow`; any other key becomes `<unknown field>`.
2. A `ChemKitError` raised by the row model while parsing the input (it carries the key) becomes the fixed message "not a valid ZMatrixOutput: a row is not a valid Z-matrix row". Decision: its own code is dropped, the code is always INVALID_ZMATRIX. Errors raised by `zmatrix_to_xyz` itself still pass through with their own code (unchanged, tested).
3. `_io.clean` escapes C0, DEL and C1 characters as `\xNN`. `main` applies it to every message put in an ErrorPayload (`model_copy`) or printed to stderr (errors and failed-write lines), so a control character in a file name is escaped too.

## Red then green
- Red, tests first: `uv run pytest -q tests/test_cli.py` -> 11 failed (8 key cases, 2 file-name cases, 1 `clean`), 196 passed, 2.51 s, 65.6 MB, exit 1.
- Green: 207 passed, 2.38 s, 60.0 MB, exit 0.
- New tests: a marker key and an escape-sequence key (ESC, BEL), each at top level next to all three valid fields and inside a row, each under `--json` and plain: exit 3, marker never on stdout or stderr, no ESC or BEL byte on either, payload code INVALID_ZMATRIX and at most 200 characters. A wrong `charge` still names `charge` in the location. A file name holding ESC, BEL and a C1 character is escaped in `validate` output, plain and `--json`. `clean` unit test.

## Lane (each `timeout -s KILL 120 /usr/bin/time -v`, one after the other)
- test_cli: 207 passed, 2.38 s, 60.0 MB, exit 0
- part 1: 604 passed, 1 skipped, 23.79 s, 76.1 MB, exit 0
- part 2: 1048 passed, 7 skipped, 29.96 s, 169.9 MB, exit 0
- part 3 with tests/test_cli.py: 478 passed, 25.35 s, 63.3 MB, exit 0
- `uv run python -I tools/licence_gate.py`: exit 0, 0.14 s, 28.8 MB

## Ledger
`hypergraph_updater.py --from-diff 8f13da3 --apply --slice OPR.0.7.0.6 --json`: exit 0. Progress executing then executed: exit 0. No dependency change. Touched only cli/_io.py, cli/main.py, cli/_commands.py and tests/test_cli.py.
