---
id: OPR.0.5.0.2
slice: 02-contract
mission: release-0.5.0
status: active
stage: wip
verified: "2027-01-01 against scaffold (hyper_scope slice create)"
created: "2027-01-01"
intent: "Build RunnerContract with R15's argument checks, R11's pre-flight gate, R6/R7's engine location, the isolated probe, R4's process-group kill on every exit path, R3's fail-closed classification, R10's path scrubbing and R19/R21's post-optimisation diff, proven through a test-only subclass driving fakes."
depends_on: [OPR.0.5.0.1]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: runners
parent: eta_chemkit
hacf_touches: [src/eta_chemkit/runners/__init__.py, src/eta_chemkit/runners/contract.py, src/eta_chemkit/runners/_units.py, tests/_fake_engines.py, tests/test_runner_contract.py]
hacf_oracle: [[uv, run, pytest, tests/test_runner_contract.py, tests/test_records.py, "-q"], [uv, run, python, "-I", tools/licence_gate.py]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: The runner contract

## Intent

Build `RunnerContract` and `runners/_units.py`: R15's argument checks, R11's pre-flight gate, R6/R7's engine location, the isolated probe (R8), the scratch lifecycle and R4's process-group kill on every exit path, R3's fail-closed classification over a parser outcome, R10's path scrubbing, R14's tails, and R19/R21's post-optimisation geometry and topology diff. Prove all of it through a test-only subclass driving fake executables.

## Covers

US3, US4, US5, US6, US7, US13

## 1. The Confidence Mandate

**Score: 9/10.** Mission R1, R3, R4, R6-R8, R10, R11, R14, R15, R17, R19 and R21 fix every rule, and every one is observable with fakes. The point short of 10 is timing-sensitive process work: the group-kill poll and the 2 s grace must stay within part 3's 30 s budget. The tests use `timeout_s <= 0.5`, and a fake ignoring SIGTERM costs at most the 2 s grace; the proof records part 3's wall time.

## Mini-requirements

1. **Package** `src/eta_chemkit/runners/__init__.py` (`__all__` gains `RunnerContract`, `TASKS`), `contract.py`, `_units.py` (`HARTREE_EV = 27.211386245981`, `BOHR_ANGSTROM = 0.529177210544`, CODATA 2022 cited in a comment, plus `ev_per_angstrom_to_hartree_per_bohr`). Absolute imports only.
2. **Constructor and `run()`** exactly as mission §5.5 (`RunnerContract`). R15's checks raise `ChemKitError(INVALID_RUNNER_INPUT)` in `__init__` for constructor arguments and in `run()` for `asset`, `task` and `run_id`, before anything else happens.
3. **Subclass hooks** (private, documented in the module): `_engine` (the record's `engine` literal); `_supported_tasks`; `_locate()` returning `(absolute path | None, location_source, hint)` per R6/R7; `_probe_argv(path)` and `_read_probe(exit_code, stdout) -> (ok, version | None, extra)`; `_write_job(scratch, asset, task)`; `_argv(path, task)`; `_parse(scratch, task, exit_code, stdout_text) -> Outcome`. `Outcome` is a small frozen dataclass: `success: bool`, `failure: None | "SCF" | "MAX_STEPS" | "IMPORT"`, `energy_hartree`, `gradient` (n×3 hartree/bohr or `None`), `frequencies_cm1` (signed, or `None`), `output_xyz` (a scratch-relative file name or `None`), `missing` (the file and value a required read could not find, or `None`).
4. **Order in `run()`:** (a) R15 checks; (b) R11 gate: if `preflight` is set, run it with `active_bonds=preflight_active_bonds`; a failed report returns `PREFLIGHT_FAILED` with no process started; (c) `_locate`; unresolved → `MISSING_OPTIONAL_BACKEND` with `suggested_fix` naming the argument and the environment variable, and no process; (d) the probe in its own temp directory with R8's environment, R4's group kill and a 30 s limit; a failure → `MISSING_OPTIONAL_BACKEND`; (e) task supported by the engine, else raise `INVALID_RUNNER_INPUT` (checked before the probe if it needs no probe data); (f) scratch `mkdtemp(prefix=f"chemkit-{engine}-", dir=scratch_root)`, `<scratch>/tmp` created, job written, the engine run under R4, classification per R3 rows 4-10; (g) for `opt` with an output geometry: R19's `output_asset` and R21's diff, `TOPOLOGY_SEARCH_LIMIT` caught as a WARNING; (h) record assembled with R10's scrubbing and R14's tails; (i) R4's cleanup ordering.
5. **R4 `_kill_group`**, used for the probe and the engine, in a `finally` on every path; the interrupt or exception re-raised after cleanup. The kept-scratch WARNING case per R4.
6. **R8 environment**: inherited, plus `CUDA_VISIBLE_DEVICES=""`, the three thread variables, `TMPDIR`/`TMP`/`TEMP`/`PYSCF_TMPDIR` = `<scratch>/tmp`, plus a subclass hook for extra variables (slice 05's offline switches).
7. **`settings`**: the contract's keys (`threads`, `timeout_s` as float, `diff_budget`, `location_source`), merged with the subclass's typed keys.
8. **Test-only subclass** in `tests/_fake_engines.py` (new): `engine="xtb"`, reading a fake's `outcome.json` that the fake writes, so the contract is tested apart from any engine format. Fakes per R17: `#!/bin/sh` wrappers running `exec "<sys.executable>" -I -S "<body>.py" "$@"`, with quoted paths.
9. **Tests** (`tests/test_runner_contract.py`, new): each R15 raise; US3 with an absent executable (no process at all: assert via a fake `PATH` and a probe that would write a marker file it must not write), each R6 precedence case and its `location_source`, R7's relative executable from another cwd and an empty `PATH` entry; US7 (the 0.3 Å H–H pair starts no probe; preflight WARNINGs copied on a passing run; `preflight=None`; unknown profile raises; `ts_guess` with `preflight_active_bonds`); every classification row 4-10 with a fake outcome, including exit 0 without success → `ENGINE_OUTPUT_UNPARSEABLE`, a transient failure flag overridden by the fake's final success, and a non-zero exit with `failure="SCF"` → `SCF_FAILED`; US4 timeout with `keep_scratch` False and True, a SIGTERM-ignoring fake, a `KeyboardInterrupt` injected from a timer thread (`_thread.interrupt_main`) and an exception injected into the wait, each re-raised, with the grandchild dead by pipe EOF and scratch gone; a normal exit leaving a daemonised grandchild, also dead; a removal failure (scratch made unremovable) gives a WARNING `IO_ERROR` and an unchanged status; US6 with a fake `opt` geometry (a diff set; a `diff_budget=1` on a relabelled geometry gives a WARNING `TOPOLOGY_SEARCH_LIMIT` and `topology_diff=None`; `MAX_STEPS` with a last geometry carries both); R19's provenance keys; US13 (cwd and argv printed to stderr never leak the scratch path; a sentinel environment value is absent from the serialised record); R14 (a fake writing 5 MB to stdout gives a 4,000-character tail, and the read is bounded); `command` holds no scratch path; every record from these tests round-trips through `append_jsonl`/`read_jsonl`.

## 3. Implementation Plan (Task List)

- [x] `tests/_fake_engines.py` and the failing tests; record which fail through the lane.
- [x] `_units.py`, argument checks, gate and location (items 1-4 a-e).
- [x] Probe, scratch, R8 environment and R4's group lifecycle (items 4 d-f, 5, 6).
- [x] R3's classification, R19/R21, record assembly, R10 and R14 (items 4 f-i, 7).
- [x] Parts 1, 2 and 3 and the licence gate through the lane, part 3's wall time and RSS recorded; `ensure-node` for `runners` (Module, parent `eta_chemkit`); `hypergraph_updater.py --from-diff`; proof via `hyper_spec.py proof`.

**Operating notes.** Every test through the host lane (`hacf-host.py job run`). Proof items through `hyper_spec.py proof`. Explicit paths only.

## 4. The Negative Space (Constraints)

- **DO NOT** run any real engine, or write any engine-specific format here (slices 03-05).
- **DO NOT** use `shell=True`, `subprocess.run`'s timeout, or `sys.executable` as a default location.
- **DO NOT** default to `CONVERGED`: rows 9 and 10 are separate and both tested.
- **DO NOT** remove scratch before the group is gone, or swallow an interrupt.
- **DO NOT** probe by PID in tests (R17), or use a shebang with interpreter flags.
- **DO NOT** change `validators`, `geom`, `logging`'s contract or any existing test.

## Proof contract

- [ ] The new tests fail first (recorded); then `uv run pytest tests/test_runner_contract.py tests/test_records.py -q`, parts 1 and 2 and the licence gate exit 0 through the lane; part 3's wall time and RSS recorded (under 30 s and 300 MB).
- [ ] US3 and R6/R7: absent engine gives `MISSING_OPTIONAL_BACKEND` with the two-way hint and no process; each precedence case records its `location_source`; the relative executable runs.
- [ ] US4 and R4: timeout, interrupt, exception and normal exit each leave the grandchild dead (pipe EOF) and scratch per `keep_scratch`; the interrupt and exception propagate.
- [ ] US5 and R3: each classification row 4-10 is hit by a fake; no fake without a success signal is `CONVERGED`.
- [ ] US6, US7 and US13: the diff and its caught search limit; the pre-flight gate starts nothing on failure; no scratch path or environment value leaks into a record.

## Source material

- `missions/release-0.5.0/SPEC.md` §5.5 (`RunnerContract`), R1, R3, R4, R6-R8, R10, R11, R14, R15, R17, R19, R21; D-2 to D-7, D-9.
- `docs/handoff/v0.5.0.md` (`RunnerContract`).
- `src/eta_chemkit/validators/preflight.py` (`preflight`, `PROFILES`, `ValidationReport`), `src/eta_chemkit/validators/topology_diff.py` (`diff_topology`), `src/eta_chemkit/core/io_xyz.py` (`read_xyz`, `write_xyz`), slice 01's `logging`.

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- OPR.0.5.0.1 (the codes and `CalculationRecord`).
