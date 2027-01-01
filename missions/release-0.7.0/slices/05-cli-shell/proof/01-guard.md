---
slice: OPR.0.7.0.5
candidate_sha: dae6ffb4f2e683458185177bd0ced8ef3e5a2ea6
artifact_type: guard
verdict: CLEAR
money_evidence: new tests red 148/149 then 149/149; part 3 + test_cli 22.77 s so
  test_cli joins part 3; parts 1-3, lazy and gate exit 0
---

# Proof: OPR.0.7.0.5 the eta-chem shell (guard)

Start 5290be88ee565934c45de415c0d4d6a4fc99ddc0. Branch feature/v0.7.0-cli.

## Change
- `src/eta_chemkit/cli/`: `__init__.py` (lazy `_LAZY` for AlignOutput, ScanOutput, ZMatrixOutput from `cli.models`, not yet written, so not tested here), `__main__.py`, `main.py` (`COMMANDS` as frozen dataclasses, argparse builder, exit mapping), `_io.py` (stdlib only), `_commands.py` (six stubs raising NotImplementedError).
- `pyproject.toml`: `[project.scripts] eta-chem = "eta_chemkit.cli.main:main"`. `uv.lock` unchanged (an editable project's script is not locked). No dependency added, `[cli]` still empty.
- `tests/test_cli.py`: 149 tests. No older test and not `tests/_fake_engines.py` touched.

## US4: import budget
- Red, before any `cli/` code: `uv run pytest tests/test_cli.py -q` -> 148 failed, 1 passed (the environment baseline), 2.50 s, 61.1 MB, exit 1.
- Green: 149 passed, 1.93 s, 57.1 MB, exit 0. Each of `--help`, `--version`, and `validate|diff|align|scan dihedral|zmat convert|run --help` runs in its own `-I` subprocess on `main(argv)`, `runpy.run_module("eta_chemkit.cli")` and the installed `eta-chem` console_scripts entry point (24 + 3 cases x 3 paths); no §5.5 prefix in `sys.modules`; a baseline `-I -c pass` check fails as "environment preloads X". The console script was installed by `uv sync --offline --reinstall-package eta-chemkit` (exit 0, 0.23 s).
- The choices equality test passes (profiles = `PROFILES`, engines = the record's `engine` Literal and both runners' `_engine`, modes `double`/`single`).
- Mutation: `import numpy` at the top of `main.py` -> 24 budget cases FAIL; restored, 149 pass.

## US5 (shell): exit table
- 33 R6 usage cases x with and without `--json`: exit 2, stdout empty, usage on stderr (includes the three exclusive pairs, engine-only options given to the other engine, bad `I,J` and `i,j,k,l`, a value outside `choices`).
- R3 rows, each with its code and exit: (2) invalid-UTF-8 path, no surrogate in message or JSON; (3) missing, directory, FIFO, `/dev/zero`, 64 MiB + 1 byte refused, exactly 64 MiB accepted; (4) OSError in a check and in a pending write -> `IO_ERROR`; (5) MemoryError -> `RUNTIME_ERROR` "out of memory", exit 3; (6) `PYTHONIOENCODING=ascii` gives UTF-8 bytes on stdout and a backslash-escaped stderr line; (7) closed pipe -> exit 141, stderr empty.
- Exit 0/1 carry the model on one line; exit 3 is an `ErrorPayload` under `--json` and `[CODE] message` on stderr otherwise; a failed write gives the model on stdout and exit 4 with earlier writes kept; KeyboardInterrupt 130; an unexpected exception (each stub) 70 with a traceback and empty stdout.
- R1 (a) `check_outputs`: existing `--out` refused without `--force` (dangling symlink counts as present), `--force` refuses a directory, parent missing/not a directory/not writable, `--out-dir` rules (stale `frame_*.xyz` refused, own names allowed under `--force`, the CLI deletes nothing), `--record` rules; nothing created by any check.
- R1 (b) `write_new`: writes UTF-8 bytes; refuses an existing file and a symlink (live or dangling) and writes through neither; a target created after the check is kept; no hard links -> `IO_ERROR`, no replace; no temp file in any case.
- Mutation: `os.link` -> `os.replace` in `write_new` -> 4 write_new tests FAIL; restored.

## R20: part 3 or part 4
Part 3 with `tests/test_cli.py` (420 tests): 22.77 s wall, 60.7 MB, exit 0 (part 3 alone, 271 tests: 21.12 s, 58.3 MB). Under 30 s, so `tests/test_cli.py` JOINS part 3; there is no part 4. Also in NOTES.md.

## Lane (each `timeout -s KILL 120 /usr/bin/time -v`, one after the other)
- tests/test_cli.py: 149 passed, 1.93 s, 57.1 MB, exit 0
- part 3 + test_cli: 420 passed, 22.77 s, 60.7 MB, exit 0
- part 3 alone: 271 passed, 21.12 s, 58.3 MB, exit 0
- tests/test_lazy_exports.py: 9 passed, 1.46 s, 43.9 MB, exit 0
- part 1: 604 passed, 1 skipped, 25.76 s, 75.2 MB, exit 0
- part 2: 1048 passed, 7 skipped, 32.56 s, 169.3 MB, exit 0
- `uv run python -I tools/licence_gate.py`: exit 0 (13 packages, 0 failures)
No part passed 50 s and none was killed.

## Licence
Standard library only (argparse, os, stat, secrets, importlib, traceback, dataclasses). No dependency added, no third-party code read.

## Ledger
`ensure-node --from-spec ... --dimension Module`: new node `cli` written (files tests/test_cli.py, missions/release-0.7.0/NOTES.md; the glob and pyproject.toml/uv.lock were skipped: glob, owned by eta_chemkit). Then `ensure-node --id cli --files 'tests/test_cli.py,missions/release-0.7.0/NOTES.md,src/eta_chemkit/cli/**' --depends-on core,geom,validators,runners,logging` (the recorded entries plus the glob; depends_on per §5.8). `hypergraph_updater.py --from-diff 5290be8 --apply --slice OPR.0.7.0.5 --json`: exit 0; nodes cli, eta_chemkit dirty; no lore stale candidates.
