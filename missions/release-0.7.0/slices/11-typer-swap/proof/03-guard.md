---
slice: OPR.0.7.0.11
candidate_sha: 369e7e6
artifact_type: guard
verdict: CLEAR
money_evidence: red 27 failed then 61 passed; lane parts 1-4 and gate rc0;
  values and --version checked before --help
---

# Proof: OPR.0.7.0.11 iteration 3, values before --help and --version --help (guard)

Start 69db08a6e299da3ca65a054a168bf2d8948c0f8f; build commit 369e7e6. Touched `cli/main.py` (`_value_ok`, `_BadValue`, `_help_text`, `_parse`), `tests/test_cli.py`, the audit marks and the lead's NOTES line (committed with the fix), ledger (updater exit 0, node `cli`).

## Item 1: values before --help
The walk checks each option value and each leaf positional with `COMMANDS`' own type and choices (`_value_ok`: `int`, `float`, `_int_pair`, `_int_quad`, literal choices; stdlib only). Finding while building it: click ends at the eager `--help` before it converts any value, so falling through to `command.main` with `--help` still exited 0. A rejected value therefore returns `_BadValue`: `main` parses argv without that `--help`, so the framework reports the usage error (exit 2, usage on stderr, stdout empty also under `--json`); if the framework unexpectedly accepted it, `_parse` still returns 2 and dispatches nothing. Negative numbers are values (`--start -inf`, `--atoms -1,0,1,3`, `--threads -1`, `--active-bond -1,2`).
Rows added to HELP_REJECTED (each with and without `--json`): `validate --profile nope`, `validate --profile=nope`, `run nwchem`, `run xtb --threads 1.5`, `run xtb --timeout x`, `run xtb --profile nope`, `scan dihedral --start x`, `--mode triple`, `--atoms 1,2`, `--atoms a,b,c,d`, `validate --active-bond 1`, `--active-bond 1,x`, `run xtb --active-bond 1,2,3` (all followed by `--help`): exit 2. Rows added to HELP_ACCEPTED (exit 0, no forbidden module): a valid choice for run, `--threads -1`, the negative-number scan row, `--active-bond -1,2`, a repeated `--active-bond`, `--mode single`, `diff a b c`, and `run xtb --python p --help`.
**Value classes the walk does not check** (argparse ended the parse at `--help` too): required options and arguments that are missing; the R6 exclusive groups and engine-only options (`_check_shape`), so `run xtb --python p --help` is help, exit 0; extra positionals; a value attached to a flag (`--json=x`, falls through to the framework's usage error). Where the walk and the framework could disagree on a value (e.g. a string int() accepts that pydantic would refuse), the walk is the one COMMANDS' converters define, as main's own parse uses them.

## Item 2: --version before --help
`--version` (at the root, before `--help`) returns None from the walk, so the framework prints the version, exit 0; `--help --version` prints help. `test_version_before_help_prints_the_version`. Docstring and inline comments updated.

## Red then green
- Red (tests first): `uv run pytest -q tests/test_cli.py -k "after_an_unknown or well_formed_help or version_before"` -> 27 failed, 34 passed, 2.32 s wall, 77.9 MB, exit 1.
- Green, same selection: 61 passed, 1.44 s, 58.7 MB, exit 0.

## Lane (each `timeout -s KILL 120 /usr/bin/time -v`, one after the other)
- part 1: 604 passed, 1 skipped, 28.75 s, 75.8 MB, run=manual rc=0
- part 2: 1050 passed, 7 skipped, 32.94 s, 170.6 MB, run=manual rc=0
- part 3: 271 passed, 20.98 s, 59.6 MB, run=manual rc=0
- part 4 (tests/test_cli.py): 432 passed, 15.04 s, 65.1 MB, run=manual rc=0
- `uv run python -I tools/licence_gate.py`: 19 packages, 0 failures, run=manual rc=0
No part over 50 s, no kill. Usage-text assertions edited: none.
