---
id: OPR.0.5.0
mission: release-0.5.0
stage: wip
verified: "2027-01-01 against scaffold (hyper_scope mission create)"
created: "2027-01-01"
intent: "Give ChemKit one frozen, JSONL-serialisable CalculationRecord and one RunnerContract that runs externally installed xTB, PySCF, MACE and UMA in an isolated scratch directory and process group with a hard timeout, classifies each outcome fail-closed, and reports every engine-side outcome, including a missing or failed engine, as a structured record and never as a silent fallback."
depends_on: []
hacf_schema: 1
hacf_type: SuperPRD
hacf_status: compiled
node_id: null
lore_refs: [ADR-0002, ADR-0004, ADR-0005, ADR-0019, ADR-0024]
hacf_source: {draft: spec/active/Draft_PRD.md}
---

# SuperPRD: v0.5.0 Calculation records and the external-engine runner contract

## Intent

ChemKit gets two new packages:

- `eta_chemkit.logging`: `CalculationRecord`, a frozen Pydantic model of one engine run, with `append_jsonl(record, path)` and `read_jsonl(path)`.
- `eta_chemkit.runners`: `RunnerContract`, one shared run procedure, with four engine runners on top: `XtbRunner`, `PyscfRunner`, `MaceRunner` and `UmaRunner`. The contract runs the pre-flight check, resolves and probes the engine, manages the scratch directory, the process group and the wall-clock limit, classifies the outcome (failing closed), and runs the topology diff after an optimisation.

Every engine is a program or a Python environment the user installed. ChemKit ships no engine code, no model code and no weights, no engine becomes a dependency, and ChemKit downloads nothing. What raises and what does not (R1's wording): a caller fault raises `ChemKitError`; an interrupt (`KeyboardInterrupt`, or any exception raised while the engine runs) propagates only after the process group is killed and scratch is cleaned up (R4); every engine-side outcome, including a missing or failed engine and a timeout, is a `CalculationRecord` with a status and structured payloads, never a silent fallback to another engine.

Source of intent: `docs/handoff/v0.5.0.md` (TJ's milestone spec, read-only), the Master Handoff §2 rules 2, 3 and 5, and the Living Master Plan's "Standardized `RunnerContract` & `CalculationRecord` (Decided)".

## 1. Introduction & Goals

**Problem.**
1. Each Eta project calls engines its own way and logs results its own way. Nothing records the same facts for every run: which binary, which version, which command, how long it took, and whether it converged.
2. A missing engine tends to surface as a traceback, or as a quiet switch to another method, which the Master Handoff §2 rule 5 forbids.
3. v0.4.0 shipped `preflight`, `diff_topology` and `graph_key`. Nothing calls them around a run yet.

**What exists to build on** (v0.4.0 at `2c07555`; facts rechecked by the resolver at `8694ac1`):
- `ChemicalAsset` is a `FrozenModel` (ADR-0002) that survives a JSON round trip, as does `TopologyDiffResult` with its `FrozenMap[int, int]`.
- `ErrorCode` has 47 members. `MISSING_OPTIONAL_BACKEND`, `SCF_FAILED` and `TIMEOUT` were reserved in v0.1.0 for this milestone. `ErrorPayload` has `error_code`, `severity` (ERROR/WARNING/INFO), `message`, `offending_atom_indices`, `measured_value`, `expected_range`, `suggested_fix`.
- `len(ErrorCode) == 47` is pinned at `tests/test_core_asset.py:197`, `tests/test_core_elements.py:217`, `tests/test_geom_transforms.py:1579` and `tests/test_preflight_validator.py:70`. `tests/test_core_asset.py:198-199` also pin the sorted value list against `_EXPECTED_CODES` (line 143) and `ERROR_CODES == frozenset(_EXPECTED_CODES)`.
- `validators.preflight(asset, profile="organic", *, active_bonds=(), active_bond_range=(1.40, 2.60), bonds="infer", rule="cordero_scaled", scale=None) -> ValidationReport` with `passed`, `profile`, `errors` (ERROR only), `warnings`, `tiers_run`, `bond_source`. It raises only for caller faults (ADR-0024).
- `validators.diff_topology(before, after, ..., search_budget=1_000_000)` can raise `TOPOLOGY_SEARCH_LIMIT`.
- `eta_chemkit/__init__.py` resolves lazy names through `_LAZY` and a module `__getattr__` (v0.4.0 R18). `import eta_chemkit` imports neither `geom` nor `validators`.
- `src/` contains no `subprocess` use today: every process rule below is new code.

**Solution overview.** Two new packages, plus five new error codes appended in one place. Each engine runner is a small subclass that supplies: how to locate and probe the engine, how to write the job into scratch, the argv, and a parser that returns an outcome (success signal, final-state failure, values). Everything else lives once in `RunnerContract.run`. Tests never need a real engine: they point the runners at fake executables and fake Python "environments" written into `tmp_path`.

**Audience.** The Eta projects (Eta-TSOpt and Eta-RxnCat) when they adopt ChemKit; the v0.7.0 CLI, which will expose these runners; TJ, reading the JSONL logs.

## 2. Confidence Mandate

**Score: 9/10.** The handoff fixes the layout, the record's fields, the six statuses and the three acceptance tests. The red team's 21 findings each have a resolution in §5.1 (R1-R24). The lead ruled Q-2 A, Q-3 A, §5.3 (amended by RT-02), RT-01, RT-03, RT-04, and RT-05's default. The contract's mechanics are ordinary and fully testable with fakes. The point short of 10 is the engines' output formats: they are specified from documentation only, with no engine installed, so each parser is the project's claim, not a measurement. R3 makes that safe by failing closed: `CONVERGED` needs a positive, documented success signal per engine and task, and anything short of it is never `CONVERGED`.

**Settled (quoted from the lead's rulings of 01-01 06:15Z and 06:21Z; do not re-ask).** TJ can override any of them.
- **Q-2 A:** "taken under the standing rule. Add a seventh status, PREFLIGHT_FAILED. Runners call preflight (default profile "organic"; None skips it) and never start the engine on a failed report."
- **Q-3 A:** "taken. No real-engine check in v0.5.0. The parsers are pinned to documented markers and fail closed. TJ has option B (a throwaway env for one opt-in check) in an FYI."
- **§5.3:** "confirmed. Five new ErrorCodes (47 -> 52), with the same len(ErrorCode) pin edits as the 04:08Z ruling in the four named test files. Count edits only." Amended by **RT-02:** "accepted. s5.3 is amended: slice 01 also appends the five names to _EXPECTED_CODES in tests/test_core_asset.py (the sorted-values and frozenset asserts). Still additions only; no other change of meaning."
- **RT-01:** "accepted. Resolve adds a status-to-error-codes table, so every status is constructable: PREFLIGHT_FAILED gets its own code or carries the preflight codes explicitly; RUNTIME_ERROR/ENGINE_OUTPUT_UNPARSEABLE; a caught TOPOLOGY_SEARCH_LIMIT under CONVERGED becomes a warning."
- **RT-03:** "accepted, and it is a condition of Q-3 A. Fail closed: CONVERGED only on a positive success signal per engine and task (PySCF's converged flag checked explicitly); no default to CONVERGED."
- **RT-04:** "accepted. Start the child in its own session or process group and kill the group on every exit path (timeout, KeyboardInterrupt, exception); remove scratch only after the group is reaped. Test it with a fake engine that spawns a grandchild."
- **RT-05:** "default A taken under the standing rule (safe, no spend): `model` must be an existing local file path; the child runs with HF_HUB_OFFLINE=1 and the engines' offline switches; ChemKit downloads nothing. FYI to TJ with an override. Slice 05 only."
- The other Highs, Mediums and Lows: "resolve's judgement, within the project rules."

**Open for TJ.**
- **Q-1 (ASE in the user's MACE/UMA environment).** Only slice 05 waits on it, and slice 05 is droppable: nothing depends on it. Slice 05 starts only after TJ's answer, relayed by the lead. It is written so that A (`energy`, `gradient`, `opt` through ASE's `BFGS`) or B (`energy` and `gradient` only) can be built from the same spec. If TJ picks C, the lead drops slice 05 and the README records that the handoff's MACE/UMA clause is unmet.
- **RT-05 override** (FYI sent by the lead): default A stands until TJ says otherwise.
- **Q-3 B** (FYI): not in this mission. If TJ ever takes it, R22 governs the captures.

## 3. Scope

### In scope

1. `CalculationRecord`, `STATUSES`, `append_jsonl`, `read_jsonl` (`src/eta_chemkit/logging/records.py`), with R1's status-to-codes table and R13's JSONL contract.
2. Five new `ErrorCode` members (§5.4) and the pin amendments R2 allows.
3. `RunnerContract` (`src/eta_chemkit/runners/contract.py`): argument checks, the pre-flight gate, location and probe, scratch lifecycle, process-group execution with a kill on every exit path, fail-closed classification, path scrubbing, post-optimisation topology diff, record assembly. `runners/_units.py` holds the two CODATA 2022 constants.
4. `XtbRunner` (`xtb_runner.py`): `energy`, `gradient`, `opt`, `hess`.
5. `PyscfRunner` (`pyscf_runner.py`) on a shared script-runner helper (`runners/_script_runner.py`) and a fixed template (`runners/_scripts/run_pyscf.py.tmpl`): `energy`, `gradient`, `opt` (geomeTRIC in the user's environment), `hess`.
6. `MaceRunner` and `UmaRunner` (`mace_runner.py`, `uma_runner.py`, templates `run_mace.py.tmpl`, `run_uma.py.tmpl`) as Q-1 decides. Droppable.
7. Release v0.5.0: lazy top-level exports, `__version__ = "0.5.0"`, README, CHANGELOG, the Living Master Plan working copy, and suite part 3.

### Out of scope (v0.5.0)

- Any engine, ASE, or an engine's dependency in `pyproject.toml` or `uv.lock`, optional extras included.
- GPU. Every runner forces CPU. A `device` argument waits for TJ.
- Downloading models, weights or anything else, at build, test or run time (R5).
- A real-engine check (Q-3 A). Transition-state searches, IRC, engine-driven scans, conformer search.
- A job queue, a daemon, or parallel dispatch. One call is one blocking run.
- `SystemState` (stays deferred).
- The release-0.4.0 follow-ups (a)-(e) in `missions/release-0.4.0/NOTES.md`. (a), the licence gate reading bundled SBOMs, belongs with v0.9.0's licence audit; v0.5.0 adds no package, so no new SBOM exists to read, and slice 06's proof says so explicitly. (b) and (e) are TJ's; (c) and (d) touch only v0.4.0 code.
- Slice 08 of v0.4.0 (vdW clash) and US15: still waiting on TJ's source.

## 4. User Stories (Atomic)

- **US1 (P0).** As a caller, I want every run logged the same way. *Acceptance:* `CalculationRecord` has §5.5's fields, is frozen, forbids extra fields, and `CalculationRecord.model_validate_json(r.model_dump_json()) == r` for a record of every status. Every row of R1's table constructs; every violation of it raises `ValueError`.
- **US2 (P0).** As a caller, I want a run log I can append to and read back. *Acceptance:* R13: `append_jsonl(r, p)` writes exactly one `\n`-terminated line in one `write` on an `O_APPEND` descriptor under an advisory `fcntl.flock`, creating the file if absent. `read_jsonl(p)` returns the records in order. A malformed line, an unknown `record_schema` or a torn final line raises `INVALID_RECORD` naming the 1-based line. An I/O failure raises `IO_ERROR`.
- **US3 (P0).** As a caller without an engine, I want a clear answer, not a traceback. *Acceptance:* `XtbRunner(executable="<absent>").run(water, "energy")` returns `MISSING_OPTIONAL_BACKEND` with one ERROR payload of that code whose `suggested_fix` names the engine and both ways to point ChemKit at it (argument and environment variable). It raises nothing and starts no process at all. R6's precedence is observable in `settings["location_source"]`.
- **US4 (P0).** As a caller, I want a hung or interrupted engine stopped and its mess removed. *Acceptance:* A fake that sleeps past `timeout_s=0.5` gives `TIMEOUT` with a `TIMEOUT` payload. A `KeyboardInterrupt` or an exception raised while the engine runs propagates to the caller. In all three cases, and after a normal exit, the fake's grandchild is dead (proven by a pipe EOF, R4/R17), and the scratch directory is gone when `keep_scratch=False`, or exists and is named in the record when `keep_scratch=True`.
- **US5 (P0).** As a caller, I want failures told apart and never mislabelled as success. *Acceptance:* Fake outputs per engine and task map to `CONVERGED`, `SCF_FAILED`, `MAX_STEPS`, `RUNTIME_ERROR` exactly as R3's table says. A fake that exits 0 without the engine's positive success signal, or without a required value, is `RUNTIME_ERROR` with `ENGINE_OUTPUT_UNPARSEABLE`, never `CONVERGED`. A transient mid-run failure line followed by a final success is `CONVERGED`.
- **US6 (P0).** As a caller, I want to know if an optimisation changed my molecule. *Acceptance:* After an `opt` that produced a geometry (`CONVERGED` or `MAX_STEPS`), `record.topology_diff == diff_topology(input, output, search_budget=diff_budget)`. A `TOPOLOGY_SEARCH_LIMIT` is caught into `errors` as a WARNING, with `topology_diff=None` and the status unchanged.
- **US7 (P0).** As a caller, I want bad input stopped before anything starts. *Acceptance:* A 0.3 Å H–H pair with `preflight="organic"` gives `PREFLIGHT_FAILED`, starts no process (not even the probe), and carries preflight's `NUCLEAR_CLASH` ERROR verbatim. Preflight WARNINGs on a passing report are copied into `errors` as WARNINGs. With `preflight=None`, `record.preflight_profile is None` and no check runs. An unknown profile raises `INVALID_RUNNER_INPUT`.
- **US8 (P0).** As a caller, I want xtb driven correctly. *Acceptance:* For each task the argv is pinned exactly (R20). `--chrg` is `asset.charge`, `--uhf` is `multiplicity - 1`. The energy, gradient, optimised geometry and imaginary-mode count are read from the documented files, and each task's success signal is the documented one.
- **US9 (P0).** As a caller, I want PySCF runs reproducible and injection-proof. *Acceptance:* The script is a fixed template, byte-identical for every job within one ChemKit version, and its sha256 is recorded. All caller values reach it only through `job.json`. A basis or functional string containing `"`, a newline or `__import__` runs no code. SCF convergence is read from the explicit `converged` flag: `false` is `SCF_FAILED`.
- **US10 (P1).** As a caller, I want MACE and UMA through my own environment. *Acceptance:* (Q-1) As US9, plus: CPU forced, `model` an existing local file (R5) passed verbatim, the offline switches set in the child, energies converted from eV and gradients from −force in eV/Å (R12).
- **US11 (P0).** As a maintainer, I want the suite to need no engine. *Acceptance:* `tests/test_records.py`, `tests/test_runner_contract.py` and `tests/test_runners.py` pass with no engine installed. They form suite part 3, under 30 s wall and 300 MB through the lane. Part 2's explicit file list excludes them (R18).
- **US12 (P0).** As a user, I want v0.5.0 documented. *Acceptance:* `__version__ == "0.5.0"`. `import eta_chemkit` loads none of `runners`, `logging`, `validators`, `geom`. README and CHANGELOG state each runner's tasks, the fake-only test status and "documented, not measured" output formats (Q-3 A), Q-1's outcome, R5's offline rule and every record field that can carry a local path (R10).
- **US13 (P0).** As a user who may share a log, I want records to leak as little as possible. *Acceptance:* R10: the scratch path never appears in a record unless `keep_scratch=True` (then only in `scratch_dir`); tails and messages carry `<scratch>` in its place. ChemKit adds no environment-variable value to any record.

## 5. Technical Specifications

### 5.1 Resolutions (one per red-team finding, and the lead's rulings)

| R | Finding | Status | Resolution |
| R1 | RT-01 (high), Q-2 | resolved (lead: RT-01, Q-2 A) | **Status-to-codes table**, enforced by `CalculationRecord`'s model validator (a violation is `ValueError`). The rule is on ERROR payloads only; WARNING and INFO payloads are allowed under every status. `CONVERGED`: no ERROR payload, and `energy_hartree` set. `SCF_FAILED` → every ERROR code is `SCF_FAILED`. `MAX_STEPS` → `MAX_STEPS`. `TIMEOUT` → `TIMEOUT`. `MISSING_OPTIONAL_BACKEND` → `MISSING_OPTIONAL_BACKEND`. `RUNTIME_ERROR` → each ERROR code is `RUNTIME_ERROR` or `ENGINE_OUTPUT_UNPARSEABLE`. `PREFLIGHT_FAILED` → each ERROR code is preflight's own, carried verbatim: any registered code **except** the seven runner-outcome codes (`MISSING_OPTIONAL_BACKEND`, `SCF_FAILED`, `TIMEOUT`, `MAX_STEPS`, `RUNTIME_ERROR`, `ENGINE_OUTPUT_UNPARSEABLE`, `INVALID_RUNNER_INPUT`). PREFLIGHT_FAILED gets no code of its own, so the count stays at 52 as ruled. Every non-`CONVERGED` status needs at least one ERROR payload. A caught `TOPOLOGY_SEARCH_LIMIT` is a WARNING under any status. **Intent wording:** "none of them raises" now reads as in §Intent: caller faults raise, interrupts propagate after cleanup, everything else is a record. |
| R2 | RT-02 (high), draft §5.3 | resolved (lead: §5.3 amended by RT-02) | Slice 01 may change exactly: the four `len(ErrorCode) == 47` assertions to `52`, and append the five new names to `_EXPECTED_CODES` in `tests/test_core_asset.py`. Additions only; nothing else in an existing test changes meaning. `test_geom_transforms.py`'s `names[22:28]` slice stays valid because the codes are appended. Any other edit to an existing test is a stop. |
| R3 | RT-03 (high), Q-3 A | resolved (lead: RT-03, a condition of Q-3 A) | **Fail closed.** Each engine parser returns an outcome: `success` (the engine's documented positive signal for this task, read from the final state), `failure` (`None`, `"SCF"` or `"MAX_STEPS"`, from final-state evidence only: a per-step warning inside a run that later ends successfully never counts), and the values. Classification (first match wins): (1) caller fault raises `INVALID_RUNNER_INPUT`; (2) preflight not passed → `PREFLIGHT_FAILED`; (3) location unresolved, not executable, probe exit ≠ 0 or probe timeout (30 s), or for `opt` a required optimiser missing (R9) → `MISSING_OPTIONAL_BACKEND`; (4) wall clock exceeded `timeout_s` → `TIMEOUT` (`measured_value=timeout_s`); (5) a Python template reports an engine-module `ImportError` → `MISSING_OPTIONAL_BACKEND`; (6) `failure == "SCF"` → `SCF_FAILED`; (7) `failure == "MAX_STEPS"` → `MAX_STEPS`; (8) exit code ≠ 0 (a signal included) → `RUNTIME_ERROR` with `RUNTIME_ERROR` (exit code in the message); (9) exit 0 but no success signal, or a required value missing or malformed → `RUNTIME_ERROR` with `ENGINE_OUTPUT_UNPARSEABLE`, naming the file and the value; (10) exit 0, success signal, every required value present and finite → `CONVERGED`. There is no default to `CONVERGED`. **Per engine:** xtb's success signal is its documented normal-termination line for every task, and for `opt` also its documented convergence evidence (the red team cites the `.xtboptok` marker file and the absence of a `NOT_CONVERGED` file, *doc, to verify*). The Python templates write explicit booleans into `result.json`: `scf_converged` (PySCF's `mf.converged`, checked explicitly), and `opt_converged` for `opt`; the contract needs each applicable flag to be `true`. `scf_converged == false` → `failure="SCF"`; `opt_converged == false` → `failure="MAX_STEPS"`. Slices 03-05 pin, per task, the signal, the failure markers, the files read and the fields filled, citing the documentation page and version. If no documented positive signal can be found for a task, that task is not shipped: it raises `INVALID_RUNNER_INPUT` (D-11 style) and the slice reports the gap to the lead. It is never built on an absence of failure markers. |
| R4 | RT-04 (high) | resolved (lead: RT-04) | **Process-group lifecycle.** `Popen(argv, shell=False, start_new_session=True, stdin=DEVNULL, stdout=<scratch>/stdout.txt, stderr=<scratch>/stderr.txt, cwd=<scratch>, env=<R8 env>)` in a `try`/`finally`. The `finally` runs on every exit path: a normal exit, a timeout, `KeyboardInterrupt`, or any exception. It runs `_kill_group(pgid)`: `os.killpg(pgid, SIGTERM)`, a 2 s grace, `os.killpg(pgid, SIGKILL)`, `wait()` on the leader, then poll `os.killpg(pgid, 0)` every 50 ms for up to 2 s until `ProcessLookupError`. `ProcessLookupError` at any step means done. It always runs, even after a normal exit, so a daemonised grandchild never survives. Scratch is removed only after the group is gone. If the group still answers after the poll (a zombie under a non-reaping PID 1), scratch is kept, `scratch_dir` is set, and a WARNING `IO_ERROR` names the process group. The interrupt or exception is re-raised after cleanup, with no record returned. `wall_time_s` is `time.perf_counter` from `Popen` to the leader's exit. This deviates from the handoff's `subprocess.run` on purpose: `run`'s timeout kills only the direct child. POSIX only (Linux and macOS). |
| R5 | RT-05 (high), D-10 | resolved (lead: default A; TJ may override) | **ChemKit downloads nothing.** `MaceRunner`/`UmaRunner` take `model: str | os.PathLike`, with no default. It must be an existing regular file, checked before anything starts (otherwise `INVALID_RUNNER_INPUT`). It is passed to the engine's documented local-file loader as an absolute path. The child environment sets `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1` and any offline switch the engine's documentation names (cited in slice 05's proof). `settings["model"]` records the file's basename and `settings["model_sha256"]` its sha256 (reproducible provenance without a home path). The README says that engine-side caches are the user's. Applies to slice 05 only. |
| R6 | RT-06 (medium), D-12 | resolved | **Location precedence.** `XtbRunner(executable: str | os.PathLike | None = None)` and `python: str | os.PathLike | None = None` for the Python runners. Order: the argument; else the environment variable (`ETA_CHEMKIT_XTB`, `ETA_CHEMKIT_PYSCF_PYTHON`, `ETA_CHEMKIT_MACE_PYTHON`, `ETA_CHEMKIT_UMA_PYTHON`); else, for xtb only, `xtb` on `PATH` (R7). The Python runners never search `PATH` and never use `sys.executable`. `settings["location_source"]` is `"argument"`, `"env"` or `"path"`. An empty argument or environment value is a caller fault (`INVALID_RUNNER_INPUT`), not a skip. |
| R7 | RT-07 (medium) | resolved | **Absolute before `Popen`.** A location containing `/` is made absolute against the caller's cwd (`os.path.abspath`) and must be a regular file with `os.access(X_OK)`. A bare name (xtb only) is looked up with `shutil.which(name, path=<PATH with empty entries and "." removed>)`. The absolute path is stored in `executable_path` and used as `argv[0]`. A test runs a relative `executable=` with the caller's cwd elsewhere. |
| R8 | RT-08 (medium), D-6, D-9 | resolved | **Child environment and probe placement.** The child inherits the environment, then: `CUDA_VISIBLE_DEVICES=""`; `OMP_NUM_THREADS`, `MKL_NUM_THREADS`, `OPENBLAS_NUM_THREADS` = `threads`; `TMPDIR`, `TMP`, `TEMP` and `PYSCF_TMPDIR` = `<scratch>/tmp` (created); plus R5's offline switches for slice 05. The probe runs in its own fresh `mkdtemp` directory with the same environment, the same group kill (R4) and a 30 s limit, and that directory is removed after it. Probe time is outside `wall_time_s` and `timeout_s`. Engine caches under the user's home (torch, Hugging Face) are not managed by ChemKit, and the README says so. |
| R9 | RT-09 (medium) | resolved | Script runners run `[python, "-I", "<name>.py"]`, matching the probe. The PySCF probe is `[python, "-I", "-c", <fixed text>]` that imports only `importlib.util`, `importlib.metadata` and `json`, and prints one JSON line `{"pyscf": <version or null>, "geometric": <version or null>}`. A null `pyscf` is row 3. `opt` with a null `geometric` is row 3 as well, decided before the engine starts; other tasks run without geomeTRIC. |
| R10 | RT-10 (medium), RT-06's env note | resolved | **Path scrubbing and no environment values.** Before recording, every occurrence of the scratch path (as given and as `os.path.realpath`) in `stdout_tail`, `stderr_tail` and every payload `message` is replaced by `<scratch>`. `scratch_dir` is set only when `keep_scratch=True`. `executable_path` stays verbatim (provenance, by design). `command` holds only relative file names after `argv[0]` (D-4). ChemKit never writes an environment-variable value into a record; the engine's own output in the tails is the user's. The README lists every field that can carry a local path: `executable_path`, `scratch_dir`, the tails, `input_asset.provenance`. Tests: a fake prints its cwd and `sys.argv` to stderr, and the scratch path appears nowhere in the serialised record; a fake with a sentinel environment value that it does not print leaves the sentinel absent from the record. |
| R11 | RT-11 (medium), Q-2 | resolved | **Pre-flight gate.** `preflight: str | None = "organic"` must be `None` or in `validators.PROFILES`, or `run()` raises `INVALID_RUNNER_INPUT`. `preflight_active_bonds: Sequence[tuple[int, int]] = ()` is passed to `preflight` as `active_bonds`, so `ts_guess` is usable. Preflight's own caller-fault raises (such as `INVALID_ATOM_INDEX`) propagate unchanged. The gate runs before the location and probe (row 2 before row 3), so a failed report starts no process at all. A failed report's ERRORs go into `errors` verbatim, and a passed report's WARNINGs are copied as WARNINGs into every record of that run. `preflight_profile` records the profile, or `None` when skipped. |
| R12 | RT-12 (medium), D-8 | resolved | **Units and derived values.** `max_grad` is set only for the `gradient` task: the largest per-atom Euclidean norm of the gradient, in hartree/bohr. It is `None` for `energy`, `opt` and `hess`. Force-based engines: gradient = −force; `g[Eh/bohr] = −F[eV/Å] × 0.529177210544 / 27.211386245981` (CODATA 2022, both constants once in `runners/_units.py` with the citation). `n_imag_freqs` (for `hess` only) counts modes whose signed frequency is below `−imag_threshold_cm1`, where `imag_threshold_cm1: float = 10.0` is a runner argument recorded in `settings`. Imaginary frequencies are signed negative. Translation and rotation modes near zero fall inside the band and are never counted. The Python templates write signed real frequencies in cm⁻¹ into `result.json`. |
| R13 | RT-13 (medium) | resolved | **JSONL contract.** `append_jsonl(record, path)`: encode `record.model_dump_json()` + `"\n"` as UTF-8, open with `O_WRONLY|O_APPEND|O_CREAT` (mode 0o644), take `fcntl.flock(LOCK_EX)`, one `os.write` of the whole line (looping only on a short write), unlock, close. No `fsync` (documented). `read_jsonl(path)` is strict: each line must parse as a record with `record_schema == "ck-record/1"`. A malformed line, an unknown `record_schema` or a final line without `\n` (a torn append) raises `INVALID_RECORD`, with the 1-based line in the message and, for the torn case, a `suggested_fix` to truncate it. Empty lines are errors too. A future field means `ck-record/2`, and an old reader refuses it explicitly. That is the intended forward contract. |
| R14 | RT-14 (medium) | resolved | **Tails and memory.** Tails are read with `seek(max(0, size - 16_000))`, decoded UTF-8 with `errors="replace"`, then cut to the last 4,000 characters, so the caller never reads a whole stream. The stdout and stderr files are unbounded on disk (documented in the README). `PyscfRunner(max_memory_mb: int = 4000)` is passed explicitly to PySCF and recorded in `settings`. |
| R15 | RT-18 (low), D-2 | resolved | **Caller faults raise `INVALID_RUNNER_INPUT`:** an input that is not a `ChemicalAsset`; a task not in `TASKS = ("energy", "gradient", "opt", "hess")` or not supported by the engine; `timeout_s` not a finite float or int > 0, or a bool; `threads`, `gfn`, `max_steps` or `max_memory_mb` not an int, a bool, or out of range (`threads >= 1`, `gfn in {0, 1, 2}`, `max_steps >= 1`, `max_memory_mb >= 1`); an xtb `opt_level` outside xtb's documented levels (pinned in slice 03 from the docs); a PySCF `method` not `"HF"`/`"DFT"`, or `"DFT"` without `xc`; a `run_id` that is not a `str` matching `[A-Za-z0-9._-]{1,64}`; `diff_budget` not an int >= 1; `imag_threshold_cm1` not finite and >= 0; D-11's unrepresentable requests. **PySCF pins:** reference RHF/RKS for `spin == 0`, UHF/UKS otherwise; `conv_tol=1e-9`, `max_cycle=100`, `grids.level=3` for DFT, each a runner argument, passed through `job.json` and recorded in `settings`. **Settings typing:** each runner pins its keys and their types; thresholds are stored as `float`, counts as `int`, so equal settings compare equal after a round trip. |
| R16 | RT-19 (low) | resolved | Templates ship as package data `runners/_scripts/run_<engine>.py.tmpl`, with no `__init__.py` in `_scripts/`, so they are not importable modules. The runner copies the bytes to `<scratch>/run_<engine>.py`. `script_sha256` is the sha256 of those bytes. Slice 04 checks that the built wheel contains the template and that `pkgutil.walk_packages` over `eta_chemkit` imports nothing from `_scripts`. |
| R17 | RT-15 (medium) | resolved | **Fakes.** Each fake engine is a `#!/bin/sh` wrapper that runs `exec "<sys.executable>" -I -S "<fake>.py" "$@"`, with every path quoted; the Python body lives next to it. No shebang carries interpreter flags. The grandchild test proves death by a pipe: the grandchild inherits a pipe's write end and sleeps; the test asserts that reading the read end hits EOF within 5 s after `run()` returns. No PID probing. The fakes' `sys.executable` shebang target is a test fixture and does not break the "no `sys.executable` default" rule. |
| R18 | RT-16 (medium) | resolved | **Suite parts.** Part 1 is unchanged (`tests/test_geom_transforms.py tests/test_geom_graph.py tests/test_zmatrix_ring_scan.py`). Part 2 is every other `tests/test_*.py` **except** the three part-3 files, by explicit path, plus `tests/rdkit_check`. Slice 01's proof writes the exact part-2 command line, and later slices reuse it. Part 3 is `tests/test_records.py tests/test_runner_contract.py tests/test_runners.py` (growing slice by slice). Part 2 keeps its v0.4.0 count (998 passed, 6 skipped) plus slice 06's new lazy-export tests, each named in the proof. |
| R19 | RT-17 (low) | resolved | **`opt` geometry.** `output_asset` is set for `opt` when the engine wrote a final geometry: required for `CONVERGED`, and filled for `MAX_STEPS` when the engine's documented last-geometry file exists (the topology diff then runs on it too). It is built with the input's symbols order checked, the input's charge and multiplicity, no bonds, and provenance with `xyz_charge_source` and `xyz_multiplicity_source` set to `"input"` and no `xyz_comment` (an engine's comment may carry a version or a path). |
| R20 | draft §5.6, RT-12 | resolved | **Per-engine tables.** Each engine slice pins a table per task: argv, success signal, failure markers, files read, units and fields filled, citing the documentation page and version read. xtb's argv: `[exe, "input.xyz", "--gfn", str(gfn), "--chrg", str(q), "--uhf", str(mult - 1), <task flag>]`; `--sp`, `--grad`, `--opt <opt_level>`, `--hess`; `gfn` default 2, `opt_level` default `"normal"`. The energy is the final summary's total energy, not a per-step line. The probe is `[exe, "--version"]`. |
| R21 | RT-21 (low), US6 | resolved | The topology diff runs after the engine, outside `timeout_s` and `wall_time_s`, as `diff_topology(input, output, bonds="infer", search_budget=diff_budget)` with `diff_budget: int = 1_000_000`. Both sides use inferred bonds, so an input's explicit bonds are ignored. The README states both facts. |
| R22 | RT-20 (low), Q-3 | recorded (Q-3 A taken) | No real capture exists in v0.5.0. If TJ later takes Q-3 B, a tracked generator under `tools/` writes captures into `tests/candidate_outputs/OPR.0.5.0.*/`, never a seat; they pass the pre-push privacy gate, and only TJ promotes them to `tests/fixtures/`. |
| R23 | red-team §5.7 notes | resolved | `_LAZY` becomes a name → module map. The seven new names load from `eta_chemkit.runners` or `eta_chemkit.logging`. `tests/test_lazy_exports.py` gains a separate new test for them; the existing `NAMES` loop is not changed. `"logging"` and `"runners"` are not in `eta_chemkit.__all__` (asserted), so `from eta_chemkit import *` never shadows the stdlib `logging`. That a star import now loads `runners`, `logging` and `validators` is accepted and stated, as it was for v0.4.0's names. D-1's test also pins that `eta_chemkit.logging is not logging` after both are imported. |
| R24 | red-team §3 note, §5.6 UMA note | resolved | Slice 05's licence record keeps the package licence (mace-torch, fairchem-core, read licence-first, field and LICENSE only) separate from the model-checkpoint licence, which ChemKit neither ships nor endorses; the README says the model's licence is the user's concern. No real model name appears in tests or fixtures. UMA's charge and spin mapping (`atoms.info`, and whether `spin` is the multiplicity or 2S) is pinned in slice 05 from the fairchem documentation, cited. |

**Kept from the draft (D-1 to D-12), as amended above:** D-1 (package path, absolute imports, R23's tests); D-2 (R15); D-3 (`run_id`); D-4 (`cwd=<scratch>`, relative names after `argv[0]`); D-5 (R4); D-6 (`tempfile.mkdtemp(prefix="chemkit-<engine>-", dir=scratch_root)`, `scratch_root=None` by default, a removal failure adds a WARNING `IO_ERROR` and never changes the status, R4's ordering); D-7 (R14); D-8 (R12); D-9 (R8; the Python templates also pass `device="cpu"`); D-10 (replaced by R5); D-11 (representability: MACE foundation models raise for `charge != 0` or `multiplicity != 1`; UMA takes both through its documented `omol` task; xtb and PySCF take both); D-12 (replaced by R6 and R7).

### 5.2 Blast radius

`python3 .agents/scripts/hyper_ledger.py impact --nodes errors,eta_chemkit,validators` flags the whole 15-node graph, because `errors` is imported everywhere (checked by the architect and the red team, identical).
**Changed:** `errors` (five appended members), `eta_chemkit` (slice 06: `_LAZY` map, version).
**Read only:** `validators` (`preflight`, `PROFILES`, `diff_topology`, `TopologyDiffResult`), `io_xyz` (`read_xyz`, `write_xyz`), `asset`.
**New:** a `logging` node (Module, parent `eta_chemkit`; slice 01) and a `runners` node (Module, parent `eta_chemkit`; slice 02), each added through `hyper_ledger.py ensure-node` by its first builder, with the engine runners inside `runners`.
**Direction:** `runners -> logging -> validators -> geom -> core`. `logging` never imports `runners`; nothing below imports either.
**Couplings:** R2's pin edits; R23's lazy-export test; the licence gate (unchanged); part 2's file list (R18).

### 5.3 Execution checklist (slice order)

1. **01-records.** The five codes and R2's pins. `eta_chemkit.logging` with `CalculationRecord`, `STATUSES`, R1's validator, `append_jsonl`/`read_jsonl` per R13. D-1's module-identity test. `tests/test_records.py`.
2. **02-contract.** `RunnerContract` and `_units.py`: R15's argument checks, R11's gate, R6/R7's location, the probe (R8), scratch, R4's group lifecycle, R3's classification over a parser outcome, R10's scrubbing, R14's tails, R19/R21's opt geometry and diff, record assembly. Tested through a test-only subclass driving fakes (`tests/test_runner_contract.py`). Depends on 01.
3. **03-xtb.** `XtbRunner` per R20 and R3, documentation only. Depends on 02.
4. **04-pyscf.** `_script_runner.py` (the helper slice 05 reuses), `run_pyscf.py.tmpl` (R16), `PyscfRunner` per R3, R9, R12, R15. Depends on 02.
5. **05-mace-uma** (droppable, waits on Q-1). `MaceRunner`, `UmaRunner`, their templates, R5, R12, R24. Starts only with TJ's Q-1 answer relayed by the lead. Depends on 04. No slice depends on it.
6. **06-release.** R23's lazy exports, `__version__ = "0.5.0"`, README, CHANGELOG `[0.5.0]`, the Living Master Plan working copy, part 3 measured through the lane. Runs after 01-04 are audited, and after 05 if the lead keeps it. It has no `depends_on` on 05; the README records whichever way Q-1 went.

### 5.4 New error codes (slice 01; appended in this order after `TOPOLOGY_SEARCH_LIMIT`; each value equals its name)

`MAX_STEPS`, `RUNTIME_ERROR`, `ENGINE_OUTPUT_UNPARSEABLE`, `INVALID_RUNNER_INPUT`, `INVALID_RECORD`. The reserved `MISSING_OPTIONAL_BACKEND`, `SCF_FAILED` and `TIMEOUT` are used as they stand. `PREFLIGHT_FAILED` is a status only (R1). `len(ErrorCode)` goes from 47 to 52.

### 5.5 Contracts

**`CalculationRecord`** (`FrozenModel`, ADR-0002; the handoff's fields in the handoff's order, then the added ones):

| Field | Type | Rule |
|---|---|---|
| `run_id` | `str` | D-3; `[A-Za-z0-9._-]{1,64}`, else `uuid.uuid4().hex` |
| `engine` | `Literal["xtb", "pyscf", "mace", "uma"]` | the test-only contract subclass uses `"xtb"` |
| `engine_version` | `str \| None` | from the probe; `None` with a WARNING payload if unreadable |
| `executable_path` | `str \| None` | absolute (R7); `None` only when the location is unresolved |
| `command` | `tuple[str, ...]` | the argv run; `()` if nothing ran |
| `wall_time_s` | `float` | `>= 0`, finite; R4; `0.0` if nothing ran |
| `status` | `Literal[...]` | `STATUSES = ("CONVERGED", "SCF_FAILED", "MAX_STEPS", "TIMEOUT", "MISSING_OPTIONAL_BACKEND", "RUNTIME_ERROR", "PREFLIGHT_FAILED")` |
| `energy_hartree` | `float \| None` | finite |
| `max_grad` | `float \| None` | R12, finite, `>= 0` |
| `n_imag_freqs` | `int \| None` | `>= 0`, `hess` only |
| `input_asset` | `ChemicalAsset` | as given |
| `output_asset` | `ChemicalAsset \| None` | `opt` only, R19 |
| `topology_diff` | `TopologyDiffResult \| None` | set only if `output_asset` is |
| `errors` | `tuple[ErrorPayload, ...]` | ERRORs first, then WARNINGs, then INFOs, each in the order raised |
| `record_schema` | `Literal["ck-record/1"]` | R13 |
| `task` | `Literal["energy", "gradient", "opt", "hess"]` | |
| `settings` | `FrozenMap[str, str \| int \| float \| bool]` | the engine inputs after defaults, typed per key (R15), plus `location_source` (R6) |
| `started_at` | `str` | UTC ISO-8601, second precision, `Z` |
| `exit_code` | `int \| None` | the leader's `returncode`; negative is a signal |
| `stdout_tail`, `stderr_tail` | `str` | R14, scrubbed (R10) |
| `scratch_dir` | `str \| None` | only with `keep_scratch=True`, or R4's kept-scratch case |
| `script_sha256` | `str \| None` | the Python-script runners (R16) |
| `preflight_profile` | `str \| None` | R11 |
| `chemkit_version` | `str` | `eta_chemkit.__version__` |

**Invariants** (model validator, `ValueError`): R1's table; `opt` + `CONVERGED` requires `output_asset` with the same symbols in the same order as `input_asset`; `topology_diff` only with `output_asset`; `output_asset` only for `opt`; `n_imag_freqs` only for `hess`; `errors` in severity order.

**Import rule.** `logging/records.py` imports `core` and `validators.topology_diff` (for the type), never `runners`. Importing `eta_chemkit.logging` therefore loads `validators` and `geom`. That is accepted; the lazy rule is about `import eta_chemkit` itself.

**`RunnerContract`** (base): `__init__(self, *, timeout_s: float = 3600.0, keep_scratch: bool = False, scratch_root: str | os.PathLike | None = None, threads: int = 1, preflight: str | None = "organic", preflight_active_bonds: Sequence[tuple[int, int]] = (), diff_budget: int = 1_000_000)`; `run(self, asset: ChemicalAsset, task: str, *, run_id: str | None = None) -> CalculationRecord`. Subclass hooks (private): locate, probe argv and its reader, `supported_tasks`, write job files, argv, parse outcome. `TASKS` is exported from `eta_chemkit.runners`.

### 5.6 Dependencies and licence checks

None added, to the runtime, to `dev`, or to any extra. `uv.lock` is unchanged, and `tools/licence_gate.py` passes unchanged. Stdlib only: `subprocess`, `os`, `signal`, `tempfile`, `shutil`, `fcntl`, `json`, `uuid`, `hashlib`, `importlib.resources`, `time`, `math`, `re`. `fcntl` exists on Linux and macOS; Windows is out of scope. **Licence-first reads** (licence field and LICENSE only, recorded in the slice proof with package, version, licence and how it was read) before any of their documentation is relied on: xtb (LGPL-3.0: run only as an external binary, never read, documentation only) in slice 03; pyscf and geomeTRIC in slice 04; mace-torch, fairchem-core and ASE in slice 05 (R24). None becomes a dependency; the reads exist because the templates name them.

## 6. Negative Constraints

- **DO NOT** add any engine, ASE, or an engine's dependency to `pyproject.toml` or `uv.lock`, not even as an optional extra.
- **DO NOT** read, copy or derive from the source, model code or weights of xTB, PySCF, MACE, fairchem/UMA, geomeTRIC or ASE. Use documentation only, cited in the proof.
- **DO NOT** fall back: no second engine, no `sys.executable` default, no `PATH` search for a Python engine, no default model, no retry with other settings.
- **DO NOT** classify `CONVERGED` without the engine's positive success signal (R3), or match a failure marker outside the final state.
- **DO NOT** use `shell=True`, or interpolate any caller value into a script's text.
- **DO NOT** remove scratch before the process group is gone, or return from `run()` while a process of the group lives (R4).
- **DO NOT** use a GPU, or pass any `device` other than `"cpu"`.
- **DO NOT** download anything, at build, test or run time (R5).
- **DO NOT** write an environment-variable value, or the scratch path outside `scratch_dir`, into a record (R10).
- **DO NOT** run a real engine in any test or proof (Q-3 A). Every test and timing runs through the host heavy-job lane.
- **DO NOT** put home paths, hostnames or machine-specific defaults in tracked files, defaults, fixtures or the README.
- **DO NOT** change `validators`, `geom` or existing tests beyond R2 and R23's new assertions.
- **DO NOT** read `Eta_Scripts`, OIN-SMILES, Eta-TSOpt heldout data, `benchmarks/sets/**`, or Transition1x-derived data. Eta-RxnCat and Eta-TSOpt may be read (read-only, with attribution) for how they call xtb today; none of their engine-output captures may be copied into fixtures.

## 7. Risks & Mitigation

| Risk | Mitigation |
|---|---|
| Documented output markers differ from a real engine version's output (the missing point). | R3: fail closed on a positive success signal; a missing signal or value is `ENGINE_OUTPUT_UNPARSEABLE`, never a guess. The README lists each engine's format as "documented, not measured". Q-3 B stays open to TJ (R22). |
| A grandchild or a daemonised process outlives the call. | R4: own session, group kill on every exit path, scratch only after the group is gone; R17's pipe-EOF test. |
| Code injection through basis, functional or model names. | US9: fixed templates plus `job.json`; a hostile-string test. |
| Records leak local paths or secrets if a user shares a log. | R10 scrubbing, no environment values, the README's field list. |
| `eta_chemkit.logging` shadows or is confused with the stdlib. | D-1 and R23's tests; absolute imports everywhere. |
| The engine downloads weights behind ChemKit's back. | R5: local model file, offline switches. |
| Suite time grows. | A separate part 3; timeouts of 0.5 s or less; `/bin/sh` wrappers with `-I -S` (R17). |
| Q-1 C or a late "no". | Slice 05 is droppable; nothing depends on it. |
| A large input makes each JSONL line large. | Accepted: one record is one line. The README says the log embeds both assets. |

## 8. Success Metrics

- The handoff's three acceptance checks pass: `uv run pytest tests/test_runners.py` with fakes for every shipped engine, the missing-executable record, and the timeout record with its scratch removed.
- US1-US13 each have a passing test named in a slice proof.
- Every row of R1's table constructs a valid record, and no fake reaches `CONVERGED` without its success signal (R3).
- No live process and no scratch remain after a timeout, an interrupt, an exception or a normal exit (R4).
- `uv.lock` and the dependency lists are unchanged, and `tools/licence_gate.py` exits 0.
- Parts 1 and 2 pass at their previous counts (plus R2's amended pins and R23's new tests), and part 3 runs under 30 s and 300 MB through the lane.
- `import eta_chemkit` loads none of `runners`, `logging`, `validators`, `geom`.

## Slices

<!-- BEGIN HACF GENERATED: slices -->
| id | slice | intent |
|---|---|---|
| OPR.0.5.0.1 | slices/01-records | Append the five new error codes with mission R2's pin amendments and create eta_chemkit.logging with CalculationRecord, STATUSES, R1's status-to-codes validator and R13's strict JSONL append and read. |
| OPR.0.5.0.2 | slices/02-contract | Build RunnerContract with R15's argument checks, R11's pre-flight gate, R6/R7's engine location, the isolated probe, R4's process-group kill on every exit path, R3's fail-closed classification, R10's path scrubbing and R19/R21's post-optimisation diff, proven through a test-only subclass driving fakes. |
| OPR.0.5.0.3 | slices/03-xtb | Build XtbRunner for energy, gradient, opt and hess with the argv pinned per mission R20 and a parser that needs xtb's documented positive success signal per task (R3), from xtb's documentation only, proven with fakes. |
| OPR.0.5.0.4 | slices/04-pyscf | Build the shared script-runner helper, the fixed non-importable run_pyscf.py.tmpl and PyscfRunner for energy, gradient, opt and hess, run isolated with -I, fed only through job.json, and CONVERGED only on explicit scf_converged and opt_converged flags. |
| OPR.0.5.0.5 | slices/05-mace-uma | After TJ's Q-1 answer is relayed by the lead, build MaceRunner and UmaRunner on slice 04's helper with a local model file and no download (R5), CPU and offline switches forced, eV and force units converted (R12), energy and gradient, plus opt through ASE's BFGS only under Q-1 A. |
| OPR.0.5.0.6 | slices/06-release | Release v0.5.0: lazy top-level export of the new names through a name-to-module _LAZY map (R23), __version__ 0.5.0, the README and CHANGELOG with every limit the mission names, the Living Master Plan working copy, and suite part 3 measured through the lane. |
<!-- END HACF GENERATED: slices -->

## Status

- compiled
