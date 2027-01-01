---
id: OPR.0.7.0.7
slice: 07-cli-write
mission: release-0.7.0
status: active
stage: wip
verified: "2027-01-01 against scaffold (hyper_scope slice create)"
created: "2027-01-01"
intent: "Implement eta-chem align and eta-chem scan dihedral over kabsch_align and scan_dihedral with mission R1 check-first, exclusive-write and exit-4 rules for --out and --out-dir, R7 --mode naming and R8 target rules, so no command loses a result or clobbers a file."
depends_on: [OPR.0.7.0.6]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: cli
parent: eta_chemkit
hacf_touches: ["src/eta_chemkit/cli/**", tests/test_cli.py]
hacf_oracle: [[timeout, "-s", KILL, "120", /usr/bin/time, "-v", uv, run, pytest, tests/test_cli.py, "-q"], [timeout, "-s", KILL, "120", /usr/bin/time, "-v", uv, run, pytest, tests/test_records.py, tests/test_runner_contract.py, tests/test_runners.py, tests/test_adapters.py, "-q"], [uv, run, python, "-I", tools/licence_gate.py]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: The writing commands: `align` and `scan dihedral` with mission R1's output safety

## Intent

Implement `eta-chem align` and `eta-chem scan dihedral` over `kabsch_align` and `scan_dihedral`, with mission R1's check-first, exclusive-write and exit-4 rules for `--out` and `--out-dir`, R7's `--mode` naming and R8's target rules, so no command loses a result or clobbers a file.

## Covers

US9, US10, US5

## 1. The Confidence Mandate

**Score: 9/10.** R1 (a)-(d), R7, R8 and R16 fix every check, its code and its order; `_io.check_outputs` and `_io.write_new` exist from slice 05, and `AlignOutput`/`ScanOutput` from slice 06; both API functions return models that round-trip through JSON. The point short of 10 is whether any CLI-reachable input makes `scan_dihedral` raise `INVALID_GEOMETRY_INPUT` once R8's own checks have passed; if none does, the pass-through is tested by driving `_commands` directly and the proof says so.

## Mini-requirements

1. **`align MOBILE REFERENCE [--out F] [--force] [--json]`** (US9): `check_input` on both, then `check_outputs` for `--out` (R1 (a)), both before either file is parsed; `aligned, result = kabsch_align(read_xyz(Path(MOBILE)), read_xyz(Path(REFERENCE)))`; `AlignOutput(aligned=aligned, result=result)`, exit 0.
2. **`scan dihedral IN --atoms i,j,k,l --start S --end E --step D [--mode double|single] [--out-dir DIR] [--force] [--json]`** (US10, R7): `frames = scan_dihedral(asset, atoms, targets, mode=M)`, `M` default `double`; `ScanOutput(frames=tuple(frames))`, exit 0. `--mode`'s help text carries R7's sentence verbatim ("`double`: side A (atoms on i's side) rotates by -Δ/2 and side B by +Δ/2; `single`: only side B rotates by Δ. This is the SDK's `mode`, not the double-ended Z-matrix builder."), in `COMMANDS`; no `--double-ended` flag exists (a test asserts it is a usage error, exit 2).
3. **R8 targets**, a pure stdlib function in `cli/_commands.py` (so `check_outputs` can use the count before scanning): `S`, `E`, `D` finite; `D != 0`; `E - S` zero or of `D`'s sign; `n = floor((E - S) / D + 1e-9) + 1`; targets `S + k*D`; if `n > 1` and `norm(last) == norm(first)` within 1e-9 (norm into (-180, 180]), the last is dropped; any other repeat among normalised targets is refused; `n` after the drop above 1,000 is refused. Each refusal is `INVALID_SCAN_DEFINITION`, exit 3, before scanning and before `--out-dir` is touched. Tests: `-180 180 15` gives 24; `0 0 10` gives 1; `0 360 10` gives 36; `0 720 10` refused; `D = 0`, `nan`, `inf`, a sign mismatch refused; a span giving 1,001 targets refused and one giving 1,000 accepted.
4. **SDK faults pass through** (R8): an atom index out of range gives `scan_dihedral`'s `INVALID_ATOM_INDEX`, exit 3; `INVALID_GEOMETRY_INPUT` from the SDK passes through with its own code (via the CLI if reachable, else by calling `_commands` with values the CLI cannot produce). Tests assert each side's code.
5. **R1 (a) check first** for both commands: `--out F`: parent exists, is a writable directory; `F` absent by `lstat` unless `--force` (a dangling symlink is present); under `--force` an existing directory `F` is refused. `--out-dir D`: an existing `D` is a writable directory; an absent `D` has an existing writable parent. Each failure is `IO_ERROR`, exit 3, nothing computed (a test spies on `kabsch_align`/`scan_dihedral` and asserts no call), nothing written.
6. **R1 (c) `--out-dir`:** without `--force`, `D` may hold no `frame_*.xyz`; with `--force`, no `frame_*.xyz` whose name is not one of this scan's `frame_{k:04d}.xyz` names; other files are ignored; checked in (a) from R8's count. An absent `D` is created with `mkdir(exist_ok=False)` only after the whole scan exists. The CLI deletes no file.
7. **R1 (b) writes:** without `--force`, `_io.write_new(path, write_xyz(asset))` (exclusive `O_CREAT|O_EXCL` temp, `os.link`, temp unlinked in `finally`; no fallback to replacing); with `--force`, `write_xyz(asset, path)` (atomic replace; on a symlinked `--out` it replaces the link, never writes through it, R16). Each written file is read back: its bytes equal the `write_xyz` text and `read_xyz(Path(file))` equals `read_xyz` of that text; a mismatch is a failed write.
8. **R1 (d) after the result:** writes happen only once the model exists (the whole scan). If any write fails, stdout carries the model exactly as on success, stderr has one `[CODE] message` per failed write and lists the writes already done (they stay), exit **4**. Tests: a target created between check and write (the check passes, the test creates the file before `write_new` runs) is refused as `IO_ERROR` "exists", exit 4, the racing file's content untouched; a write made to fail after the result (an `OSError` injected into the write) gives exit 4 with the model on stdout; a scan whose third frame write fails keeps frames 0-1 on disk and lists them on stderr.
9. **US5 table:** slice 06's parametrised `--json` test gains rows: align success (0), align existing `--out` without `--force` (3, `IO_ERROR`), align failed write (4, `AlignOutput`), scan success both modes (0), scan R8 refusal (3, `INVALID_SCAN_DEFINITION`), scan bad atom (3, `INVALID_ATOM_INDEX`), scan stale frame (3, `IO_ERROR`), scan failed write (4, `ScanOutput`).
10. **Equality:** `align --json` parses as `AlignOutput` equal to `kabsch_align(mobile, reference)`; `scan --json` frames equal `scan_dihedral(asset, atoms, targets, mode=M)` for `double` and `single`; `--out` and `--out-dir` files read back equal (US9, US10).

## 3. Implementation Plan (Task List)

- [x] Write the tests first (items 2-10) in `tests/test_cli.py`; run it through the lane and record the failures.
- [x] The R8 target function and its tests (item 3).
- [x] `align` and `scan dihedral` in `cli/_commands.py`, returning `(model, exit_code, writes)`; `main` runs R1 (a) before and (b)-(d) after, using slice 05's `_io` (items 1, 2, 4-8); R7's help text in `COMMANDS`.
- [x] Run `tests/test_cli.py` and part 3 through the lane per slice 05's recorded choice; the licence gate.
- [x] `hypergraph_updater.py --from-diff`; write the proof with `hyper_spec.py proof`, stating whether the SDK's `INVALID_GEOMETRY_INPUT` was reached through the CLI.

**Operating notes.** ruff is not installed until slice 01 runs after slice 09 (mission R22), so the pre-commit hook's "ruff not found" skip is expected; slice 02 restyles this slice's files later. Every test run goes through the host heavy-job lane under `timeout -s KILL 120 /usr/bin/time -v`, one part per command, never the whole suite; the proof records counts, wall time and max RSS. Stage explicit paths only. No push. No `--no-verify`.

## 4. The Negative Space (Constraints)

- **DO NOT** overwrite a file without `--force`, fall back from an exclusive write to a replacing one, or delete any file the CLI did not create as its own temp file.
- **DO NOT** write anything before the whole result exists, or drop the model from stdout when a write fails.
- **DO NOT** add a `--double-ended` flag or rename the SDK's `mode`.
- **DO NOT** change `core`, `geom`, `validators`, `runners`, `logging` or `adapters`; a needed change there (for example to `write_xyz` or `scan_dihedral`) is a stop for the lead.
- **DO NOT** import numpy, pydantic or any `eta_chemkit` subpackage at module level in `cli/main.py`, `cli/_io.py` or `cli/__init__.py`.
- **DO NOT** edit `tests/_fake_engines.py` or any older test. **DO NOT** use `git commit --no-verify`.

## Proof contract

- [ ] US9: `align --json` equals `kabsch_align`; `--out` reads back equal; an existing target without `--force` is `IO_ERROR`, exit 3, checked before computing, nothing written; the raced target is refused; a failed write gives the model and exit 4.
- [ ] US10: `-180 180 15` gives 24 frames; frames equal `scan_dihedral(..., mode=M)` for both modes; R8's refusals give `INVALID_SCAN_DEFINITION`; SDK faults keep their codes; `--out-dir` writes `frame_0000.xyz`... and refuses stale frames per R1 (c); help states R7's meaning.
- [ ] US5: the parametrised `--json` test passes for every row of item 9, with no traceback on stdout.
- [ ] `tests/test_cli.py` and part 3 pass through the lane (R20 as slice 05 recorded); the R10 budget test still passes; the licence gate exits 0.

## Source material

- `missions/release-0.7.0/SPEC.md` §5.2, §5.3, US5, US9, US10, R1, R3, R6, R7, R8, R16, R20.
- `missions/release-0.7.0/NOTES.md` (slice 05's part 3/part 4 choice).
- `src/eta_chemkit/geom/alignment.py` (`kabsch_align`, `AlignmentResult`), `src/eta_chemkit/geom/ring_scan.py` (`scan_dihedral`, `ScanFrame`, `_check_targets`), `src/eta_chemkit/core/io_xyz.py` (`write_xyz`, `_write_atomic`).

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- OPR.0.7.0.6 (`cli.models` with `AlignOutput` and `ScanOutput`, and the parametrised US5 test).
