---
intent: 'Give ChemKit one frozen, JSONL-serialisable CalculationRecord and one RunnerContract that runs externally installed xTB, PySCF, MACE and UMA in an isolated scratch directory with a hard timeout, and reports every outcome, including a missing or failed engine, as a structured record and never as a silent fallback.'
hacf_schema: 1
hacf_type: SuperPRD
hacf_status: draft
lore_refs: [ADR-0002, ADR-0004, ADR-0005, ADR-0019, ADR-0024]
---

# SuperPRD: v0.5.0 Calculation records and the external-engine runner contract

## Intent

ChemKit gets two new packages:

- `eta_chemkit.logging`: `CalculationRecord`, a frozen Pydantic model of one engine run, with `append_jsonl(record, path)` and `read_jsonl(path)`.
- `eta_chemkit.runners`: `RunnerContract`, one shared run procedure. It checks the engine is present, runs the pre-flight check, manages the scratch directory and the wall-clock limit, classifies the outcome, and runs the topology diff after an optimisation. It has four engine runners on top: `XtbRunner`, `PyscfRunner`, `MaceRunner` and `UmaRunner`.

Every engine is a program or a Python environment the user installed. ChemKit ships no engine code, no model code and no weights, and no engine becomes a dependency. A missing engine, a failed run and a timeout all come back as a `CalculationRecord` with a status and a structured error. None of them raises, and none of them falls back to another engine.

Source of intent: `docs/handoff/v0.5.0.md` (TJ's milestone spec, read-only), the Master Handoff §2 rules 2, 3 and 5, and the Living Master Plan's "Standardized `RunnerContract` & `CalculationRecord` (Decided)".

## 1. Introduction & Goals

**Problem.**
1. Each Eta project calls engines its own way, and logs results its own way. Nothing records the same facts for every run: which binary, which version, which command, how long it took, and whether it converged.
2. A missing engine tends to surface as a traceback, or worse, as a quiet switch to another method. The Master Handoff §2 rule 5 forbids the quiet switch.
3. v0.4.0 shipped `preflight`, `diff_topology` and `graph_key` so that a run can be checked before it starts and after it ends. Nothing calls them around a run yet.

**What exists to build on** (v0.4.0, `2c07555`):
- `ChemicalAsset` (`core/asset.py`) is a `FrozenModel` (ADR-0002) that survives a JSON round trip. Checked on this branch: `ChemicalAsset.model_validate_json(a.model_dump_json()) == a` is `True`, and the same holds for `TopologyDiffResult`, including its `FrozenMap[int, int]`.
- `ErrorCode` has 47 members. `MISSING_OPTIONAL_BACKEND`, `SCF_FAILED` and `TIMEOUT` were reserved in v0.1.0 for this milestone. Four test files pin `len(ErrorCode)`: `tests/test_core_asset.py`, `tests/test_core_elements.py`, `tests/test_geom_transforms.py` and `tests/test_preflight_validator.py`.
- `validators.preflight(asset, profile, ...) -> ValidationReport` reports chemistry faults and raises only for caller faults (ADR-0024). Its profiles are `organic`, `organometallic` and `ts_guess`.
- `validators.diff_topology(before, after, ...) -> TopologyDiffResult` can raise `TOPOLOGY_SEARCH_LIMIT`.
- `validators.graph_key(asset, ...) -> "ck1:<64 hex>"`.
- `read_xyz` accepts a foreign comment line: it keeps the line in `provenance["xyz_comment"]` and defaults charge and multiplicity to 0 and 1.
- `import eta_chemkit` imports neither `geom` nor `validators`, and the public names load lazily (v0.4.0 R18). v0.5.0 keeps that property.

**Solution overview.** Two new packages, plus five new error codes registered in one place. Each engine runner is a small subclass that supplies four things: how to probe the engine, how to write the job into scratch, the argv, and how to read the result files. Everything else lives once in `RunnerContract.run`. Tests never need a real engine: they point the runners at fake executables and fake Python "environments" that the tests write into `tmp_path`.

**Audience.** The Eta projects (Eta-TSOpt and Eta-RxnCat) when they adopt ChemKit; the v0.7.0 CLI, which will expose these runners; and TJ, reading the JSONL logs.

## 2. Confidence Mandate

**Score: 8/10.** The handoff fixes the file layout, the record's fields, the six statuses and the three acceptance tests. The contract's mechanics (probe, scratch, process-group timeout, classification) are ordinary and fully testable with fake engines. Two points are missing:
- Each engine's output format can be specified only from its documentation, because the source is off limits and no engine is installed on the host. The parsers are pinned to documented markers. Until a real run is captured, those markers are the project's claim, not a measurement (Q-3, §7).
- MACE and UMA can be driven only through their documented ASE calculator interface, and the Master Handoff names ASE as excluded (Q-1).

**Questions for TJ.** Each has a recommended default. Slices 01-04 and 06 do not depend on any answer. Only slice 05 waits on Q-1, and it is droppable.

- **Q-1 (ASE in the user's MACE/UMA environment).** MACE and fairchem (UMA) document one way to compute: an ASE `Atoms` object plus their ASE calculator. An optimisation also uses an ASE optimiser. ChemKit would never install, import, bundle or depend on ASE. The script ChemKit writes is ChemKit's own MIT text; it runs in the user's external environment, which already has ASE because MACE and fairchem require it. The Master Handoff §2 rule 2 excludes ASE "in the package or dependency tree". That script is in neither, but it names `ase` at runtime.
  - **A (recommended):** allowed. The emitted script may import `ase` inside the user's external environment, for `energy`, `gradient` and `opt` (ASE's `BFGS`). The README says plainly that the MACE and UMA runners drive ASE in the user's environment.
  - **B:** `energy` and `gradient` only, still through ASE's `Atoms` and calculator, with no ASE optimiser.
  - **C:** no MACE and UMA runners in v0.5.0 (slice 05 is dropped), and the README records that the handoff's MACE/UMA clause is unmet.
- **Q-2 (a seventh status, `PREFLIGHT_FAILED`).** The handoff lists six statuses. A run whose input fails `preflight` never reaches the engine, and none of the six says so honestly: `RUNTIME_ERROR` would claim the engine failed.
  - **A (recommended):** add `PREFLIGHT_FAILED`. Runners call `preflight` before every run with the caller's profile (`preflight="organic"` by default, or `None` to skip the check and record that it was skipped). When the report fails, the engine is not started, and the record carries the report's ERROR payloads.
  - **B:** keep six statuses. The report is attached as warnings and the engine runs anyway.
- **Q-3 (a real-engine check).** No engine is installed on the host. The suite uses fakes only.
  - **A (recommended):** no real-engine check in v0.5.0. The parsers are pinned to documented output markers. The README lists each engine's output version as "documented, not yet measured".
  - **B:** TJ authorises a throwaway environment outside the repo (for example conda-forge `xtb`, an LGPL binary used only as a subprocess, and `pyscf`, Apache-2.0, licence-first). One opt-in test runs through the host lane on water (CPU, under 60 s and 300 MB), skipped by default under `CHEMKIT_REQUIRE_ENGINE_CHECK`, like `CHEMKIT_REQUIRE_RDKIT_CHECK`. Its captured output lands in `tests/candidate_outputs/` for TJ to promote (§7).

**Settled by the architect (red team may challenge).** D-1 to D-12 in §5.1.

## 3. Scope

**In scope.**
1. `CalculationRecord`, `append_jsonl`, `read_jsonl` (`src/eta_chemkit/logging/records.py`).
2. Five new `ErrorCode` members (§5.4), and the test-count pin amendments they force (§5.3).
3. `RunnerContract` (`src/eta_chemkit/runners/contract.py`): probe, pre-flight gate, scratch lifecycle, subprocess execution with a process-group kill on timeout, outcome classification, post-optimisation topology diff, record assembly.
4. `XtbRunner` (`xtb_runner.py`): `energy`, `gradient`, `opt`, `hess`; `--chrg` and `--uhf` from the asset.
5. `PyscfRunner` (`pyscf_runner.py`): a fixed script template plus a JSON job file, run with the user's Python; `energy`, `gradient`, `opt` (through geomeTRIC when present in that environment), `hess`.
6. `MaceRunner` and `UmaRunner` (`mace_runner.py`, `uma_runner.py`): as Q-1 decides. Droppable.
7. Release v0.5.0: lazy top-level exports, README, CHANGELOG, the Living Master Plan working copy, and the new suite part 3.

**Out of scope.**
- Any engine as a dependency, optional extras included (`[project.optional-dependencies]` gains nothing).
- GPU. Every runner forces CPU (D-9). A `device` argument waits for TJ.
- Downloading models or weights. ChemKit never fetches anything (D-10).
- Transition-state searches, IRC, scans driven by an engine, conformer search: not ChemKit's job (takeover plan of record, row "Relaxed TS scans").
- A job queue, a daemon, or parallel dispatch (Master Handoff §2 rule 4). One call is one blocking run.
- `SystemState`: v0.5.0 does not need it either, so it stays deferred.
- The release-0.4.0 follow-ups (a)-(e) (`missions/release-0.4.0/NOTES.md`). None of them fits this milestone. (a) (the licence gate reading bundled SBOMs) belongs with v0.9.0's licence audit. (b) and (e) are TJ's. (c) and (d) touch only v0.4.0 code. They stay where they are.
- Slice 08 of v0.4.0 (van der Waals clash) and US15: still waiting on TJ's source.

## 4. User Stories (Atomic)

| ID | User Story | Acceptance Criteria | Priority |
|---|---|---|---|
| US1 | As a caller, I want every run logged the same way. | `CalculationRecord` has the handoff's fields plus those in §5.2. It is frozen, forbids extra fields, and `CalculationRecord.model_validate_json(r.model_dump_json()) == r` for every status. | P0 |
| US2 | As a caller, I want a run log I can append to and read back. | `append_jsonl(r, p)` writes exactly one line ending in `\n`, under an advisory `fcntl.flock`, creating the file if absent. `read_jsonl(p)` returns the records in order. A malformed line raises `INVALID_RECORD` naming the 1-based line. An I/O failure raises `IO_ERROR`. | P0 |
| US3 | As a caller without xtb, I want a clear answer, not a traceback. | `XtbRunner(executable="<absent>").run(water, "energy")` returns status `MISSING_OPTIONAL_BACKEND`, with one ERROR payload of that code whose `suggested_fix` names the engine and how to point ChemKit at it. It raises nothing and starts no process except the probe (handoff acceptance 2). | P0 |
| US4 | As a caller, I want a hung engine stopped and its mess removed. | A fake engine that sleeps past `timeout_s=0.5` gives status `TIMEOUT` and a `TIMEOUT` payload. The whole process group is gone, the scratch directory no longer exists when `keep_scratch=False`, and it still exists and is named in the record when `keep_scratch=True` (handoff acceptance 3). | P0 |
| US5 | As a caller, I want failures told apart. | Fake outputs for each engine map to `CONVERGED`, `SCF_FAILED`, `MAX_STEPS` and `RUNTIME_ERROR` exactly as §5.5's table says. A non-zero exit with no recognised marker is `RUNTIME_ERROR`, never `CONVERGED`. | P0 |
| US6 | As a caller, I want to know if an optimisation changed my molecule. | After an `opt` with an output geometry, `record.topology_diff` is `diff_topology(input, output)`. A `TOPOLOGY_SEARCH_LIMIT` is caught into `errors` with `topology_diff=None`, and the status is left as the engine reported it. | P0 |
| US7 | As a caller, I want bad input stopped before the engine starts. | (Q-2 A) A 0.3 Å H–H pair with `preflight="organic"` gives `PREFLIGHT_FAILED`, no engine process, and the report's `NUCLEAR_CLASH` in `errors`. With `preflight=None`, `record.preflight_profile` is `None`. | P0 |
| US8 | As a caller, I want xtb driven correctly. | For each task, the argv is pinned exactly (§5.6). `--chrg` is `asset.charge` and `--uhf` is `multiplicity - 1`. The energy, gradient, optimised geometry and imaginary-frequency count are read from the documented files. | P0 |
| US9 | As a caller, I want PySCF runs reproducible. | The script is a fixed template, byte-identical for every job, and its sha256 is recorded. All caller values reach it only through `job.json`. A basis or functional string containing `"`, a newline or `__import__` runs no code. | P0 |
| US10 | As a caller, I want MACE and UMA through my own environment. | (Q-1) As US9, plus: CPU forced, the model given by the caller and never fetched by ChemKit, energies converted from eV with D-8's constant. | P1 |
| US11 | As a maintainer, I want the suite to need no engine. | `tests/test_records.py`, `tests/test_runner_contract.py` and `tests/test_runners.py` pass with no engine installed. They form suite part 3, under 30 s wall and 300 MB through the lane. | P0 |
| US12 | As a user, I want v0.5.0 documented. | `__version__ == "0.5.0"`. `import eta_chemkit` does not import `runners` or `logging` (lazy, like R18). README and CHANGELOG state each runner's tasks, the fake-only test status (Q-3), and Q-1's outcome. | P0 |

## 5. Technical Specifications

### 5.1 Architect's decisions (D-n)

- **D-1 Package path.** The handoff's `eta_chemkit/logging/` is kept. Modules inside `eta_chemkit` use absolute imports only, so `import logging` still resolves to the standard library. A test pins that `eta_chemkit.logging` and the stdlib `logging` are different modules after both are imported.
- **D-2 Raise only for caller faults (as ADR-0024).** `run()` raises `ChemKitError(INVALID_RUNNER_INPUT)` for a bad argument: an unknown task, a negative timeout, `threads < 1`, a non-`ChemicalAsset` input, or an engine that cannot represent the request (D-11). Every engine-side outcome is a record.
- **D-3 `run_id`.** The caller may pass it (a non-empty string of `[A-Za-z0-9._-]`, at most 64 characters). Otherwise it is `uuid.uuid4().hex`. This is the only non-deterministic identity in ChemKit; it is an identifier, not a computed result.
- **D-4 Working directory and relative paths.** The process runs with `cwd=<scratch>`, and every file it is given is named relative to it. So `command` holds no scratch path and no home path. `executable_path` is the resolved absolute path, recorded verbatim as provenance. It appears only in records the user writes, never in a tracked default.
- **D-5 No shell.** `subprocess.Popen(argv, shell=False, start_new_session=True, stdin=DEVNULL, stdout=<scratch>/stdout.txt, stderr=<scratch>/stderr.txt)`. On timeout: `os.killpg(pgid, SIGTERM)`, a 2 s grace, then `SIGKILL`, then `wait()`. POSIX only, which covers Linux and macOS.
- **D-6 Scratch.** `tempfile.mkdtemp(prefix="chemkit-<engine>-", dir=scratch_root)`, where `scratch_root` defaults to `None` (the system temp directory; no home path in any default). It is removed in a `finally`, on every path, including a caller interrupt, unless `keep_scratch=True`. A removal failure adds a WARNING payload (`IO_ERROR`); it never changes the status.
- **D-7 Tails.** `stdout_tail` and `stderr_tail` keep the last 4,000 characters of each stream, decoded as UTF-8 with `errors="replace"`, so a record stays small and the streams survive scratch removal.
- **D-8 Units.** `energy_hartree` is in hartree. `max_grad` is the largest per-atom gradient norm, in hartree/bohr, over the final geometry's gradient, and `None` when the task produced no per-atom gradient. eV is converted with CODATA 2022, 1 hartree = 27.211386245981 eV, and Å with 1 bohr = 0.529177210544 Å (CODATA 2022). Both constants live once, in `runners/_units.py`, with their citation.
- **D-9 CPU only.** Every child gets `CUDA_VISIBLE_DEVICES=""`. The Python-script runners also pass `device="cpu"` to the engine explicitly. `threads` (default 1) sets `OMP_NUM_THREADS`, `MKL_NUM_THREADS` and `OPENBLAS_NUM_THREADS`. The rest of the environment is inherited.
- **D-10 Models and weights.** MACE and UMA need a caller-given `model`, with no default, passed verbatim to the engine's documented loader. ChemKit downloads nothing. What the engine does with that name in the user's environment is the user's concern, and the README says so.
- **D-11 Representability.** A runner raises `INVALID_RUNNER_INPUT` for a request its engine cannot express, instead of running something else. For example, a task the engine does not support, or a MACE model with `charge != 0` or `multiplicity != 1` (MACE foundation models take neither). UMA takes charge and spin through its documented `omol` task; PySCF and xtb take both.
- **D-12 Engine locations.** Each runner takes an explicit location: `executable=` for xtb (default `"xtb"`, looked up on `PATH` with `shutil.which`), and `python=` for the three Python engines (no default). If that argument is absent, the runner reads an environment variable: `ETA_CHEMKIT_XTB`, `ETA_CHEMKIT_PYSCF_PYTHON`, `ETA_CHEMKIT_MACE_PYTHON` or `ETA_CHEMKIT_UMA_PYTHON`. If neither gives a usable location, the result is `MISSING_OPTIONAL_BACKEND`, and its hint names both ways to set one. The runners never fall back to `sys.executable`.

### 5.2 `CalculationRecord` (`logging/records.py`)

A `FrozenModel` (ADR-0002). It has the handoff's fields, in the handoff's order, then the added ones.

| Field | Type | Rule |
|---|---|---|
| `run_id` | `str` | D-3 |
| `engine` | `Literal["xtb", "pyscf", "mace", "uma"]` | the test-only fake engine registers no name; tests use `"xtb"` with a fake executable |
| `engine_version` | `str \| None` | from the probe; `None` with a WARNING payload if unreadable |
| `executable_path` | `str \| None` | resolved path; `None` only for `MISSING_OPTIONAL_BACKEND` |
| `command` | `tuple[str, ...]` | the argv run, with the executable as `argv[0]` exactly as resolved; `()` if nothing ran |
| `wall_time_s` | `float` | `>= 0`, `time.perf_counter` around the engine process only |
| `status` | `Literal[...]` | `CONVERGED`, `SCF_FAILED`, `MAX_STEPS`, `TIMEOUT`, `MISSING_OPTIONAL_BACKEND`, `RUNTIME_ERROR`, and `PREFLIGHT_FAILED` if Q-2 A |
| `energy_hartree` | `float \| None` | finite |
| `max_grad` | `float \| None` | D-8, finite, `>= 0` |
| `n_imag_freqs` | `int \| None` | `>= 0`; set for `hess` only |
| `input_asset` | `ChemicalAsset` | the asset as given |
| `output_asset` | `ChemicalAsset \| None` | `opt` only; input's charge, multiplicity and bonds-free (bonds are not carried across a geometry change) |
| `topology_diff` | `TopologyDiffResult \| None` | US6 |
| `errors` | `tuple[ErrorPayload, ...]` | any severity; ERRORs first, then WARNING, then INFO, each in the order raised |
| `record_schema` | `Literal["ck-record/1"]` | added; the JSONL contract's version, frozen at v1.0.0 |
| `task` | `Literal["energy", "gradient", "opt", "hess"]` | added |
| `settings` | `FrozenMap[str, str \| int \| float \| bool]` | added; method, basis, functional, model, max steps, thresholds: the engine inputs the caller chose, after defaults |
| `started_at` | `str` | added; UTC ISO-8601 with `Z`, second precision |
| `exit_code` | `int \| None` | added; a negative value is a signal, as `Popen.returncode` reports it |
| `stdout_tail`, `stderr_tail` | `str` | added; D-7 |
| `scratch_dir` | `str \| None` | added; set only when `keep_scratch=True` |
| `script_sha256` | `str \| None` | added; the Python-script runners |
| `preflight_profile` | `str \| None` | added; Q-2 |
| `chemkit_version` | `str` | added; `eta_chemkit.__version__` |

**Invariants** (a model validator; a violation is `ValueError`, as the v0.4.0 result models do):
- `CONVERGED` requires `energy_hartree` and no ERROR payload.
- Every other status requires at least one ERROR payload whose code is the status's code (§5.5).
- `opt` + `CONVERGED` requires `output_asset`, with the same symbols in the same order as `input_asset`.
- `topology_diff` is set only if `output_asset` is.
- `n_imag_freqs` is set only for `hess`.

**Import rule.** `logging/records.py` imports `core` and `validators.topology_diff` (for the type only), never `runners`. It needs `validators` for the field type, so importing `eta_chemkit.logging` loads `validators`, and through it `geom`. This is accepted and stated: the lazy rule is about `import eta_chemkit` itself.

### 5.3 Test-count pins

The five new codes (§5.4) change `len(ErrorCode)` from 47 to 52. The four files in §1 pin it. Slice 01 may change exactly those assertions: 47 → 52, and the v0.4.0 run stays contiguous. This is the same kind of coupling the release-0.4.0 lead ruling of 01-01 04:08Z allowed. The resolver confirms it with the lead. Any other change to an existing test is a stop.

### 5.4 New error codes (appended in this order, after `TOPOLOGY_SEARCH_LIMIT`)

`MAX_STEPS`, `RUNTIME_ERROR`, `ENGINE_OUTPUT_UNPARSEABLE`, `INVALID_RUNNER_INPUT`, `INVALID_RECORD`. The reserved `MISSING_OPTIONAL_BACKEND`, `SCF_FAILED` and `TIMEOUT` are used as they stand. `PREFLIGHT_FAILED` is a status, not a code: the record carries preflight's own payloads.

### 5.5 Classification (`RunnerContract.run`, in this order; the first match wins)

| # | Condition | Status | ERROR payload code |
|---|---|---|---|
| 1 | Caller fault (D-2) | raises | `INVALID_RUNNER_INPUT` |
| 2 | Location unresolved, not executable, or probe exit ≠ 0 / probe timeout 30 s | `MISSING_OPTIONAL_BACKEND` | same, with `suggested_fix` |
| 3 | (Q-2 A) `preflight` report not passed | `PREFLIGHT_FAILED` | preflight's ERRORs, verbatim |
| 4 | Wall clock exceeded `timeout_s` | `TIMEOUT` | `TIMEOUT`, `measured_value=timeout_s` |
| 5 | Engine parser finds the engine's documented SCF-failure marker | `SCF_FAILED` | `SCF_FAILED` |
| 6 | Parser finds the documented step-limit marker | `MAX_STEPS` | `MAX_STEPS` |
| 7 | Exit code ≠ 0 (including a signal) | `RUNTIME_ERROR` | `RUNTIME_ERROR`, with `exit_code` |
| 8 | Exit 0 but a required value is missing or malformed | `RUNTIME_ERROR` | `ENGINE_OUTPUT_UNPARSEABLE`, naming the file and the value |
| 9 | Otherwise | `CONVERGED` | — |

Rows 5 and 6 are checked before row 7, because engines exit non-zero on those failures too. A Python-script runner's template catches every exception, writes `{"error": {"type": ..., "message": ...}}` into `result.json`, and exits 2. An `ImportError` of the engine module at run time is row 2 (the probe raced the environment), not row 7.

### 5.6 Engine runners

All runners share `RunnerContract(timeout_s: float = 3600.0, keep_scratch: bool = False, scratch_root: str | None = None, threads: int = 1, preflight: str | None = "organic")`. Each engine adds its own arguments. The slice pins every argv and every parsed marker from the engine's **documentation only**, never its source, and cites the page and version it read in its proof.

- **xtb.** The input is `input.xyz`, written with `write_xyz`. argv: `[exe, "input.xyz", "--gfn", str(gfn), "--chrg", str(q), "--uhf", str(mult-1), <task flag>]`, where the task flag is `--sp` for `energy`, `--grad` for `gradient`, `--opt <level>` for `opt` and `--hess` for `hess`. `gfn` is in `{0, 1, 2}` (default 2), and `level` defaults to `normal`. The probe is `xtb --version`. The runner reads: the total energy from stdout; `xtbopt.xyz` for `opt` (through `read_xyz`, with the charge and multiplicity then replaced by the input's); the `gradient` file for `gradient`; and `vibspectrum` for `hess`'s imaginary-mode count. `MAX_STEPS` and `SCF_FAILED` come from the documented failure lines.
- **PySCF.** The runner writes `job.json` (the atoms in Å, charge, `spin = multiplicity - 1`, basis, method `"HF"` or `"DFT"`, xc, task, `max_steps`) and `run_pyscf.py` (a fixed template shipped as package data under `runners/_scripts/`; US9). argv: `[python, "run_pyscf.py"]`. The probe is `[python, "-I", "-c", <fixed text>]`, which imports nothing but `importlib.util` and `importlib.metadata`: it checks `find_spec("pyscf")` and prints the version. `opt` uses `pyscf.geomopt.geometric_solver`. If geomeTRIC is absent from that environment, the result is `MISSING_OPTIONAL_BACKEND` (its licence is checked licence-first in the slice, before any of its docs are relied on). `hess` uses PySCF's documented harmonic analysis. The result comes back in `result.json`.
- **MACE / UMA** (Q-1). Same shape as PySCF: `run_mace.py` and `run_uma.py` templates, plus `job.json`, `result.json` and the probe. Tasks as Q-1 decides. UMA's `task_name` defaults to `"omol"`, and the `model` has no default (D-10).

### 5.7 Public surface

`eta_chemkit.logging`: `CalculationRecord`, `append_jsonl`, `read_jsonl`, `STATUSES`. `eta_chemkit.runners`: `RunnerContract`, `XtbRunner`, `PyscfRunner`, `MaceRunner`, `UmaRunner`, `TASKS`. The top level adds these names lazily (the R18 pattern): `CalculationRecord`, `append_jsonl`, `read_jsonl`, `XtbRunner`, `PyscfRunner`, `MaceRunner`, `UmaRunner`. `tests/test_lazy_exports.py` is extended with them, which is a new assertion, not a changed one.

### 5.8 Blast radius

`python3 .agents/scripts/hyper_ledger.py impact --nodes errors,eta_chemkit,validators` flags alignment, asset, core, elements, errors, eta_chemkit, geom, graph, io_xyz, mapping, permutations, ring_scan, transforms, validators and zmatrix. That is the whole graph, because `errors` is imported everywhere. The real changes to existing code are: five appended enum members (`core/errors.py`), the lazy-name set (`__init__.py`), and the four test pins. `validators` is read, never changed. New ledger nodes: `logging` (Module) and `runners` (Module), with an Atomic per runner, all written by `hyper_ledger.py` at audit.

### 5.9 Slices (the resolver compiles them)

1. **01-records:** the error codes, the pins, `CalculationRecord`, JSONL I/O, `tests/test_records.py`.
2. **02-contract:** `RunnerContract`, classification, scratch, the timeout, the preflight gate and the diff hook, tested through a test-only subclass driving fake executables (`tests/test_runner_contract.py`). Depends on 01.
3. **03-xtb.** Depends on 02.
4. **04-pyscf.** Depends on 02.
5. **05-mace-uma:** droppable, waits on Q-1. Depends on 04 (it shares the script-runner helper).
6. **06-release:** exports, README, CHANGELOG, the Living Master Plan working copy, suite part 3, `__version__`. Depends on 01-04, and on 05 if it ships.

### 5.10 Tests and timing

- **Fakes only.** Tests write fake engines into `tmp_path`: a `#!<sys.executable>` script per case for xtb, and for the Python engines a fake "environment" whose interpreter is a small wrapper script. The wrapper answers the probe and writes a canned `result.json`. No fake imports a real engine. The fakes print only markers the project wrote to match the documentation, not captured engine output.
- **Suite part 3** (new): `tests/test_records.py`, `tests/test_runner_contract.py`, `tests/test_runners.py`. Parts 1 and 2 are unchanged except for the four pin assertions. The timeout tests use `timeout_s` of 0.5 s or less, so part 3's target is under 30 s wall and 300 MB, measured through the lane in each slice's proof.
- The handoff's `uv run pytest tests/test_runners.py` passes on its own, for all four engines (or three, if slice 05 is dropped, with the README saying so).

### 5.11 Dependencies

None added, to the runtime, to `dev`, or to any extra. `uv.lock` is unchanged. The stdlib modules used are `subprocess`, `tempfile`, `shutil`, `signal`, `fcntl`, `json`, `uuid`, `hashlib`, `importlib.resources` and `time`. `fcntl` exists on Linux and macOS; Windows is out of scope (Master Handoff §2 rule 4). The licence gate (ADR-0004) still passes unchanged. geomeTRIC, pyscf, mace-torch and fairchem-core get a licence-first read in their slice, of the licence field and LICENSE only. That read is needed even though none becomes a dependency, because the templates name them.

## 6. Negative Constraints

- **DO NOT** add any engine, ASE, or an engine's dependency to `pyproject.toml` or `uv.lock`, not even as an optional extra.
- **DO NOT** read, copy or derive from the source, model code or weights of xTB, PySCF, MACE, fairchem/UMA, geomeTRIC or ASE. Use documentation only, cited in the proof. xTB is LGPL-3.0: it is run only as an external binary.
- **DO NOT** fall back: no second engine, no `sys.executable` default, no default model, no retry with other settings.
- **DO NOT** use `shell=True`, or interpolate any caller value into a script's text.
- **DO NOT** use a GPU, or pass any `device` other than `"cpu"`.
- **DO NOT** download anything, at build time, test time or run time.
- **DO NOT** run a real engine in the default suite. Any real run goes through the host lane (CPU, under 60 s and 300 MB) and needs Q-3 B.
- **DO NOT** put home paths, hostnames or machine-specific defaults in tracked files, defaults, fixtures or the README.
- **DO NOT** change `validators`, `geom` or existing tests beyond §5.3 and the new lazy-export assertions.
- **DO NOT** read `Eta_Scripts`, OIN-SMILES, Eta-TSOpt heldout data, `benchmarks/sets/**`, or Transition1x-derived data. Eta-RxnCat and Eta-TSOpt may be read (read-only, with attribution) for how they call xtb today, but none of their engine-output captures may be copied into fixtures.

## 7. Risks & Mitigation

| Risk | Mitigation |
|---|---|
| Documented output markers differ from a real engine version's output (the core 2/10). | Parsers fail closed: a missing marker is `ENGINE_OUTPUT_UNPARSEABLE` (row 8), never a guessed value. The README lists each engine's marker version as "documented, not measured". Q-3 B turns it into a measurement; its captured output is **Novel** and goes to `tests/candidate_outputs/OPR.0.5.0.*/` for TJ to promote, never to `tests/fixtures/` by a seat. |
| Grandchild processes survive a timeout. | D-5: a new session and a `killpg`. A test's fake forks a sleeping grandchild and asserts its PID is gone after the record returns. |
| Code injection through basis, functional or model names. | US9: fixed templates plus `job.json`; a hostile-string test. |
| Records leak local paths if a user commits a log. | D-4 keeps scratch and home paths out of `command`. `executable_path` is verbatim by design (provenance). The README warns that records are local logs. |
| `eta_chemkit.logging` is confused with the stdlib. | D-1's test, and absolute imports everywhere. |
| Suite time grows. | A separate part 3; timeouts of 0.5 s or less; fakes start with `-I -S` where possible. |
| Q-1 C or a late "no". | Slice 05 is droppable; nothing depends on it. |
| A large input makes each JSONL line large. | Accepted: one record is one line. The README says the log embeds both assets. |

## 8. Success Metrics

- The handoff's three acceptance checks pass: `uv run pytest tests/test_runners.py` with fakes for every shipped engine, the missing-executable record, and the timeout record with its scratch removed.
- US1-US12 each have a passing test named in a slice proof.
- `uv.lock` and the dependency lists are unchanged, and `tools/licence_gate.py` exits 0.
- Suite parts 1 and 2 pass at their previous counts (plus the amended pins), and part 3 is under 30 s and 300 MB through the lane.
- `import eta_chemkit` loads neither `runners`, `logging`, `validators` nor `geom`.
