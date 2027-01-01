---
slice: OPR.0.7.0.8
candidate_sha: 0a42353d2327442038af081931a751a7784cf024
artifact_type: guard
verdict: CLEAR
money_evidence: red 47 failed then 57 passed; lane test_cli 344, parts 1-3 (615
  with test_cli, 25.6 s) and gate exit 0; signals 143/129/130 leave no group or
  scratch
swimlane_sha: 0a42353d2327442038af081931a751a7784cf024
---

# Proof: OPR.0.7.0.8 eta-chem run: runners, signals, joint exit rule, post-run writes (guard)

Start 8fe4ce93515d63160edb7dd7f564c12b606c705d; build commit 0a42353. Touched `cli/_commands.py` (`run`), `cli/main.py` (`_Terminated`, handlers, `main` split into `main` and `_main`), `tests/test_cli.py` and the ledger files.

## What changed
- `run ENGINE IN`: `mace` and `uma` raise `MISSING_OPTIONAL_BACKEND` first (exit 3; no read, no runner import, no process). Then `check_input` and `check_outputs(out, record, force)`, then the runner is built with only the options given (`--executable`/`--python` unchanged, ADR-0033), `runner.run(asset, task)` (default `opt` for xtb, `energy` for pyscf; `--task` free). Exit 0 iff `CONVERGED`, else 1. `--record` is `append_jsonl`, `--out` is the slice 07 `_xyz_writer` (exclusive or `--force`, read back); both run after the record exists, a failure is exit 4 with the record on stdout. No `output_asset`: one stderr line, exit unaffected.
- `main`: SIGTERM and SIGHUP handlers raise `_Terminated` (a `BaseException`) and exist only while `main` runs; `main` returns 143 and 129 with one stderr line; SIGINT stays `KeyboardInterrupt`, 130. Previous handlers are restored in a `finally`.
- The stub row and its test (`test_every_unimplemented_command_is_a_stub_...`) are removed (lead ruling 11:10Z): both rows were `run`, so the test is deleted, not guarded.

## Red then green
- Red, tests first: `uv run pytest -q tests/test_cli.py -k "run_ or us5_run or signal or handlers"` -> 47 failed, 10 passed, 61.3 s wall, 71.6 MB, exit 1 (the 61 s is the three signal cases waiting out their 20 s marker timeout against the stub).
- Green, same selection: 57 passed in 2.4 s.

## Lane (each `timeout -s KILL 120 /usr/bin/time -v`, one after the other)
- test_cli: 344 passed, 4.80 s, 62.7 MB, run=manual rc=0
- part 1: 604 passed, 1 skipped, 23.86 s, 76.0 MB, run=manual rc=0
- part 2: 1048 passed, 7 skipped, 30.11 s, 170.2 MB, run=manual rc=0
- part 3 with tests/test_cli.py: 615 passed, 25.61 s, 65.7 MB, run=manual rc=0 (under 30 s, no part 4)
- `uv run python -I tools/licence_gate.py`: run=manual rc=0
No part over 50 s, no kill. The R10 budget test (in test_cli) passes.
R2 case times (pytest `--durations`, whole case including the 5 s group-gone wait): SIGTERM 0.26 s, SIGHUP 0.22 s, SIGINT 0.28 s.

## Proof contract
- US11: fakes only. `--json` parses as `CalculationRecord`; converged 0, max steps 1; absent xtb and absent pyscf give a `MISSING_OPTIONAL_BACKEND` record, exit 1; `mace`/`uma` give `ErrorPayload`, exit 3, with `Popen` patched to fail and a subprocess showing no `eta_chemkit.runners` module loaded; the ADR-0033 test (missing path, bare name, non-executable, both engines) compares status, error codes, command and settings with the runner called directly; the runner-option mapping is checked by a spy (only given options reach it); `--no-preflight` with `--active-bond`, `--profile` with `--no-preflight` and every engine-only option on the wrong engine are exit 2 with empty stdout; `--profile organic --active-bond 0,1` gives the code the runner itself raises; negative `--timeout`/`--threads` (separate and joined) reach the runner, exit 3; `run --help` exits 0 under ascii and C locales; failed `--record` and failed `--out` print the record, exit 4.
- US12: SIGTERM 143, SIGHUP 129, SIGINT 130 mid-run against a fake that writes its process-group id and sleeps 60 s, `TMPDIR` pointed under `tmp_path`: group gone within 5 s, scratch directory empty, stdout empty, one stderr line for SIGTERM and SIGHUP. Handlers are installed only for main's duration and restored, also after a usage error and after a signal (two tests).
- US5: `test_us5_run_rows_...` has nine rows (converged, not converged, absent engine, mace, uma, bad task, existing `--out`, failed `--out` write, failed `--record` write); each is one line that parses with the model its exit code names, no traceback.

## Ledger
`hyper_ledger.py ensure-node --from-spec`: exit 0, no change. `hypergraph_updater.py --from-diff 8fe4ce9 --apply --slice OPR.0.7.0.8 --json`: exit 0, node `cli`; `unmapped` lists only the 16 untracked `spec/archive/` files (present before this slice). Progress executing then executed: exit 0. Field note written.

## Deviations for the auditor
1. The US5 `--json` rows for run are a new parametrised test (`test_us5_run_rows_...`), not new rows in slice 06's `US5_ROWS` test: those rows run against files only, and the lead's rule is no older-test edits beyond the stub row.
2. `run` prints its one "no output structure" stderr line itself instead of returning it in `CommandResult` (which has no stderr field); it is not a write, and `_commands.py`'s docstring says so. `CommandResult` is unchanged.
3. The signal tests start the CLI with `preexec_fn` resetting SIGINT to SIG_DFL, so a lane that ignores SIGINT cannot change what is tested.
4. Licence checks: no new dependency.
