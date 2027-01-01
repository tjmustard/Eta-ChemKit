---
slice: OPR.0.7.0.7
candidate_sha: be0fc8e24b10fabb0962394268cc09d6d725dd78
artifact_type: guard
verdict: CLEAR
money_evidence: red 70 failed then 277/277; parts 1-3 and licence gate exit 0;
  R1 check-first, exclusive write, exit 4, R8 targets tested
swimlane_sha: be0fc8e24b10fabb0962394268cc09d6d725dd78
---

# Proof: OPR.0.7.0.7 align and scan dihedral with R1 output safety (guard)

Start 8166e7cb3baa9959188754f0f0260387ef4a1035; build be0fc8e. Files: `cli/_commands.py` (`align`, `scan_dihedral`, `scan_targets`, write helpers), `cli/main.py` (`_join_negative_numbers`), `tests/test_cli.py`. Nothing else touched; `tests/_fake_engines.py` and every older test untouched except the two stub rows below.

## Red then green
- Tests first: stub rows for align and scan dihedral removed from `test_every_unimplemented_command_is_a_stub_that_ends_as_exit_70` (lead ruling 11:10Z), 70 new tests appended. `timeout -s KILL 120 /usr/bin/time -v uv run pytest -q tests/test_cli.py` -> 70 failed, 207 passed, 3.43 s, 71.0 MB, exit 1.
- Green: 277 passed, 2.47 s, 62.3 MB, exit 0.

## Lane (each under `timeout -s KILL 120 /usr/bin/time -v`, one after the other)
- test_cli: 277 passed, 2.47 s, 62.3 MB, run=manual rc=0
- part 1: 604 passed, 1 skipped, 24.11 s, 75.4 MB, run=manual rc=0
- part 2: 1048 passed, 7 skipped, 29.69 s, 170.1 MB, run=manual rc=0
- part 3 with tests/test_cli.py: 548 passed, 23.40 s, 65.1 MB, run=manual rc=0 (under 30 s, no part 4)
- `uv run python -I tools/licence_gate.py`: 13 packages, 0 failures, run=manual rc=0
No part over 50 s, no kill. The R10 budget tests pass inside test_cli (`cli/main.py`, `_io.py`, `__init__.py` import only the standard library at module level).

## What the tests prove
- US9: `align --json` equals `AlignOutput(kabsch_align(...))`; `--out` bytes equal `write_xyz` and read back equal; an existing `--out` without `--force` is `IO_ERROR`, exit 3, `kabsch_align` and `read_xyz` not called (spies), file kept; `--force` replaces a file and replaces (never writes through) a symlink; `--force` on a directory refused; a file created between check and write is refused as `IO_ERROR` "exists", exit 4, racer kept, model on stdout; an injected `OSError` gives exit 4 with the model; a read-back mismatch is a failed write.
- US10/R8: `-180 180 15` gives 24; `0 0 10` 1; `0 360 10` 36; `0 720 10`, zero step, nan, inf, sign mismatch, 1,001 frames, overflowing ratio and span refused with `INVALID_SCAN_DEFINITION`, exit 3, before `scan_dihedral` is called and before `--out-dir` exists; 1,000 frames accepted; frames equal `scan_dihedral(..., mode=M)` for `double` and `single`; default `double`; no `--double-ended` flag (exit 2).
- R1 (c): a stale `frame_*.xyz` refused without `--force`; with `--force` only this scan's names may exist, a foreign `frame_0009.xyz` is refused and kept, other files are ignored; the directory is created (`os.mkdir`) only after the whole scan exists (spy); the CLI deletes nothing. A directory or frame that appears between check and write is refused (exit 4), racers untouched.
- R1 (d): third-frame write failure keeps frames 0-1, stderr has one `[IO_ERROR]` and "already written:" naming both, exit 4, model on stdout.
- US5: `test_us5_write_rows_...` covers the nine rows of item 9 (align 0/3/4, scan 0 double, 0 single, 3 R8, 3 bad atom, 3 stale frame, 4 failed write): one line on stdout, parses as the named model, no traceback.
- Negative floats as separate arguments: `--start -180`, `-1e1`, `--step -1e1` work; `-inf` for each of start, end and step parses and R8 refuses it with its own code; `-abc` is still a usage error; a value after `--` is not rewritten.
- Error text never echoes input bytes; an escape character in a directory name is escaped.

## SDK INVALID_GEOMETRY_INPUT: not reached through the CLI
Probed `scan dihedral` on peroxide and on a linear C4 chain with repeated, out-of-range and non-dihedral atoms: the CLI gave `INVALID_ATOM_INDEX`, `INVALID_SCAN_DEFINITION` and `DEGENERATE_GEOMETRY`, never `INVALID_GEOMETRY_INPUT`. The pass-through is tested by calling `_commands.scan_dihedral` with `mode="triple"`, which the parser cannot produce: the SDK's `INVALID_GEOMETRY_INPUT` propagates with its own code. `INVALID_ATOM_INDEX` is asserted on both sides (CLI and SDK).

## Ledger
`hypergraph_updater.py --from-diff 8166e7c --apply --slice OPR.0.7.0.7 --json`: exit 0, node `cli` marked dirty, `unmapped` held only the mission and slice PROGRESS/SPEC files and the untracked `spec/archive/` (the tree's earlier state). Progress `executing` then `executed`: exit 0. No dependency change.

## Deviations for the auditor
1. The item-9 rows are a new parametrised test (`US5_WRITE_ROWS`), not extra rows in slice 06's `US5_ROWS` test: the failed-write rows need a write injected, which that test's body cannot do, and the lead's note allows no older-test edits beyond the stub rows.
2. `--mode` help keeps slice 05's wording ("D/2", "D", ASCII) rather than R7's "Δ/2": a non-ASCII help text risks an encoding fault under a C locale (R3 (6)); the meaning and the "not the double-ended Z-matrix builder" sentence are the same.
3. `--atoms -1,0,1,3` and `--active-bond -1,2` still exit 2 (argparse reads them as options); only float options got the separate-argument fix, so slice 05/06 behaviour is unchanged.
4. If `--out-dir` is absent at the check and appears before the write, `mkdir` fails and each frame write is refused, so stderr carries one `[IO_ERROR]` for the directory plus one per frame (up to 1,000 lines). The racer is untouched.
