---
hacf_type: RedTeamReport
target: spec/active/Draft_PRD.md
target_sha: b0d8f15
mission: release-0.7.0
queue_row: qitem-20270101100002-dfa4ea576d906252
date: 2027-01-01
---

# Red Team Report: v0.7.0 Draft_PRD (`eta-chem` CLI, agent skill, ruff dev-only)

This report judges the draft on its own text (b0d8f15) and the lead's default rulings
(`lead-rulings.md`: Q-1 built as B, Q-2 A to Q-7 A, and the ruff restyle as format plus safe fixes only, proven AST-identical). It
attacks the consequences of those rulings, not the rulings.

**Inputs read.**
- The draft.
- `docs/handoff/v0.7.0.md`.
- `spec/compiled/architecture.yml`, read-only: 19 nodes.
- `hyper_ledger.py impact --nodes eta_chemkit,errors,runners,validators,geom`.
- `hyper_lore.py list --json`: 40 ADR and 2 STORY nodes, all `PROPOSED` with `origin: agent`. No node is binding under R23, and the graveyard is empty, so no finding rests on binding lore. The ADR ids below are context.
- The project's own source, by grep and targeted reads.

The code graph answered `status: stale_index` with no index recorded, so the blast radius comes
from the ledger and the nodes' file globs instead.

## Findings summary

| Id | Severity | Section | Finding |
|---|---|---|---|
| RT-01 | High | §5.3, D-5 | "Never overwrite without `--force`" is check-then-act over a `write_xyz` that always replaces. Side effects after a run can lose the record. |
| RT-02 | High | §5.4, ADR-0031 | SIGTERM and SIGHUP are unhandled. A killed `eta-chem` orphans the engine's process group. |
| RT-03 | High | §5.4, D-1, Q-5 | Input and environment faults that are not `ChemKitError` land on exit 70 "bug", and D-1 leaves no code for them. |
| RT-04 | High | §5.11, ruling D/(1) | The restyle proof cannot pass as written: `ruff format` changes docstring constants. The lint gate is self-chosen, and `__init__` safe fixes can drop re-exports. |
| RT-05 | Medium | §5.4, US-08, D-3 | `MISSING_OPTIONAL_BACKEND` has three shapes and two exit codes. Exit 1 on `run` mixes "chemistry said no" with "environment missing". |
| RT-06 | Medium | §5.4, US-09, handoff criterion 2 | The boundary between usage errors (2) and ChemKit errors (3) is ad hoc, and `--json` on exit 2 prints nothing, against the handoff's literal criterion. |
| RT-07 | Medium | Q-4, §5.3 | "Double-ended" names a Z-matrix builder in this codebase. `mode="double"` means "both sides move ±Δ/2". The ruling equates the two without saying so. |
| RT-08 | Medium | §5.3 scan targets, US-06 | The draft's own example gives a duplicate frame (-180 ≡ 180). The target-fault code is wrong. Output size is unbounded. |
| RT-09 | Medium | Q-2 A, §5.5 | The lazy core unbinds the `eta_chemkit.core` attribute, blinds static typing for 24 names and re-imports on every access. |
| RT-10 | Medium | §5.5 | The import-budget test covers `main()` in-process only, not the console script or `-m`. It can be contaminated by the environment and can be broken by `choices=` imports. |
| RT-11 | Medium | §5.7, ADR-0004 | The `API_REFERENCE --check` will fail under the ADR-0004 lowest-direct run and under Python 3.14, which is already in use. |
| RT-12 | Medium | §5.11 gate, Q-6 | The dev-only gate cannot verify the bundled crates. TJ's 23 crates were read from one platform wheel, the "runtime environment" check has no defined environment, and the table does not mirror the build-time table. |
| RT-13 | Low | Q-3 A | A adds three contract schemas (four with Q-5's input file), not "nearly none". The draft's freeze-list comparison undercounts. |
| RT-14 | Low | Q-1, §5.7 | The claim that the swap from B to A touches only `main.py`, `pyproject.toml` and the gate is false: the generator and `API_REFERENCE.md` change too. |
| RT-15 | Low | §5.8 | "All 18 nodes" omits `frozen`. The restyle touches all 19. The audit set for slice 00 must come from the changed files. |
| RT-16 | Low | §5.3 paths | `-`/stdin, leading-dash paths, symlinked `--out`, and home paths echoed into `ErrorPayload` messages are unspecified. |
| RT-17 | Low | D-4, US-03/08 | The interplay of `--active-bond` with `--profile` and `--no-preflight` is unspecified, and the runner argument is misnamed. |
| RT-18 | Low | §5.7, Q-7 | The extraction rule for the runnable `SKILL.md` example, and the Agent Skills `name` rule, are unspecified. |

Count: **0 Critical, 4 High, 8 Medium, 6 Low** (18 findings).

---

## 1. Introduction & Goals Analysis

* **Clarifying Questions:**
  - "Adds no error codes and no file formats" (§1, D-1). Under Q-5 A the `ZMatrixOutput` JSON becomes an *input* format that `--to-xyz` must accept across releases. Is it a file format the v1.0.0 freeze must name (RT-13)?
  - "Its exit status says which model that is." Does that hold for exits 2, 70, 130 and the missing one, 143 (RT-02, RT-06)?
* **What-If Scenarios:**
  - An agent follows `SKILL.md`'s "write one script" rule, but the v0.9.1/v0.9.2 migrations call `eta-chem` in loops (§1 Audience). If exit semantics shift before v1.0.0 (D-6 says text may change, but the JSON/exit contract must not), those migrations inherit the drift.
* **Points for Improvement:**
  - State in §1 that the exit-code table plus the named models form the contract, and that text output (D-6) does not.

## 2. Confidence Mandate & Questions Analysis

* **Clarifying Questions:**
  - Q-4 (**RT-07**). `scan_dihedral(mode="double")` means side A moves -Δ/2 and side B +Δ/2 (`geom/ring_scan.py:651`, the `scan_bond` docstring at `:704`). In this project "double-ended" names `build_double_ended_zmatrix` (`ring_scan.py:458`; handoff v0.3.0; handoff v0.9.0's e2e "double-ended dihedral scan"). Is the handoff's `--double-ended` the *move split* or the *builder*? The ruling says it matches the SDK, but the SDK calls that thing `mode`, not "double-ended".
  - Q-2 A (**RT-09**). "No test relies on eager core import" was measured. Was *attribute* access `eta_chemkit.core.<x>` after a bare `import eta_chemkit` considered? `tests/test_geom_transforms.py:1196` and `tests/test_bond_rules.py:577` do this. They pass only because other imports in the same file bind `eta_chemkit.core` as a side effect.
  - Q-3 A (**RT-13**). Which list does v1.0.0 freeze: the five API models, or those plus `AlignOutput`, `ScanOutput`, `ZMatrixOutput` and the `--to-xyz` input shape?
  - Q-6 A (**RT-12**). From which platform's ruff wheel did TJ's 23-crate list come? Does the macOS wheel in `uv.lock` bundle the same set?
* **What-If Scenarios:**
  - TJ answers Q-1 A after slice 02. The swap then touches `gen_api_reference.py` (it reads "the framework's own command objects", §5.7) and regenerates `API_REFERENCE.md`, not only the three files §2 names (**RT-14**).
* **Points for Improvement:**
  - Under Q-4 A, name the flag by its effect. Either `--mode double|single` mirroring the SDK, or keep `--double-ended/--single-ended` with help and `SKILL.md` text that says "both sides rotate ±Δ/2 (SDK `mode="double"`); not the double-ended Z-matrix builder".
  - Correct Q-3's comparison: A adds three (or four) schemas to freeze, B adds one.

## 3. Scope Analysis

* **Clarifying Questions:**
  - The restyle is "in scope" for `src/`, `tests/` and `tools/`. Is `skills/` (the fenced example script) or `tools/gen_api_reference.py` output covered by `ruff format --check`? `API_REFERENCE.md` is generated, so the generator's output must not be reformatted by anything.
  - Is `.git-blame-ignore-revs` in or out? The repo is public and read as a worked example, and one commit restyles all 19 nodes (**RT-04**).
* **What-If Scenarios:**
  - The pre-commit hook starts running ruff once ruff is installed (§5.11 "Hook"). Its include and exclude list may differ from `[tool.ruff]` `exclude`. A seat's commit of `spec/` or `missions/` files could then be blocked or restyled.
* **Points for Improvement:**
  - State that the hook reads `[tool.ruff]` excludes, or passes only `src tests tools`. Prove it with a commit that touches only `spec/`.

## 4. User Stories Analysis

* **Clarifying Questions:**
  - US-03: `validate --active-bond 0,1` without `--profile ts_guess` makes preflight raise `INVALID_VALIDATION_INPUT` ("only allowed under profile 'ts_guess'", `validators/preflight.py:139`), exit 3. Is that intended, or a usage error (exit 2)? (**RT-06**, **RT-17**)
  - US-06: the draft assigns range faults to `INVALID_SCAN_DEFINITION`, but `scan_dihedral`'s own target checks raise `INVALID_GEOMETRY_INPUT` (`_check_targets`, `ring_scan.py:157-184`). Which code does the test assert for a NaN target the CLI lets through, or for an empty target list? (**RT-08**)
  - US-08: "engine absent gives a `MISSING_OPTIONAL_BACKEND` record, exit 1", but `mace`/`uma` give an `ErrorPayload` with the same code and exit 3. Is that the contract? (**RT-05**)
  - US-09: "usage errors exit 2 with empty stdout". The handoff says "every subcommand emits valid Pydantic-parseable JSON when `--json` is passed". Has the lead accepted that exit 2 is outside that criterion? (**RT-06**)
* **What-If Scenarios:**
  - US-05/US-06 with `--force`: a previous `--out-dir` run wrote 73 frames, and this run writes 25 with `--force`. `frame_0025.xyz`…`frame_0072.xyz` stay, and the directory now mixes two scans (**RT-01**).
  - **RT-17.**
    - D-4 says `run --active-bond` is "passed to `preflight(active_bonds=...)`". The runner takes it as the constructor argument `preflight_active_bonds` (`runners/contract.py:326`, checked at `:355`) and calls preflight itself (`:564`).
    - What does `run --no-preflight --active-bond 0,1` do: a usage error, or silently ignored?
    - What does `run --profile organic --active-bond 0,1` do: exit 3 from the runner's check, or exit 2?
* **Points for Improvement:**
  - Renumber US-14/US-13 (US-14 is listed before US-13).
  - Add a story, or an acceptance line under US-08, for interruption and termination: SIGINT gives 130 and SIGTERM gives 143, each with no surviving process in the group, tested with the fake engine (**RT-02**).

## 5.1–5.2 Architecture, framework and missing extra Analysis

* **Clarifying Questions:**
  - §5.1 "Top-level laziness". What does `eta_chemkit.core` resolve to after `import eta_chemkit` alone? Today it is bound by the eager `from eta_chemkit.core import ...` (`src/eta_chemkit/__init__.py:5`). After Q-2 A it raises `AttributeError` from the module `__getattr__` until something imports a `core` submodule (**RT-09**).
  - There is no `py.typed` and no `TYPE_CHECKING` block in `eta_chemkit/__init__.py`. After Q-2 A, 24 of the 24 top-level names are invisible to mypy and pyright. Is that acceptable for the agents the skill targets, who write one typed script?
* **What-If Scenarios:**
  - A hot loop calls `eta_chemkit.ChemicalAsset(...)` 10^6 times. Today the name is a module global. After Q-2 A each access misses the module dict and calls `importlib.import_module` plus `getattr` (`__init__.py:64-69` does not cache).
  - ruff's F822/F401 rules inspect an `__all__` whose 24 names are defined nowhere at module level. If a rule fires and has no safe fix, `ruff check` exit 0 (US-14) collides with Q-2 A unless an ignore is added, and that ignore must be recorded (**RT-04**).
* **Points for Improvement:**
  - In the Q-2 A slice:
    - cache the resolved object (`globals()[name] = value`);
    - add an `if TYPE_CHECKING:` import block for every lazy name, which costs nothing at run time and fixes both the typing and the ruff visibility;
    - keep `eta_chemkit.core` reachable, either by adding `"core"` as a lazy *submodule* entry or by stating the removal in the CHANGELOG as a behaviour change.
  - Extend `tests/test_lazy_exports.py` so that a top-level name's object pickles and unpickles, and `isinstance` holds across the top-level name and `eta_chemkit.core.asset.ChemicalAsset`. Classes pickle by defining module, so this should pass. It is cheap insurance for the public claim.

## 5.3 Commands Analysis

* **Clarifying Questions:**
  - **Overwrite safety (RT-01).** `write_xyz(asset, path)` writes through `_write_atomic`: a temp file, then `os.replace` (`core/io_xyz.py:364-380`). It always replaces. How does the CLI enforce "never overwrite" except by `exists()` before the call, which is a race? And is the check done *before* `run` starts a job of up to 3600 s (`timeout_s` default, `runners/contract.py:321`), or after?
  - **Side effects after the run (RT-01).** `run --record LOG.jsonl --out F` can produce a `CONVERGED` record, then `append_jsonl` or `write_xyz` fails (disk full, permissions). §5.4 says a `ChemKitError` gives an `ErrorPayload` and exit 3, so the record of an hour's compute never reaches stdout. Is that the intended trade?
  - **`run` fallback (D-3, ADR-0033).** If `--executable /bad/path` is given, does the runner's location order still try the environment variable and then PATH, or does an explicit argument stop the search? The CLI must pass the argument through and add no `shutil.which` of its own. Name the test.
  - **Refusal order for `mace`/`uma`.** Is the refusal raised before the input file is read? If not, `run uma missing.xyz` answers `IO_ERROR` instead of the deferral message, depending on argument order.
* **What-If Scenarios:**
  - Two agents run `align a.xyz b.xyz --out out.xyz` concurrently. Both pass the existence check, both `os.replace`, and one result is silently lost: exactly what D-5 forbids.
  - `--out` is a symlink to `../shared/ref.xyz`. `os.replace` swaps the *link* for a regular file. The link's target is untouched, but the user may have expected a write-through. Either way it is undocumented.
  - `scan dihedral --start -180 --end 180 --step 15`: 25 targets. Targets are stored normalised to `(-180, 180]` (`ring_scan.py:755`), so frame 0 and frame 24 are both 180°. This is a duplicate frame in the draft's own worked example (**RT-08**).
  - `--step 0.036 --end 360`: 10,000 frames of, say, a 500-atom asset are put into one `ScanOutput` line on stdout. That is hundreds of MB, built in memory twice: the model, then the JSON string (**RT-08**).
  - `validate /dev/zero` or a multi-GB file: `_resolve` reads the whole file (`io_xyz.py:90-91`) before parsing. The CLI exposes this to agents that may be pointed at untrusted paths.
* **Points for Improvement:**
  - **RT-01.** Pick one rule and write it down:
    - (a) *Exclusive create when no `--force` is given.* The CLI gets `write_xyz(asset)` text (path `None`) and writes it with `O_CREAT|O_EXCL` through a temp file and `os.link`, which fails atomically if the target exists. This is I/O glue, not science.
    - (b) Accept the race and document it.

    Either way, run every overwrite and writability check (`--out`, `--record`'s directory, `--out-dir`) **before** any computation. On a failed side effect after `run`, say which rule applies. Suggested: still print the `CalculationRecord` with its exit 0 or 1, and report the failed write on stderr with a non-zero exit. That needs a table row, because it breaks "exit 0/1 ⇒ fully succeeded".
  - **RT-01, `--out-dir` with `--force`.** Refuse, or remove, `frame_*.xyz` files beyond the new count, or write into a fresh temp directory and rename. State what a failed write of frame k leaves behind.
  - **RT-08.** State the wrap rule. Suggested: reject a target set whose normalised values repeat, or drop the end target when `E - S` is a multiple of 360, and say which. Fix US-06/§5.3 to assert the code `scan_dihedral` really raises (`INVALID_GEOMETRY_INPUT` for target faults) versus the codes the CLI raises itself (`INVALID_SCAN_DEFINITION` for S/E/D arithmetic). Add an output bound: a lower frame cap, or `--out-dir` required above N frames with stdout carrying a summary. Either way, state it as an NFR.
  - Add an input size ceiling or state explicitly that there is none. This is an "unknown unknown" NFR.

## 5.4 Exit codes, errors and the CLI models Analysis

* **Clarifying Questions:**
  - **RT-03.** Which existing code does each of these get? D-1 forbids new ones, and the table routes anything that is not a `ChemKitError` to 70 "bug".
    - `zmat convert --to-xyz bad.json`: malformed JSON, or a valid JSON that is not a `ZMatrixOutput`. `ZMatrixOutput.model_validate_json` raises pydantic `ValidationError`, not `ChemKitError`. `ERROR_CODES` has no JSON-parse code; candidates are `INVALID_ZMATRIX`, `INVALID_RECORD` and `IO_ERROR`.
    - A non-UTF-8 file name on Linux (`os.fsdecode` surrogate escapes). `_io_error` embeds it in `message` (`io_xyz.py:97`), and `model_dump_json` of a string holding lone surrogates raises. The `--json` error path itself crashes into 70.
    - Non-ASCII provenance (`xyz_comment` is any UTF-8 text) printed to a stdout whose encoding is not UTF-8, for example `PYTHONIOENCODING=ascii`: `UnicodeEncodeError`, exit 70.
    - `BrokenPipeError` when the consumer closes the pipe (`eta-chem scan ... --json | head -c 100`).
    - `MemoryError` on a huge input (above).
  - **RT-02.** Exit 130 "the runner has already killed its process group" is true only because `KeyboardInterrupt` propagates through the runner's `finally` (`runners/contract.py:11`, `:475-511`). What happens on SIGTERM, which is what agent harnesses, `timeout(1)` and CI send? Python's default SIGTERM disposition terminates the process without running `finally`. The engine's process group (ADR-0031) survives, and so does its scratch directory. SIGHUP behaves the same when a terminal closes.
  - **RT-05.** For `run`, exit 1 covers `NOT_CONVERGED`, `TIMEOUT`, `PREFLIGHT_FAILED` and `MISSING_OPTIONAL_BACKEND` (xtb not installed). For `mace`/`uma` the same code gives exit 3 with an `ErrorPayload`, and the missing `[cli]` extra gives exit 3. Is an agent expected to branch on `(exit, model, error_code)` jointly? If so, say so in §5.4 and in `SKILL.md`.
* **What-If Scenarios:**
  - An agent runs `timeout 60 eta-chem run xtb big.xyz --json`. SIGTERM arrives at 60 s, the wrapper dies, and `xtb` keeps running under its own process group, with nobody to reap it. This defeats ADR-0031 from the CLI.
  - An agent parses stdout because the exit is 0 or 1, but the stdout write itself failed half-way (`EPIPE`). It gets a truncated JSON line and a traceback on stderr, with exit 70 (or 120 from interpreter shutdown).
* **Points for Improvement:**
  - **RT-02.** `main()` installs SIGTERM and SIGHUP handlers that raise an exception the runner's `finally` sees (for example `SystemExit(128+signum)` or a dedicated `BaseException`). Add 143 and 129 to the table. Test with the fake engine: send SIGTERM mid-run, then assert that the fake's process group is gone and its scratch directory is removed.
  - **RT-03.** Add a rule, not a list: *an exception caused by the caller's input or environment is never 70*. Map pydantic `ValidationError` on the `--to-xyz` input to one named existing code, with a test. Write stdout as bytes (`sys.stdout.buffer.write(json.encode("utf-8"))`) so the locale never matters. Build `ErrorPayload` messages from `os.fsencode(path).decode("utf-8", "backslashreplace")`, never the raw surrogate string. On `BrokenPipeError`, exit quietly with a stated code (141 or 0) and no traceback.
  - **RT-05.** Either document the joint rule, or make `mace`/`uma` produce what a missing `xtb` produces. The second is not possible without runner code, so document it. In `SKILL.md`: "for `run`, exit 1 means read `record.status` and `record.errors`".

## 5.5 Import budget Analysis

* **Clarifying Questions:**
  - **RT-10.** The test calls `main([...])` in a fresh interpreter. Real users reach the CLI through the `eta-chem` console-script wrapper and through `python -m eta_chemkit.cli` (`cli/__main__.py`). Which of these does the budget cover? Neither is exercised.
  - If argparse `choices=` for `--profile` or the engine list are taken from `eta_chemkit.validators.PROFILES` or `runners.TASKS`, `--help` imports `validators`, which pulls in `core` and numpy. Must they be literals in `main.py`? If so, what stops them drifting from the API constants?
* **What-If Scenarios:**
  - A developer's venv has a `.pth` file or `sitecustomize` (coverage, pytest-cov, an IDE helper) that imports numpy. `-I` does not disable `site`. The budget test fails and blames the CLI, or an "exempt" is added and the test goes blind.
  - Under Q-1 A, typer's help path loads `rich`, `markdown_it` and `pygments` (measured in §2). None are forbidden. If a later typer imports pydantic for parameter types, the test catches it. Good, but only for the commands whose `--help` was called.
* **Points for Improvement:**
  - Run three entry paths in subprocesses:
    - `main(argv)`;
    - `runpy.run_module("eta_chemkit.cli", run_name="__main__")`;
    - the installed console script's entry point, loaded through `importlib.metadata.entry_points(group="console_scripts")["eta-chem"].load()`.

    Each writes `sorted(sys.modules)` to a temp file, never to stdout.
  - Record a baseline from `python -I -c pass` in the same interpreter. If the baseline already holds a forbidden prefix, fail with "environment preloads X", not a CLI failure.
  - Keep `choices` literal in `main.py` and add a test asserting they equal `PROFILES` and the engine set. That test may import chemistry, because it is not the budget test.

## 5.6 Licence check Analysis

* **Clarifying Questions:**
  - Under Q-1 B (the working default), `[cli] = []`. Does US-01's "the dev env includes the `[cli]` extra" still require the self-reference `eta-chemkit[cli]` in the dev group? It is a no-op, and uv's handling of self-references is exactly the edge §5.2 hedges on.
  - `colorama` "pass if the locked version is unchanged": if a typer resolution under Q-1 A moves colorama, who re-reads the index licence, and where is it recorded?
* **What-If Scenarios:**
  - TJ says A months later, and typer is now 0.40 with a new required dependency. §5.6's table is stale, and the builder's "re-reads for the versions that land" step is the only guard. It belongs in the Q-1 A swap checklist.
* **Points for Improvement:**
  - Move the §5.6 re-check into the Q-1 A swap steps explicitly, with "new dependency ⇒ stop and ask".

## 5.7 Skill files and API reference Analysis

* **Clarifying Questions:**
  - **RT-11.** ADR-0004 and §5.12 run the suite against a `--resolution lowest-direct` lock. Under pydantic 2.6 the model-field annotation reprs and `inspect.signature` strings can differ from the locked pydantic. Does `test_api_reference.py` run in that job? If it does, it fails. If not, say it is skipped there, and why.
  - Python version: `requires-python = ">=3.12"` has no upper bound, and `src/eta_chemkit/__pycache__/__init__.cpython-314.pyc` shows 3.14 has already run this package. 3.14's deferred annotations (PEP 649/749) change what `inspect.signature` renders for string and forward annotations. "Normalise 3.12 vs 3.13" does not cover it. Which interpreter is canonical for `--check`?
  - Reprs: which rendering do defaults such as `FrozenMap(...)`, model instances or callables use? Any repr containing `0x` or depending on hash order makes `--check` flaky.
  - Under argparse (Q-1 B), the "framework's own command objects" are `ArgumentParser._actions` and `_subparsers`, which are private attributes. Under A they are typer/click objects. The generator has two implementations, or an adapter in `main.py`.
* **What-If Scenarios:**
  - A contributor on 3.14 regenerates `API_REFERENCE.md`, and CI on 3.12 fails `--check`. Each then "fixes" the file for their own interpreter in turn.
* **Points for Improvement:**
  - The generator renders annotations itself from `typing.get_type_hints` plus its own formatter, not `str(inspect.signature)`. It refuses any value repr containing `0x`. It names the canonical interpreter (the one `uv.lock` resolves for), and `--check` elsewhere prints a warning and skips rather than fails, or states that it fails.
  - Have `main.py` export a framework-neutral description of the command tree: a tuple of command specs that both the parser builder and the generator read. The Q-1 swap then really is local (**RT-14**).
  - **RT-18.** Mark the runnable example in `SKILL.md` with an explicit marker (for example an HTML comment `<!-- runnable -->` before the fence), so that a second fenced block doesn't silently become "the" example. Under Q-7 A, state the Agent Skills constraint that `name` is lowercase-hyphenated and matches the directory (`eta-chemkit`), and test it.

## 5.8 Blast radius Analysis

* **Clarifying Questions:**
  - **RT-15.** The draft says "All 18 nodes". The ledger holds **19** nodes (`grep -c '^- id:' spec/compiled/architecture.yml`), and the impact command lists 18: it omits `frozen` (`core/frozen.py`). The restyle touches `frozen.py` as well. Which list does slice 00's audit reconcile?
* **What-If Scenarios:**
  - Slice 00 reconciles the 18 impact nodes. `frozen`'s `files:` hash then drifts from the code, and the next audit flags it as unexplained.
* **Points for Improvement:**
  - Compute slice 00's audit set from the restyle's own changed-file list through `hypergraph_updater.py`, not from the `impact` call in §5.8.
  - Let resolve decide whether slice 00 reconciles all touched nodes in one pass. The draft already defers this.

## 5.9 Portability and compute Analysis

* **Clarifying Questions:**
  - **RT-12.** ruff wheels are per platform. TJ's 23 crates (3 MPL-2.0, 1 WTFPL, 18 Unicode-3.0, 1 Apache-2.0 WITH LLVM-exception) were read from one wheel. macOS arm64 and x86_64 wheels can bundle platform crates that the Linux wheel does not (for example `core-foundation` or `libc` variants). Under Q-6 A, macOS is "unverified". Does that extend to the *licence ruling* for the macOS ruff wheel that `uv.lock` pins?
  - **RT-16.** Is `-` (stdin) supported? Are paths starting with `-` handled by `--`? Are `ErrorPayload` messages allowed to carry absolute home paths? ADR-0035 scrubs *records*, not CLI errors. The project rule keeps home paths out of tracked files, and agents paste errors into commits.
* **Points for Improvement:**
  - The builder reads the SBOM of each platform wheel listed for ruff in `uv.lock`, as metadata only, and any difference from the 23 stops the slice (the §5.11 stop rule). Alternatively the gate entry is declared Linux-only and the macOS check joins TJ's Q-6 list.
  - State: no stdin; `--` ends options; messages show the path as given on the command line, never the `abspath`.

## 5.10 Suggested slicing Analysis

* **Clarifying Questions:**
  - Slice 00 runs before slice 01's lazy core. If Q-2 A then needs a `TYPE_CHECKING` block or a ruff ignore in `__init__.py` (RT-09), slice 01 changes `[tool.ruff]`. Is that allowed, or must the config be final in slice 00?
* **What-If Scenarios:**
  - Slice 00 stalls on the AST proof (RT-04). Every later slice is blocked, because all of them are "written ruff-clean".
* **Points for Improvement:**
  - Make slice 00's exit criteria explicit enough that it cannot stall: the docstring rule and the rule-set floor from RT-04. Let slices 01–05 proceed against the chosen `[tool.ruff]` even if a listed NOTES item remains.

## 5.11 ruff: dev-only tool, gate exception, first run Analysis

* **Clarifying Questions:**
  - **RT-04(a).** "Proven by `ast.dump(ast.parse(...))` equality." `ruff format` normalises docstrings: it re-indents, strips trailing whitespace and normalises quotes on the docstring line. A docstring is a `Constant` in the AST, so its changed value breaks equality for a legitimate format-only change. Is the proof "AST-identical after docstring normalisation with `inspect.cleandoc`", or are docstring changes listed separately? The ruling says AST-identical, and as written the builder either stalls or improvises the criterion.
  - **RT-04(b).** "Line length and rule set chosen to match the current code (least churn)." If the builder also picks the *lint* rule set by least churn, `ruff check` exit 0 (US-14, §8) is satisfied by construction. What is the floor? Suggested: ruff's default set (E4, E7, E9, F) at minimum, with every `ignore`/`per-file-ignores` entry listed with a reason in the proof.
  - **RT-04(c).** Safe fixes in `__init__.py` files (F401 unused import and its relatives) can remove a re-export, and the import-sorting rules can reorder imports that have side effects (`_LAZY` loaders, element data, ADR-0008). The suite is the only guard, and `API_REFERENCE.md` does not exist until slice 04. What proves that no public name changed?
  - **RT-12.** The dev-only gate "fails if ruff reaches … the runtime environment". The gate runs in the dev env, where ruff is installed by design. Which environment is "runtime": a `uv sync --no-dev` venv, or a venv with only the wheel installed? The build-time table requires *absence* from `uv.lock`, while dev-only requires *presence*, so "mirrors the build-time checks" is not a spec. Also, the gate can verify `version` against `uv.lock`, but nothing at gate time re-reads the wheel's bundled SBOM. If someone bumps `version` and the entry together, the 23-crate list silently stops being checked.
* **What-If Scenarios:**
  - `ruff check --fix` removes `from eta_chemkit.geom.x import y` from a package `__init__` as unused. The name disappears from `dir(eta_chemkit.geom)`, and no test imports it by that path. `API_REFERENCE` (slice 04) then records the *reduced* surface as truth.
  - Someone runs `uv lock --upgrade-package ruff` and edits the gate entry's version. The gate passes, and a newly bundled GPL crate is never seen.
* **Points for Improvement:**
  - **RT-04(a).** Specify the compare: `ast.dump` with every docstring (the first statement `Constant` of a module, class or def) replaced by `inspect.cleandoc(value)` before dumping. Any remaining difference fails. List the files whose docstrings changed.
  - **RT-04(b).** Fix the rule floor in the draft, not in the builder's hands.
  - **RT-04(c).** Before and after step (2), snapshot `sorted(__all__)` and `sorted(dir(m))` for every public module (`eta_chemkit`, `.geom`, `.validators`, `.runners`, `.logging`, `.adapters`) and require equality. Run ruff's safe fixes with `F401` excluded for `__init__.py`, or list them for review.
  - Add `.git-blame-ignore-revs` naming the restyle commit. This is cheap for a public worked-example history, and resolve decides.
  - **RT-12.**
    - Give the dev-only gate its own stated checks: locked at the pinned version; reachable only from `dependency-groups`; absent from `project.dependencies`, every extra and `--wheel` metadata and files; and, when installed, its `dist-info` SBOM crate list equals the entry's `bundled`.
    - Define "runtime environment" as a specific, testable venv, or drop the phrase.
  - The hook: see §3.

## 6. Negative Constraints Analysis

* **Clarifying Questions:**
  - "DO NOT print anything but the one JSON document on stdout when `--json` is given." Does this bind exit 2? argparse prints usage to stderr, so it holds. Does it bind the runner's own output? Child stdout and stderr go to captured files (`runners/contract.py:490-492`), so it holds. Does it bind Python `warnings`? They go to stderr, so it holds. State these three as verified facts so the builder doesn't re-derive them.
  - "DO NOT overwrite an existing file without `--force`": see RT-01. As written it is a race, not a guarantee.
* **What-If Scenarios:**
  - A future helper prints a deprecation notice with `print()`. Nothing catches it except the "stdout parses" tests on the paths those tests happen to exercise.
* **Points for Improvement:**
  - Add one test that runs every command's success and fault path with `--json` and asserts that stdout is exactly one line ending in `\n` and parses. §8 implies this; make it a single parametrised test with the full command × path matrix.

## 7. Risks & Mitigation Analysis

* **Missing risks:**
  - The SIGTERM orphan (RT-02).
  - The overwrite race and the lost record after a run (RT-01).
  - The restyle proof stalling on docstrings (RT-04).
  - Lowest-direct and Python 3.14 breaking `--check` (RT-11).
  - ruff's macOS wheel crate set (RT-12).
* **Clarifying Questions:**
  - The mitigation for "Lazy core changes `import eta_chemkit`": the "test suite exercises all 12 names". Does it exercise `eta_chemkit.core` as an attribute, and the typing surface (RT-09)?
  - "`--check` runs in CI on the locked interpreter": there is no CI until v0.9.0 (§3 out of scope). Who runs it, and where?
* **Points for Improvement:**
  - Replace "in CI" with the §5.12 checklist step and the named interpreter.

## 8. Success Metrics Analysis

* **Clarifying Questions:**
  - "For every subcommand, the `--json` output of its success, negative and fault paths parses." Is exit 2 a fault path (RT-06)? Is the termination path (RT-02) included?
  - "`ERROR_CODES` count 56." That is correct today, counted from `core/errors.py`. It stays true only if RT-03's mapping uses existing codes.
* **Points for Improvement:**
  - Add:
    - the SIGTERM no-orphan test (RT-02);
    - the public-surface snapshot equality for slice 00 (RT-04);
    - "`--check` passes on the canonical interpreter" with that interpreter named (RT-11).

---

## Lore and ledger citations

- **Lore** (all PROPOSED, `origin: agent`, non-binding; no graveyard node is repeated by the draft):
  - ADR-0002: the value semantics of the CLI models.
  - ADR-0004: the licence gate over `uv.lock` and lowest-direct floors (RT-11, RT-12).
  - ADR-0005: 0-based indices (D-2; no objection).
  - ADR-0008: lazy element data loading (RT-04(c): import order and side effects).
  - ADR-0030 and ADR-0034: run status and preflight (RT-05).
  - ADR-0031: process groups (RT-02).
  - ADR-0033: engine location order (§5.3 fallback question).
  - ADR-0035: record scrubbing, which does not cover CLI messages (RT-16).
  - ADR-0040: the lazy-loader pattern (RT-09).
- **Ledger nodes:**
  - `eta_chemkit`: RT-09, RT-13, RT-14.
  - `io_xyz`: RT-01, RT-03, RT-16.
  - `ring_scan`: RT-07, RT-08.
  - `runners`: RT-02, RT-05.
  - `validators`: RT-06, RT-17.
  - `errors`: RT-03, RT-05.
  - `frozen` and all 19 nodes: RT-04, RT-15.
  - Proposed new nodes `cli` and `agent_skill`: RT-10, RT-11, RT-18.

## Next step

Run `/hyper-resolve` to triage these findings into the mission and its slices. RT-01 to RT-04 should be decided before slice 00 and slice 02 are compiled.
