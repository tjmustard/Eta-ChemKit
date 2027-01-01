---
slice: OPR.0.7.0.5
candidate_sha: 283ed1c308f44774089cf9406a6bc8936780b4c8
artifact_type: guard
verdict: CLEAR
money_evidence: red 11/161 then 161/161; help/version closed pipe 141; out-dir
  D/ accepted; cli node files exact; parts 1-3 and gate exit 0
---

# Proof: OPR.0.7.0.5 the eta-chem shell, iteration 2 (guard)

Start 5290be88ee565934c45de415c0d4d6a4fc99ddc0; first build dcabb0c; audit FAIL 1/5 (U1-U3). Corrects proof/01-guard.md's counts: the true figures are 32 R6 usage cases (64 runs) and 8 argv x 3 paths = 24 budget cases.

## Fixes
- U1: `main` flushes `sys.stdout` after argparse's help or version output and after every command, turning a `BrokenPipeError` into `silence_stdout()` and exit 141 (it exited 120 at interpreter shutdown). New test: `--help`, `--version` and `run --help` into a closed pipe on `main`, `runpy` and the installed console script: exit 141, stderr empty (9 cases).
- U2: `check_outputs` strips trailing `/` from `--out-dir` before the checks. New tests: an absent `D/` and `D//` with an existing parent pass and create nothing; an existing `D/` passes; a file named with a trailing slash and a missing parent are still refused.
- U3: `hyper_ledger.py ensure-node --id cli --files 'src/eta_chemkit/cli/**,tests/test_cli.py'` (exit 0): the node's files are now exactly those two.

## Red then green
- Red, tests added before the fix: `uv run pytest tests/test_cli.py -q` -> 11 failed (9 pipe, 2 trailing-slash), 150 passed, 2.48 s, 60.6 MB, exit 1.
- Green: 161 passed, 2.38 s, 57.0 MB, exit 0.

## Lane (each `timeout -s KILL 120 /usr/bin/time -v`, one after the other)
- part 1: 604 passed, 1 skipped, 26.44 s, 75.1 MB, exit 0
- part 2: 1048 passed, 7 skipped, 31.91 s, 169.0 MB, exit 0
- part 3 with tests/test_cli.py: 432 passed, 23.26 s, 61.4 MB, exit 0 (still under 30 s: test_cli stays in part 3)
- `uv run python -I tools/licence_gate.py`: exit 0 (13 packages, 0 failures)

## Ledger
`hypergraph_updater.py --from-diff 5290be8 --apply --slice OPR.0.7.0.5 --json`: exit 0; cli and eta_chemkit dirty; no lore stale candidates. No dependency or licence change.
