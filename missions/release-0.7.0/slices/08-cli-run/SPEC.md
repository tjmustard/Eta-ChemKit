---
id: OPR.0.7.0.8
slice: 08-cli-run
mission: release-0.7.0
status: active
stage: wip
verified: "2027-01-01 against scaffold (hyper_scope slice create)"
created: "2027-01-01"
intent: "Implement eta-chem run over the existing xtb and PySCF runners with mission R5 joint exit rule and mace/uma deferral, R17 option rules, R1 post-run --record/--out writes with exit 4, R2 signal handling that leaves no engine or scratch behind, and ADR-0033 pass-through of --executable/--python."
depends_on: [OPR.0.7.0.7]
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

# MiniPRD: `eta-chem run`: the runners, signals, the joint exit rule and post-run writes

## Intent

Implement `eta-chem run` over the existing `XtbRunner` and `PyscfRunner` with mission R5's joint exit rule and `mace`/`uma` deferral, R17's active-bond and preflight options, R1's post-run `--record`/`--out` writes with exit 4, R2's SIGTERM/SIGHUP/SIGINT handling that leaves no engine process or scratch behind, and ADR-0033's unchanged pass-through of `--executable`/`--python`.

## Covers

US11, US12, US5

## 1. The Confidence Mandate

**Score: 9/10.** §5.3 names the runner call, the model and the exits; R2, R5, R17 and R1 (a)/(d) fix the signal codes, the refusal order, the option rules and the write failure; the runner already kills its process group and removes scratch in a `finally` (`contract.py:475-511`) and fakes come from `make_fake` without editing `tests/_fake_engines.py`. The point short of 10 is the R2 test's timing on the lane (a fake that sleeps 60 s, a 5 s group-gone window, three signals) and how the test points the runner's scratch at `tmp_path`: the CLI has no scratch option in §5.3, so the test sets `TMPDIR` for the subprocess (the runner's default `scratch_root=None` uses `tempfile.mkdtemp`, which honours it); if that does not hold, it is a stop for the lead, not a new CLI option.

## Mini-requirements

1. **`run ENGINE IN [options] [--json]`** (US11, §5.3): `xtb` builds `XtbRunner(executable=, gfn=, opt_level=, timeout_s=, threads=, preflight=, preflight_active_bonds=)`, `pyscf` builds `PyscfRunner(python=, method=, basis=, xc=, timeout_s=, threads=, preflight=, preflight_active_bonds=)`, passing only the options given so every default stays the runner's; then `runner.run(asset, task)`. `--json` stdout is the `CalculationRecord`; exit 0 iff `status == "CONVERGED"`, else 1. Default task `opt` (xtb), `energy` (pyscf); `--task` is a free string (not a `choices` literal), so another task reaches the runner's own `INVALID_RUNNER_INPUT`, exit 3.
2. **R5 deferral:** `mace` and `uma` give an `ErrorPayload` with `MISSING_OPTIONAL_BACKEND`, exit 3, before `check_input`, `check_outputs` or any read; `run uma missing.xyz` gives the deferral, not `IO_ERROR`; a test asserts no process is started (`subprocess.Popen` patched to fail the test if called) and no runner module is imported.
3. **R5 absent engine:** an absent xtb/pyscf (a `--executable`/`--python` path that does not exist) gives the runner's `MISSING_OPTIONAL_BACKEND` record, exit 1, not exit 3.
4. **ADR-0033 pass-through:** `--executable` and `--python` reach the runner unchanged (no `which`, `resolve` or existence check of the CLI's own); a test passes a bad path and asserts the record the runner itself returns for it (compared with calling the runner directly with the same path).
5. **R17 and R6:** `--active-bond I,J` maps to `preflight_active_bonds=`; `--profile P` to `preflight=P`; `--no-preflight` to `preflight=None`; no `--profile` leaves the runner's default (`organic`, ADR-0034). `--no-preflight` with `--active-bond`, `--profile` with `--no-preflight`, and an xtb-only option (`--gfn`, `--opt-level`, `--executable`) given to pyscf or a pyscf-only option (`--method`, `--basis`, `--xc`, `--python`) given to xtb are usage errors, exit 2, empty stdout. `run xtb --profile organic --active-bond 0,1` is decided by the runner's own check; the test asserts the code the runner raises (`contract.py:355` region), exit 3.
6. **R1 (a) before, (d) after:** `check_outputs` for `--out F` and `--record LOG` (parent exists and is writable; an existing `LOG` is a regular file, appended to, `--force` does not apply) runs before the asset is parsed or the runner built; a failure is `IO_ERROR`, exit 3, no engine started. After the record exists: `--record` appends with `append_jsonl(record, LOG)`; `--out` writes `record.output_asset` per R1 (b) (exclusive, or `write_xyz(asset, path)` under `--force`) and reads it back equal; a record without `output_asset` puts one stderr line and leaves the exit unaffected. Any failed write prints the record on stdout as on success, one `[CODE] message` per failure on stderr, exit **4** (US11).
7. **R2 signals:** `main()` installs SIGTERM and SIGHUP handlers only for its own duration (previous handlers restored on return, tested) that raise `_Terminated(signum)`, a `BaseException` subclass, so the runner's `finally` runs; `main` returns `128 + signum` (143, 129), stdout empty, one stderr line. SIGINT stays `KeyboardInterrupt`, exit 130, stdout empty. Test, one case per signal: a fake made with `make_fake` whose `/bin/sh` body writes its process-group id to a ready marker in `tmp_path`, then sleeps 60 s; `eta-chem run xtb` in a subprocess with `TMPDIR` pointed at a fresh directory under `tmp_path`; after the marker appears, send the signal to the CLI process; assert the exit code, that `os.killpg(pgid, 0)` raises `ProcessLookupError` within 5 s, that the scratch directory holds no directory, and that stdout is empty.
8. **US5 table:** slice 06's parametrised `--json` test gains rows: run converged (0, `CalculationRecord`), run not converged (1), absent engine (1, record with `MISSING_OPTIONAL_BACKEND`), `mace` and `uma` (3, `ErrorPayload`), bad task (3, `INVALID_RUNNER_INPUT`), existing `--out` without `--force` (3, `IO_ERROR`), failed `--out` and failed `--record` writes (4, `CalculationRecord`). All with fakes; no real engine runs.

## 3. Implementation Plan (Task List)

- [x] Write the tests first (items 2-8) in `tests/test_cli.py`, with fakes from `make_fake` (the pattern of `tests/test_runners.py`, read only); run through the lane and record the failures.
- [x] `run` in `cli/_commands.py`: engine dispatch, the deferral first, option mapping, the runner call, `(record, exit_code, writes)` (items 1-5).
- [x] `main`: R1 (a) for `run` before the call, (b)-(d) after it; the signal handlers and `_Terminated`; SIGINT to 130 (items 6-7).
- [x] Run `tests/test_cli.py` and part 3 through the lane per slice 05's recorded choice, with the R2 cases' times in the proof; the licence gate.
- [x] `hypergraph_updater.py --from-diff`; write the proof with `hyper_spec.py proof`.

**Operating notes.** ruff is not installed until slice 01 runs after slice 09 (mission R22), so the pre-commit hook's "ruff not found" skip is expected; slice 02 restyles this slice's files later. Every test run goes through the host heavy-job lane under `timeout -s KILL 120 /usr/bin/time -v`, one part per command, never the whole suite; the proof records counts, wall time and max RSS. A part killed at 120 s is a stop for the lead. Stage explicit paths only. No push. No `--no-verify`.

## 4. The Negative Space (Constraints)

- **DO NOT** run a real engine, bundle engine code or import ASE; fakes only.
- **DO NOT** fall back from one engine to another, or from a missing engine to anything; **DO NOT** add a lookup of the executable or interpreter beyond the runner's own (ADR-0033).
- **DO NOT** catch `_Terminated` or `KeyboardInterrupt` before the runner's `finally` has run, or leave the signal handlers installed after `main` returns.
- **DO NOT** change `core`, `geom`, `validators`, `runners`, `logging` or `adapters`, or add a CLI scratch option; a needed change there is a stop for the lead.
- **DO NOT** edit `tests/_fake_engines.py` or any older test. **DO NOT** use `git commit --no-verify`.

## Proof contract

- [ ] US11: with fakes, `run --json` parses as `CalculationRecord`; exit 0 iff `CONVERGED`, else 1; absent engine gives a `MISSING_OPTIONAL_BACKEND` record, exit 1; `mace`/`uma` give `ErrorPayload` `MISSING_OPTIONAL_BACKEND`, exit 3, before the input is read, no process started; R17's rules hold; a failed `--out` or `--record` write prints the record and exits 4; the ADR-0033 bad-path test gives the runner's own outcome.
- [ ] US12: SIGTERM, SIGHUP and SIGINT mid-run exit 143, 129 and 130; after each the fake's process group is gone within 5 s and the scratch directory is empty; stdout empty.
- [ ] US5: the parametrised `--json` test passes for every row of item 8, with no traceback on stdout.
- [ ] `tests/test_cli.py` and part 3 pass through the lane under 120 s (R20 as slice 05 recorded); the R10 budget test still passes; the licence gate exits 0.

## Source material

- `missions/release-0.7.0/SPEC.md` §5.3, §5.4, US5, US11, US12, R1, R2, R5, R6, R17, R20; lore ADR-0031, ADR-0033, ADR-0034.
- `src/eta_chemkit/runners/contract.py` (`RunnerContract.__init__` at 326, the active-bond check near 355, the `finally` at 475-511), `src/eta_chemkit/runners/xtb_runner.py`, `src/eta_chemkit/runners/pyscf_runner.py`, `src/eta_chemkit/logging/records.py` (`append_jsonl`), `tests/_fake_engines.py` (`make_fake`, read only).

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- OPR.0.7.0.7 (R1's write path in `main` and the extended US5 test).
