---
slice: OPR.0.7.0.11
candidate_sha: 6f6e710
artifact_type: guard
verdict: CLEAR
money_evidence: red 16 failed then 28 passed; lane parts 1-4 and gate rc0; help
  walk rejects unknown commands and dangling options (exit 2)
---

# Proof: OPR.0.7.0.11 iteration 2, help pre-scan and spec test (guard)

Start a57f09b172756f6eff9bbec8fb70f5e0165dab90; build commit 6f6e710. Touched `cli/main.py` (`_help_text`), `tests/test_cli.py`, the audit_failed marks (mission and slice PROGRESS), ledger (updater exit 0, node `cli`).

## Item 1: help pre-scan
`_help_text` now walks the tokens before the first `--help`: each must be a known command of the node reached so far, or an option of that node (a flag, `--opt=value`, or an option with a value token that comes before `--help`); a leaf's other tokens are positionals. Otherwise it returns None and `command.main` parses, so an unknown command gives "No such command" and a dangling or unknown option gives a usage error, exit 2, usage on stderr, stdout empty (also with `--json`). No typer internal is used (click's `params`, `opts`, `secondary_opts`, `is_flag`, `commands`, `get_help`).
Rows (auditor's table plus two): `bogus --help`, `bogus --help --json`, `scan bogus --help`, `zmat nope --help`, `validate --profile --help`, `run --task --help`, `validate --bogus --help`, `--bogus --help`; each with and without `--json`: exit 2, empty stdout, usage on stderr. Valid rows keep exit 0 and load no forbidden module (subprocess, `-I`): `--help`, `scan --help`, `scan dihedral --help`, `zmat convert --help`, `validate --profile organic --help`, `validate --profile=organic --help`, `validate --json --help`, `run xtb --timeout -5 --help`, `scan dihedral --start -inf --help`, `run --help --bogus` (first `--help` wins, as under argparse).

## Item 2: spec test by behaviour
`test_typer_app_equals_the_command_spec` no longer reads `type_descriptor`; it reads names, required, default, repeatable, flag and metavar from click's public param attributes. New `test_every_declared_choice_parses_and_a_non_choice_is_a_usage_error`: for each of the 12 declared choices (4 engines, 3 + 3 profiles, 2 modes) the Typer app parses it (public `command.main`, non-standalone) and yields it; one non-choice per choice field gives exit 2, usage on stderr, empty stdout. No upper pin on typer.

## Red then green
- Red (tests first): `uv run pytest -q tests/test_cli.py -k "declared_choice or after_an_unknown or well_formed_help or equals_the_command"` -> 16 failed (the reject rows), 12 passed, 1.39 s wall, 76.5 MB, exit 1 (the choice test's count assertion was first wrong, fixed to 12 before the red run above).
- Green, same selection: 28 passed, 0.85 s, 59.0 MB, exit 0.

## Lane (each `timeout -s KILL 120 /usr/bin/time -v`, one after the other)
- part 1: 604 passed, 1 skipped, 22.83 s, 76.1 MB, run=manual rc=0
- part 2: 1050 passed, 7 skipped, 29.56 s, 170.2 MB, run=manual rc=0
- part 3 (records, runner_contract, runners, adapters): 271 passed, 20.94 s, 59.6 MB, run=manual rc=0
- part 4 (tests/test_cli.py): 397 passed, 13.63 s, 64.7 MB, run=manual rc=0
- `uv run python -I tools/licence_gate.py`: 19 packages, 0 failures, run=manual rc=0
No part over 50 s, no kill. Usage-text assertions edited: none.

## Deviations for the auditor
1. The walk treats every non-option token on a leaf as a positional, so `run --help --bogus` and `diff a b c --help` still show help, as argparse did.
