# RedTeam_Report: v0.5.0 Calculation records and the external-engine runner contract

- **Input:** `spec/active/Draft_PRD.md` at `921d12b` (branch `feature/v0.5.0-runners`).
- **Context read:** `AGENTS.md`, `docs/handoff/v0.5.0.md`, `spec/compiled/architecture.yml` (read-only), the lore list, and the shipped code at `2c07555` (`src/eta_chemkit/core/errors.py`, `validators/preflight.py`, `validators/topology_diff.py`, `core/io_xyz.py`, `__init__.py`, `pyproject.toml`, `tests/test_lazy_exports.py`, the four `len(ErrorCode)` pins).
- **Not read:** `spec/archive/`, `tests/candidate_outputs/`, and any engine's source, model code or weights. Claims below about xTB, PySCF, MACE and fairchem behaviour come from their public documentation as this seat recalls it. They are **not verified this session**, and each one is marked *(doc, to verify)*. The slice that relies on one must cite the page it read.
- **Lore (R23):** all 29 nodes (ADR-0001 to ADR-0029, STORY-0001, STORY-0002) are `PROPOSED` with `origin: agent`. None binds, so no finding proposes a supersede. Draft `lore_refs` ADR-0002, ADR-0004, ADR-0019 and ADR-0024 are cited where the draft relies on them.
- **Ledger:** `hyper_ledger.py impact --nodes errors,eta_chemkit,validators` gives the 15-node blast radius that §5.8 states (checked, identical). Ledger nodes cited: `errors`, `eta_chemkit`, `validators`, `io_xyz`, `asset`.
- **Code graph:** `hyper_codegraph.py search` returned `status: stale_index` (no index recorded). The blast radius comes from the ledger plus direct reads. No `subprocess` use exists in `src/` today, so every subprocess rule here is new code.

## Findings index

| Id | Sev | Section | One line |
|---|---|---|---|
| RT-01 | High | §5.2 / §5.5 / US6 | The record invariant rejects three records the contract must build. |
| RT-02 | High | §5.3 | "47 → 52, count edits only" is false: `test_core_asset.py` pins the full code list. |
| RT-03 | High | §5.5 / Q-3 | Row 9 makes `CONVERGED` the default, so the classification fails open, not closed. |
| RT-04 | High | D-5 / D-6 | On interrupt, exception or normal exit the process group is never killed, and the engine outlives the call. |
| RT-05 | High, **needs TJ** | D-10 vs §3 / §6 | A model *name* makes the engine download weights, which the no-download rule forbids. |
| RT-06 | Med | D-12 | The default `executable="xtb"` means `ETA_CHEMKIT_XTB` is never read. |
| RT-07 | Med | D-4 / D-12 | A relative executable is re-resolved against `cwd=<scratch>`. |
| RT-08 | Med | D-6 / D-9 | Engine temp files and caches escape scratch; the probe's cwd is unspecified. |
| RT-09 | Med | §5.6 PySCF | The script run isn't isolated (`-I`), unlike the probe; where geomeTRIC is detected is ambiguous. |
| RT-10 | Med | D-4 / §7 | Records leak paths through tails, messages, `scratch_dir` and provenance, not just `command`. |
| RT-11 | Med | Q-2 / US7 | The `preflight` argument can't express `ts_guess`; it raises the wrong code; warnings and order are unspecified. |
| RT-12 | Med | D-8 / §5.6 | `n_imag_freqs` has no threshold; `max_grad` per task is undefined; the force→gradient sign and units are unspecified. |
| RT-13 | Med | US2 | One torn line makes the whole log unreadable; no durability rule; `record_schema` forward compatibility. |
| RT-14 | Med | D-5 / D-7 | Unbounded stdout/stderr files, tails read without a seek, and no memory NFR. |
| RT-15 | Med | §5.10 / §7 | The grandchild-gone test can flake (zombie, PID reuse); `#!… -I -S` breaks on Linux. |
| RT-16 | Med | §5.10 | The shipped definition of part 2 ("every other test file") absorbs the part-3 files. |
| RT-17 | Low | §5.2 / §5.6 | `MAX_STEPS` opt records: output geometry and diff unspecified; stale provenance after the charge swap. |
| RT-18 | Low | D-2 / §5.6 | Caller-fault gaps: non-finite or zero timeout, bool-as-int, opt level, RHF/UHF/ROHF; engine-side defaults are not pinned. |
| RT-19 | Low | §5.6 | Templates as importable `.py` modules inside the package. |
| RT-20 | Low | Q-3 B / §7 | Real captures must come from a project generator, not a seat, and must pass the privacy gate. |
| RT-21 | Low | US6 | The topology diff is outside `timeout_s`, and it ignores explicit input bonds. |

**Counts:** High 5, Medium 11, Low 5. **Needs TJ:** RT-05 (with Q-1).

## The lead's standing decisions

- **Q-2 A (`PREFLIGHT_FAILED`): agree**, but only with RT-01's invariant fix and RT-11's fixes. As drafted, a `PREFLIGHT_FAILED` record cannot be constructed.
- **Q-3 A (fakes only; parsers fail closed): agree in principle; the draft does not deliver "fail closed".** Row 9 classifies by the *absence* of failure markers (RT-03). With fakes only, a renamed or missing failure line in a real engine version becomes a silent `CONVERGED`. Q-3 A is safe only if every engine and task needs a *positive* success signal.
- **§5.3 confirmed as 47 → 52, count edits only: wrong.** The evidence is in RT-02: `tests/test_core_asset.py:197-199` also asserts `sorted(values) == _EXPECTED_CODES` and `ERROR_CODES == frozenset(_EXPECTED_CODES)`. Count edits alone leave those two assertions failing, and §5.3 makes any other edit "a stop". The ruling must allow appending five names to `_EXPECTED_CODES`.
- **Q-1 (ASE): TJ's.** No objection to the draft's framing. RT-05 is a second TJ question that Q-1 does not cover: A and B both still download.

---

### Intent and §1 (Introduction & Goals) Analysis

* **Clarifying Questions:**
  - The handoff says `subprocess.run` with explicit timeouts, and the draft uses `Popen` with `killpg` (D-5). This seat agrees: `run`'s timeout kills only the direct child. Is the deviation recorded as a decision, so the auditor doesn't read it as drift from the handoff?
  - Is "none of them raises" (§Intent) meant to cover `KeyboardInterrupt`? D-6 implies the interrupt propagates (correctly), so "never raises" should read "never raises for an engine-side outcome".
* **What-If Scenarios:**
  - Eta-RxnCat adopts the runners for organometallic xtb jobs and keeps the default `preflight="organic"`. Each metal gives a `METAL_IN_ORGANIC_PROFILE` WARNING (`preflight.py:346-356`, severity WARNING), so it does not block. Whether the WARNING is copied into `errors` is unspecified (RT-11).
* **Points for Improvement:**
  - Rewrite the "none raises" sentence precisely: caller faults raise (D-2), interrupts propagate after cleanup (RT-04), and everything else is a record.

### §2 Confidence Mandate and Questions Analysis

* **Clarifying Questions:**
  - Q-1 A/B: does TJ's answer also cover the engine downloading model weights at run time (RT-05)? The question as written asks only about `import ase`.
  - Q-3 B: who writes `tests/candidate_outputs/OPR.0.5.0.*/`: a tracked generator under `tools/` (as `tools/build_scan_fixtures.py` does for scans) or a seat by hand? Culture requires the former (RT-20).
* **What-If Scenarios:**
  - Under Q-3 A, xTB 6.8 renames its SCF-failure line. Row 5 never matches; the exit code is 0 (or non-zero). With exit 0 and an energy present, row 9 says `CONVERGED` on a non-converged run (RT-03).
* **Points for Improvement:**
  - Lower the stated confidence on the parsers until RT-03 lands. "Fail closed" is the load-bearing claim behind 8/10.

### §3 Scope Analysis

* **Clarifying Questions:**
  - Follow-up (a) (the licence gate reading bundled SBOMs) is deferred to v0.9.0. The lead's brief asks for "bundled SBOMs checked too". v0.5.0 adds no package, so there's nothing new to check; this seat agrees with the deferral. Does the slice proof need to say so explicitly, so the auditor doesn't flag it?
* **What-If Scenarios:**
  - A user points `python=` at a UMA environment. The slice's licence-first read covers `fairchem-core` (code). The UMA *checkpoint* has its own licence (the FAIR Chemistry licence, *doc, to verify*), which is not on the safe list. ChemKit ships none of it, so no rule is broken, but the README must not read as an endorsement.
* **Points for Improvement:**
  - In slice 05's licence record, note the model licence separately from the package licence, and keep the model name out of tests and fixtures (the fakes need no real name).

### §4 User Stories Analysis

* **Clarifying Questions:**
  - US3 says "starts no process except the probe". With `executable="<absent>"`, `shutil.which` fails and no probe runs. Is the acceptance "no process at all" in that case?
  - US7 says "no engine process", but row 2 (the probe) comes before row 3 (preflight). Does the probe count as an engine process? (RT-11)
  - US6: what severity does the caught `TOPOLOGY_SEARCH_LIMIT` carry? As ERROR, it breaks the `CONVERGED` invariant (RT-01).
  - US9 says "byte-identical for every job". Across ChemKit versions too, or only within one? `script_sha256` is what makes that auditable; say which.
* **What-If Scenarios:**
  - US4's fake ignores SIGTERM. The run takes timeout + 2 s grace. With several such tests the 30 s budget still holds, but only if each test stays at or under 0.5 s plus grace.
* **Points for Improvement:**
  - Add a story, or an acceptance line to US4: "an interrupt or an exception during the run leaves no live process in the group and no scratch directory" (RT-04).
  - Add to US5: "a fake that prints no success evidence and exits 0 is `RUNTIME_ERROR`/`ENGINE_OUTPUT_UNPARSEABLE`, never `CONVERGED`" (RT-03).

### §5.1 Architect's decisions (D-1 to D-12) Analysis

* **Clarifying Questions:**
  - D-12: with `executable: str = "xtb"`, when is the argument ever "absent"? What is the precedence: argument, then environment variable, then `PATH`? (RT-06)
  - D-5: is the process group killed on *every* exit path, or only on timeout? What happens on `KeyboardInterrupt` while `wait()` blocks? (RT-04)
  - D-6: is the probe run in scratch, or in the caller's cwd? Does the probe's time count against `timeout_s`? (RT-08)
  - D-9: are `TMPDIR` (and `PYSCF_TMPDIR`) pointed at scratch, or inherited? (RT-08)
  - D-10: is `model` a path to a local checkpoint, or any string the loader accepts? (RT-05)
* **What-If Scenarios:**
  - **RT-04:** a caller presses Ctrl-C during a 40-minute PySCF run. `start_new_session=True` means the terminal's SIGINT reaches Python, not the engine. The `finally` runs `rmtree` while PySCF is still writing there. The engine keeps running on the host, outside the host's heavy-job lane, with its cwd deleted. The same happens for any exception raised between `Popen` and `wait()` (for example a `MemoryError`), and on a *normal* exit when the engine left a daemonised grandchild.
  - **RT-07:** `XtbRunner(executable="./bin/xtb")`. `shutil.which("./bin/xtb")` resolves against the caller's cwd and succeeds. Then `Popen(["./bin/xtb", ...], cwd=scratch)` resolves the relative path against *scratch* (POSIX; Python's `subprocess` docs warn about this), and the run fails with `FileNotFoundError`, or runs a file the job dropped into scratch. A `PATH` with an empty entry (`::`) also makes `which` search the current directory.
  - **RT-06:** a user sets `ETA_CHEMKIT_XTB=/opt/xtb/bin/xtb` and a different `xtb` is on `PATH`. Because of the default, the environment variable is skipped and the `PATH` binary runs, with nothing in the record to say which rule won.
  - **RT-05:** `MaceRunner(model="medium")`. MACE's documented `mace_mp(model="medium")` downloads the checkpoint into a user cache on first use, and fairchem's documented `get_predict_unit("uma-s-1…")` fetches from Hugging Face (gated, using the inherited `HF_TOKEN`) *(doc, to verify)*. ChemKit wrote and started the script that triggers the download. §3 says "ChemKit never fetches anything", and §6 says "DO NOT download anything, at … run time". D-10 ("what the engine does with that name … is the user's concern") contradicts both.
* **Points for Improvement:**
  - **RT-04:** in the `finally`, before any `rmtree`: if the leader is still alive, `killpg(SIGTERM)`, grace, `killpg(SIGKILL)`, `wait()`. Also send `killpg` after a normal exit, ignoring `ProcessLookupError`. Then re-raise the interrupt. Test it with a fake that the test interrupts (a thread that sends the signal, or an exception injected into `wait`).
  - **RT-06:** make the default `executable: str | None = None`, with this order: argument, then `ETA_CHEMKIT_XTB`, then `shutil.which("xtb")`. Record which rule resolved it (for example `settings["location_source"]`).
  - **RT-07:** store `os.path.abspath(shutil.which(x))` before the `Popen`, reject an empty `PATH` entry (or resolve with `PATH` stripped of empty entries), and test a relative `executable=`.
  - **RT-05 (needs TJ):** options are (A) `model` must be an existing local file path, checked before the start (`INVALID_RUNNER_INPUT` if absent), plus `HF_HUB_OFFLINE=1` and the engines' documented offline switches set in the child's environment; or (B) TJ accepts engine-side downloads and §3/§6 are reworded. This seat recommends A: it is what "ChemKit downloads nothing" promises, and it makes `model` reproducible provenance.

### §5.2 `CalculationRecord` Analysis

* **Clarifying Questions:**
  - Invariant 2 ("every other status requires at least one ERROR payload whose code is the status's code"): which code is `PREFLIGHT_FAILED`'s? §5.4 says it has none. (RT-01)
  - §5.5 row 8 gives status `RUNTIME_ERROR` with code `ENGINE_OUTPUT_UNPARSEABLE`. Under invariant 2, that record needs a `RUNTIME_ERROR` payload as well. Is that intended, or is the invariant a status→allowed-codes table? (RT-01)
  - Does `CONVERGED` with a WARNING (scratch-removal `IO_ERROR`, preflight warnings, the probe's unreadable version) stay valid? As written, yes. Is a caught `TOPOLOGY_SEARCH_LIMIT` a WARNING? (RT-01)
  - `record_schema: Literal["ck-record/1"]` with `extra="forbid"` (ADR-0002): when v0.6.0 adds a field, does a v0.5.0 reader fail every new line with `INVALID_RECORD`? Is that the intended contract? (RT-13)
  - `output_asset` for an `opt` that ends `MAX_STEPS`: is the last geometry kept? And `topology_diff`? (RT-17)
* **What-If Scenarios:**
  - **RT-01:** slice 02 writes the classification exactly as §5.5 says, then builds a `PREFLIGHT_FAILED` record with preflight's `NUCLEAR_CLASH` payload. The model validator raises `ValueError`, and the contract crashes on the very path US7 tests. The same happens for every row-8 record, and for every `opt` whose diff hits the search limit if that payload is an ERROR.
  - `settings` is a `FrozenMap[str, str | int | float | bool]`: a threshold of `1` (int) versus `1.0` (float) round-trips to different types under Pydantic's smart union. US1's round trip holds, but two runs with "the same" settings compare unequal.
* **Points for Improvement:**
  - **RT-01:** replace invariant 2 with an explicit table: `TIMEOUT`→{`TIMEOUT`}; `MISSING_OPTIONAL_BACKEND`→{`MISSING_OPTIONAL_BACKEND`}; `SCF_FAILED`→{`SCF_FAILED`}; `MAX_STEPS`→{`MAX_STEPS`}; `RUNTIME_ERROR`→{`RUNTIME_ERROR`, `ENGINE_OUTPUT_UNPARSEABLE`}; `PREFLIGHT_FAILED`→"at least one ERROR payload, any preflight code". Fix the `TOPOLOGY_SEARCH_LIMIT` severity as WARNING in US6. Test every row of §5.5 through the real validator.
  - Normalise `settings` values at construction (floats for thresholds) and pin the types per key in the runner.

### §5.3 / §5.4 Test-count pins and new error codes Analysis

* **Clarifying Questions:**
  - Does "the v0.4.0 run stays contiguous" mean `test_geom_transforms.py:1569`'s `names[22:28]` slice, which stays valid because the new codes are appended? This seat agrees it is untouched.
* **What-If Scenarios:**
  - **RT-02 (evidence):** `tests/test_core_asset.py:196-199`:
    ```
    assert len(ErrorCode) == 47
    assert sorted(m.value for m in ErrorCode) == _EXPECTED_CODES
    assert ERROR_CODES == frozenset(_EXPECTED_CODES)
    ```
    After the five appends, the second and third assertions fail even with `47 → 52` edited. §5.3 declares "any other change to an existing test is a stop", so slice 01 stops at its first test run. The other three pins (`test_preflight_validator.py:70`, `test_core_elements.py:217`, `test_geom_transforms.py:1579`) are plain counts and need only 47 → 52.
* **Points for Improvement:**
  - Amend §5.3: slice 01 may edit the four `len(ErrorCode) == 47` assertions to 52, **and** append the five new names to `_EXPECTED_CODES` in `tests/test_core_asset.py`. Nothing else changes. The lead's ruling needs the same amendment.

### §5.5 Classification Analysis

* **Clarifying Questions:**
  - Row 9 is "otherwise → `CONVERGED`". What *positive* evidence does each engine and task need? (RT-03)
  - Rows 5 and 6: does a marker count anywhere in stdout, or only in the final state? xtb prints per-step SCF warnings inside an optimisation that later converges *(doc, to verify)*. (RT-03)
  - PySCF does not raise on SCF non-convergence; `mf.converged` is `False` and the energy is still returned *(doc, to verify)*. Is the template required to write `scf_converged` / `opt_converged` into `result.json`, and is row 5 matched on that flag? The draft says the template "catches every exception", but non-convergence isn't an exception.
  - geomeTRIC's step limit: an exception in some versions, a returned flag in others *(doc, to verify)*. How does an `{"error": {"type": ...}}` become `MAX_STEPS` and not `RUNTIME_ERROR`? Is there a fixed type→status table?
  - Row 2's "an `ImportError` … at run time is row 2": does that cover a `ModuleNotFoundError` for `geometric` during `opt` (RT-09), and an `ImportError` from a broken shared library inside the engine?
* **What-If Scenarios:**
  - **RT-03:** a PySCF DFT energy on a hard open-shell case stops at `max_cycle` without converging; the script writes the energy and exits 0. No failure marker exists, so row 9 records `CONVERGED` with a wrong energy. That is exactly the "silent" outcome the Master Handoff §2 rule 5 forbids in spirit.
  - xtb `opt`: a transient SCF warning at step 3, then convergence at step 40. Row 5 matches first, and a good result is labelled `SCF_FAILED`.
* **Points for Improvement:**
  - **RT-03:** make `CONVERGED` require, per engine and task, a documented *success* signal. For xtb: the normal-termination line, plus for `opt` the documented convergence line or the `.xtboptok` marker file, and no `NOT_CONVERGED` file *(doc, to verify)*. For Python runners: the template writes explicit `converged` booleans, and the contract needs them to be `true`. A missing success signal with exit 0 falls to row 8 (`ENGINE_OUTPUT_UNPARSEABLE`). Match failure markers only against the final-state section, not every line.
  - Pin the template's exception-type→status table in the slice (for example `ImportError`/`ModuleNotFoundError`→row 2; the geomeTRIC not-converged type→row 6; anything else→row 7).

### §5.6 Engine runners Analysis

* **Clarifying Questions:**
  - xtb `max_grad`: is it read only for `gradient` (the `gradient` file)? For `opt`, xtb prints a total gradient *norm*, which is not D-8's largest per-atom norm. Is `max_grad` `None` for `opt` and `hess`? (RT-12)
  - xtb energy: which "TOTAL ENERGY" line? An `opt` prints many; the final summary is the one wanted.
  - `n_imag_freqs`: what threshold (cm⁻¹) separates an imaginary mode from numerical noise? How are the 6 (or 5, for linear molecules) translation and rotation modes in `vibspectrum` excluded? Is the threshold recorded in `settings`? (RT-12)
  - PySCF: with `method="HF"`/`"DFT"` and `spin > 0`, is the reference UHF/UKS or ROHF/ROKS? Which grid level, `conv_tol` and `max_cycle` does the template set explicitly (so US9's "reproducible" is not left to the user's PySCF defaults)? (RT-18)
  - PySCF `opt`: is geomeTRIC detected by the probe (`find_spec("geometric")`) or only at run time? The answer decides whether `energy` in an environment without geomeTRIC passes the probe. (RT-09)
  - UMA: fairchem's documented charge/spin go through `atoms.info["charge"]` and `atoms.info["spin"]`. Is `spin` the multiplicity or 2S there *(doc, to verify)*? The draft doesn't state the mapping.
  - MACE/UMA: forces come in eV/Å. The gradient is −force, converted to hartree/bohr. The draft converts only energies (US10). (RT-12)
* **What-If Scenarios:**
  - **RT-09:** a caller runs ChemKit from a venv with `PYTHONPATH` or `PYTHONHOME` set. The probe uses `-I` and passes; `[python, "run_pyscf.py"]` runs without `-I`, inherits them, and imports the caller's numpy into the engine's interpreter. The result is an ABI crash reported as `RUNTIME_ERROR`, in a run the probe said would work.
  - xtb writes `xtbopt.xyz` with a foreign comment (energy, gnorm, version). `read_xyz` sets `xyz_charge_source="default"` and `xyz_multiplicity_source="default"` in provenance; the runner then swaps in the input's charge and multiplicity, and the provenance now says "default" about values that are not defaults (RT-17).
* **Points for Improvement:**
  - Run the script runners as `[python, "-I", "run_pyscf.py"]`. Only `sys.path[0]` changes, and the template imports nothing from scratch. That matches the probe.
  - Pin, in each slice, a table per engine and task: argv, success signal, failure markers, files read, units, and the fields filled. Cite the documentation page and version.
  - Drop the `xyz_*_source` provenance keys when the runner overrides charge and multiplicity, or set them to `"input"`.

### §5.7 / §5.8 Public surface and Blast radius Analysis

* **Clarifying Questions:**
  - `__getattr__` in `eta_chemkit/__init__.py` today resolves every lazy name from `validators`. Will `_LAZY` become a name→module map? `test_lazy_exports.py`'s existing `NAMES` loop asserts `getattr(eta_chemkit, name) is getattr(validators, name)` only for its seven names, so a *separate* new assertion is needed, as §5.7 says. Confirm it doesn't extend `NAMES`.
  - `__all__` gains seven names, so `from eta_chemkit import *` now imports `runners` and `logging` (and `validators`, as today). Is that accepted?
* **What-If Scenarios:**
  - Someone adds `"logging"` to `__all__` or `_LAZY`. Then `from eta_chemkit import *` rebinds `logging` in the caller's namespace and shadows the stdlib. D-1 tests module identity but not this.
* **Points for Improvement:**
  - Add to D-1's test: `"logging" not in eta_chemkit.__all__`.
  - Blast radius: agreed as stated (ledger command re-run, identical 15 nodes). The real change set is small, as §5.8 says.

### §5.9 / §5.10 / §5.11 Slices, Tests and Dependencies Analysis

* **Clarifying Questions:**
  - Part 2 is defined in the v0.4.0 proof (`missions/release-0.4.0/slices/09-release/proof/02-guard.md:30`) as "every other `tests/test_*.py` by explicit path". The three new files match that glob. What is the new command line for part 2? (RT-16)
  - Slice 05 "depends on 04 (it shares the script-runner helper)". Does the helper live in `contract.py` or in a new module? If 04 is replanned, 05 moves with it; is that stated?
* **What-If Scenarios:**
  - **RT-15:** the grandchild test asserts the PID is gone. A SIGKILLed grandchild, reparented to a PID 1 that doesn't reap (a container without an init), stays a zombie, and `os.kill(pid, 0)` still succeeds. The test fails on a correct implementation. PID reuse gives the opposite error.
  - **RT-15:** §7's "fakes start with `-I -S`" as a shebang `#!/…/python -I -S`: Linux passes `-I -S` as *one* argument, and Python rejects it. macOS splits differently. A `sys.executable` path with a space, or longer than the kernel's shebang limit, breaks every fake.
  - **RT-14:** a fake (or a real engine in a loop) writes gigabytes to `stdout.txt` in scratch. The tail reader `read()`s the whole file to take 4,000 characters, and memory runs out in the *caller*.
* **Points for Improvement:**
  - **RT-15:** prove the grandchild is dead by a pipe it holds open (the test reads EOF) or a heartbeat file that stops changing, not by PID probing. Write fakes with `#!/bin/sh` + `exec "<python>" -IS "$0.py"`, or a single combined flag (`-IS`), and quote paths.
  - **RT-16:** name part 2's explicit file list in slice 01's proof, excluding the three part-3 files.
  - **RT-14:** read tails with `seek(max(0, size - N_bytes))`. State a disk NFR (for example a cap on stdout/stderr size, or "unbounded, documented"). For PySCF, set `max_memory` explicitly from a runner argument and record it in `settings`.
  - Dependencies: agreed: stdlib only, `uv.lock` unchanged, ADR-0004's gate untouched. The licence-first reads for geomeTRIC, pyscf, mace-torch and fairchem-core are right even though none is a dependency.

### §6 Negative Constraints Analysis

* **Clarifying Questions:**
  - "DO NOT download anything … at run time" versus D-10: which wins? (RT-05, TJ)
  - "No `sys.executable` default": does the *test* fake's shebang `#!<sys.executable>` count? It is a test fixture, so this seat reads it as allowed, but say so to stop an auditor flagging it.
* **What-If Scenarios:**
  - The child inherits the whole environment (D-9), including `HF_TOKEN` and cloud credentials. Nothing records them, which is correct, but a fake or an engine that prints its environment puts them into `stdout_tail`, and from there into a JSONL log that a user may commit.
* **Points for Improvement:**
  - Add "DO NOT record any environment variable value in a record" as a negative constraint, with a test: a fake that prints a sentinel environment value; assert the runner doesn't *add* environment data. Tails are engine output, which RT-10 covers.

### §7 Risks & Mitigation Analysis

* **Clarifying Questions:**
  - "Records leak local paths": D-4 covers `command` only. What about `stderr_tail` (Python tracebacks carry site-packages paths under home), the `IO_ERROR` scratch-removal message (the scratch path), `scratch_dir`, `executable_path`, and `input_asset.provenance` (RT-10)? xtb's banner may print the host name *(doc, to verify)*.
* **What-If Scenarios:**
  - **RT-10:** TJ copies a JSONL log from a failed PySCF run into an issue or a fixture in this *public* repository. The record carries `/home/<user>/…/envs/pyscf/bin/python`, a traceback with the same prefix, and the temp scratch path. The README warning does not stop this.
  - **RT-08:** PySCF writes its checkpoint file to `TMPDIR` / `PYSCF_TMPDIR` *(doc, to verify)*, outside scratch, so `keep_scratch=False` doesn't remove it. Torch and Hugging Face caches land in `~/.cache`. Each run leaves files D-6 claims it cleans up.
* **Points for Improvement:**
  - **RT-10:** replace the scratch path with `<scratch>` in the tails and messages before they are recorded, and list every field that can carry a local path in the README. Add a test: a fake prints its cwd and `sys.executable` to stderr; assert the scratch path does not appear in the record.
  - **RT-08:** in the child environment, set `TMPDIR`, `PYSCF_TMPDIR` and `TMP`/`TEMP` to `<scratch>/tmp`. Run the probe with `cwd` set to a fresh temp directory (or scratch), with the same D-9 environment and the same group kill.
  - **RT-20:** under Q-3 B, a tracked generator under `tools/` writes the captured outputs into `tests/candidate_outputs/`, never a seat. They pass the pre-push privacy gate (captures hold paths and maybe host names) before TJ promotes them.

### §8 Success Metrics Analysis

* **Clarifying Questions:**
  - "Suite parts 1 and 2 pass at their previous counts (plus the amended pins)": part 2 is currently 998 passed and 6 skipped. Once part 2's file list is fixed (RT-16), is the target still 998, with the lazy-export additions counted as new tests in part 2?
* **What-If Scenarios:**
  - Every metric passes with fakes while RT-03 is open: 100% green, and the first real run mislabels a non-converged SCF.
* **Points for Improvement:**
  - Add metrics for "no live process and no scratch left after an interrupted run" (RT-04), "no `CONVERGED` without a positive success signal" (RT-03), and "every §5.5 row constructs a valid record" (RT-01).

---

## Other Low findings (details)

- **RT-17:** `opt` + `MAX_STEPS`: say whether `output_asset` (the last geometry) and `topology_diff` are filled. Both are useful for a restart, and invariant 4 allows them. Fix the stale `xyz_*_source` provenance (§5.6 block).
- **RT-18:** D-2 should also reject: a non-finite `timeout_s` (`nan`, `inf`), `timeout_s == 0`, a `bool` for `threads`, `gfn` or `max_steps` (the ADR-0001 style of no bool coercion), an unknown xtb opt `level`, an unknown PySCF `method`, and a non-`str` `run_id`. Pin the PySCF template's explicit grid level, `conv_tol` and `max_cycle`.
- **RT-19:** `runners/_scripts/run_pyscf.py` inside the wheel is importable as `eta_chemkit.runners._scripts.run_pyscf` and does `import pyscf` at top level. Anything that walks the package (docs tooling, `pkgutil.walk_packages`, coverage) fails with `ImportError`. Ship the templates with no `__init__.py` in `_scripts/` and a non-module suffix (for example `run_pyscf.py.tmpl`), written to scratch as `run_pyscf.py`.
- **RT-20:** see the §7 block.
- **RT-21:** the topology diff runs after the engine, outside `timeout_s`, with `search_budget=1_000_000` by default (`topology_diff.py:448`). State whether a runner argument bounds it. It uses `bonds="infer"` on both sides (the output is bonds-free), so an input's explicit bonds are ignored. State that too.

## Next step

Run `/hyper-resolve` (spec-resolve) to triage these findings. RT-05 goes to TJ alongside Q-1. The lead's §5.3 ruling needs RT-02's amendment before slice 01 starts.
