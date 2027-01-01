---
id: OPR.0.7.0.6
slice: 06-cli-read
mission: release-0.7.0
status: active
stage: wip
verified: "2027-01-01 against scaffold (hyper_scope slice create)"
created: "2027-01-01"
intent: "Implement eta-chem validate, diff and zmat convert over the existing public API with eta_chemkit.cli.models, so each command's --json output parses as the model section 5.3 names and its exit status follows section 5.3, with mission R3 (1) for malformed ZMatrixOutput input."
depends_on: [OPR.0.7.0.5]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: compiled
node_id: cli
parent: eta_chemkit
hacf_touches: ["src/eta_chemkit/cli/**", tests/test_cli.py]
hacf_oracle: [[timeout, "-s", KILL, "120", /usr/bin/time, "-v", uv, run, pytest, tests/test_cli.py, "-q"], [timeout, "-s", KILL, "120", /usr/bin/time, "-v", uv, run, pytest, tests/test_records.py, tests/test_runner_contract.py, tests/test_runners.py, tests/test_adapters.py, "-q"], [uv, run, python, "-I", tools/licence_gate.py]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: The read-only commands: `validate`, `diff`, `zmat convert` and the CLI models

## Intent

Implement `eta-chem validate`, `eta-chem diff` and `eta-chem zmat convert` over the existing public API, with `eta_chemkit.cli.models` (all three CLI models; `ZMatrixOutput` used here, `AlignOutput` and `ScanOutput` in slice 07), so each command's `--json` output parses as the model §5.3 names and its exit status follows §5.3's table.

## Covers

US6, US7, US8, US5

## 1. The Confidence Mandate

**Score: 9/10.** §5.3 names each command's API call, model and exit; US6-US8, R3 (1), R6 and R17 fix the faults and the usage boundary; the three commands write no file, so R1's write rules do not apply, and slice 05 supplies `check_input`, `emit` and the exit mapping. The point short of 10 is whether every R3 row is reachable end to end through these commands or only through slice 05's unit tests of `_io`, which the builder finds out and records row by row.

## Mini-requirements

1. **`cli/models.py`** (§5.3, R13, Q-3 A): `AlignOutput(aligned: ChemicalAsset, result: AlignmentResult)`, `ScanOutput(frames: tuple[ScanFrame, ...])`, `ZMatrixOutput(rows: tuple[ZMatrixRow, ...], charge: int, multiplicity: int)`, each a `FrozenModel` built only from existing models; no field added to any API model. `cli/__init__.py`'s `_LAZY` map (written in slice 05) resolves all three; importing `eta_chemkit.cli` still loads none of §5.5's prefixes (R10's test stays green). Each model round-trips: `Model.model_validate_json(m.model_dump_json()) == m`.
2. **`validate IN [--profile P] [--active-bond I,J]... [--json]`** (US6, R17): `check_input(IN)` (R3 (2)-(3)), then `preflight(read_xyz(Path(IN)), P, active_bonds=...)` with `P` defaulting to `organic` (preflight's own default); `--json` stdout is that `ValidationReport`; exit 0 when `passed`, 1 when not. `ts_guess` without `--active-bond`, and `--active-bond` with another profile, are preflight's own `INVALID_VALIDATION_INPUT`, exit 3, `ErrorPayload` on stdout under `--json`. An out-of-range index is the API's code, exit 3 (R6), never exit 2.
3. **`diff BEFORE AFTER [--json]`** (US7): `check_input` on both, then `diff_topology(read_xyz(Path(BEFORE)), read_xyz(Path(AFTER)))`; `--json` stdout is that `TopologyDiffResult`; exit 1 iff `tier == "CHEMICALLY_CHANGED"`, else 0.
4. **`zmat convert IN [--to-zmat|--to-xyz] [--json]`** (US8, Q-5 A), default `--to-zmat`: `--to-zmat` gives `ZMatrixOutput(rows=tuple(xyz_to_zmatrix(asset)), charge=asset.charge, multiplicity=asset.multiplicity)`; `--to-xyz` reads IN (after `check_input`, so the 64 MiB ceiling holds) as a `ZMatrixOutput` JSON and returns `zmatrix_to_xyz(rows, charge, multiplicity)`: the `ChemicalAsset` with `--json`, `write_xyz(asset)` text without. Exit 0. Both flags together exit 2 (R6).
5. **R3 (1):** a `--to-xyz` input that is not valid JSON, not UTF-8, or not a `ZMatrixOutput` (pydantic `ValidationError`) is `INVALID_ZMATRIX`, exit 3; the message is built from the first error's location and type, clipped to 200 characters, and never contains the input's bytes (tested with a distinctive marker string in the input that must not appear on stdout or stderr). A `ChemKitError` that `zmatrix_to_xyz` itself raises passes through with its own code.
6. **Inputs** are passed to `read_xyz` as `pathlib.Path`, never `str` (§5.2); messages show each path as given (R16).
7. **US5 table:** `tests/test_cli.py` gains one parametrised test (created here, extended by slices 07 and 08) that runs each command's success, negative and fault paths with `--json` through `main(argv)` and asserts stdout is exactly one line ending in `\n` that parses with the model the exit code names (0/1: the command's model; 3: `ErrorPayload`), and that stdout never holds a traceback. Rows here: validate passed (0), validate not passed (1), validate `ts_guess` without bond (3), diff unchanged (0), diff changed (1), diff missing file (3, `IO_ERROR`), zmat to-zmat (0), zmat to-xyz (0), zmat bad JSON (3, `INVALID_ZMATRIX`).
8. **Equality tests:** each command's parsed `--json` model equals the direct API call on the same input (US6, US7, US8), and `zmat convert --to-xyz` on the file `--to-zmat --json` wrote gives the asset `zmatrix_to_xyz` returns (round trip). XYZ inputs are written to `tmp_path` by the test.

## 3. Implementation Plan (Task List)

- [ ] Write the tests first (items 1-8) in `tests/test_cli.py`; run it through the lane and record the failures.
- [ ] `cli/models.py` (item 1).
- [ ] The three commands in `cli/_commands.py`, each returning `(model, exit_code, writes=())` per §5.2, chemistry imported inside the function (items 2-6).
- [ ] Run `tests/test_cli.py` and part 3 through the lane, as slice 05 recorded in `NOTES.md` (part 3 with `tests/test_cli.py` if it joined, else part 3 and part 4 separately; `tests/test_cli.py` alone as the oracle lists); the licence gate.
- [ ] `hypergraph_updater.py --from-diff`; write the proof with `hyper_spec.py proof`, with R3's rows marked end-to-end or unit-only.

**Operating notes.** ruff is not installed until slice 01 runs after slice 09 (mission R22), so the pre-commit hook's "ruff not found" skip is expected; slice 02 restyles this slice's files later. Every test run goes through the host heavy-job lane under `timeout -s KILL 120 /usr/bin/time -v`, one part per command, never the whole suite; the proof records counts, wall time and max RSS. Stage explicit paths only. No push. No `--no-verify`.

## 4. The Negative Space (Constraints)

- **DO NOT** change `core`, `geom`, `validators`, `runners`, `logging` or `adapters`, or add a field or error code to any API model; a needed change there is a stop for the lead.
- **DO NOT** import numpy, pydantic or any `eta_chemkit` subpackage at module level in `cli/main.py`, `cli/_io.py` or `cli/__init__.py`.
- **DO NOT** print anything but the one JSON document on stdout under `--json`, or echo a `--to-xyz` input's bytes in a message.
- **DO NOT** let an input or environment fault reach exit 70.
- **DO NOT** edit `tests/_fake_engines.py` or any older test.
- **DO NOT** use `git commit --no-verify`.

## Proof contract

- [ ] US6: `validate --json` equals `preflight(...)` as a `ValidationReport`; exit 0 passed, 1 not; `ts_guess` without bond and `--active-bond` with `organic` give `INVALID_VALIDATION_INPUT`, exit 3.
- [ ] US7: `diff --json` equals `diff_topology(...)`; exit 1 iff `CHEMICALLY_CHANGED`, else 0.
- [ ] US8: `--to-zmat --json` equals `ZMatrixOutput` of `xyz_to_zmatrix` plus charge and multiplicity; `--to-xyz` round-trips; malformed and non-`ZMatrixOutput` JSON give `INVALID_ZMATRIX`, exit 3, input bytes never echoed.
- [ ] US5: the parametrised `--json` test passes for every row of item 7; R3's rows are listed as end-to-end or unit-only.
- [ ] `tests/test_cli.py` and part 3 pass through the lane (R20 as slice 05 recorded); the R10 budget test still passes; the licence gate exits 0.

## Source material

- `missions/release-0.7.0/SPEC.md` §5.2, §5.3, §5.5, US5-US8, R3 (1)-(3), R6, R13, R16, R17, R20, Q-3, Q-5.
- `missions/release-0.7.0/NOTES.md` (slice 05's part 3/part 4 choice).
- `src/eta_chemkit/validators/preflight.py` (`preflight`), `src/eta_chemkit/validators/topology_diff.py` (`diff_topology`), `src/eta_chemkit/geom/zmatrix.py` (`ZMatrixRow`, `xyz_to_zmatrix`, `zmatrix_to_xyz`), `src/eta_chemkit/core/io_xyz.py` (`read_xyz`, `write_xyz`).

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- OPR.0.7.0.5 (the shell: `COMMANDS`, `main`, `_io`, the exit mapping and the budget test).
