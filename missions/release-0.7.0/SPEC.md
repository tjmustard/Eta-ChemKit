---
id: OPR.0.7.0
mission: release-0.7.0
stage: wip
verified: "2027-01-01 against scaffold (hyper_scope mission create)"
created: "2027-01-01"
intent: "Release v0.7.0: a deterministic eta-chem CLI whose --json output parses as ChemKit models and whose exit status names the model, over the existing public API with lazy imports; an agent CodeMode skill whose API reference is generated and cannot drift; and ruff as a pinned dev-only tool with one AST-proven restyle."
depends_on: []
hacf_schema: 1
hacf_type: SuperPRD
hacf_status: compiled
node_id: null
lore_refs: [ADR-0003, ADR-0004, ADR-0005, ADR-0030, ADR-0031, ADR-0033, ADR-0034, ADR-0040]
hacf_source: {draft: spec/active/Draft_PRD.md}
---

# SuperPRD: Release v0.7.0, the deterministic CLI (`eta-chem`) and the agent CodeMode skill

## Intent

Release v0.7.0: a deterministic `eta-chem` CLI whose `--json` output parses as ChemKit models and whose exit status names the model, with lazy imports, over the existing public API only; an agent CodeMode skill whose API reference is generated and cannot drift; and ruff as a pinned dev-only tool with one AST-proven restyle.

## 1. Introduction & Goals

**Problem.** Every ChemKit capability is reachable only from Python. A shell user or agent that wants one answer from one file (is this geometry sane, did this optimisation change the molecule) has no command, and an agent that should write one Python script against the SDK has no compact, trustworthy description of it.

**Solution.**
1. `eta-chem`, a thin command-line layer over the **existing public API only**: `validate`, `diff`, `align`, `scan dihedral`, `zmat convert`, `run`. No new science, error codes or chemistry file formats. With `--json` each command writes exactly one JSON document, and the exit status says which model it is (§5.3). The exit table plus the named models are the contract; the default text output is not (D-6).
2. `eta-chem --help` loads no numpy, pydantic, scipy, engine or RDKit code, on all three entry paths (R10).
3. `skills/eta-chemkit/SKILL.md` teaches one-script CodeMode use; `skills/eta-chemkit/API_REFERENCE.md` is generated from the live API and checked by a test (R11).
4. ruff as a pinned dev-only tool under TJ's ruling, with a dev-only licence-gate table and one mechanical, AST-proven restyle (R4, R12).

**Audience.** Agents running CodeMode workflows (`eta-skills`), shell users, and the v0.9.1/v0.9.2 migrations of Eta-RxnCat and Eta-TSOpt.

**What exists to build on** (v0.6.0, rechecked on `feature/v0.7.0-cli` at 62047bd by resolve):
- `ERROR_CODES`/`ErrorCode` has 56 members (`core/errors.py`), including `IO_ERROR`, `MISSING_OPTIONAL_BACKEND`, `INVALID_ZMATRIX`, `INVALID_SCAN_DEFINITION`, `INVALID_GEOMETRY_INPUT`, `INVALID_VALIDATION_INPUT`, `INVALID_RUNNER_INPUT`, `RUNTIME_ERROR`.
- `write_xyz(asset, path=None)` returns the XYZ text and, with `path`, writes it through `_write_atomic` (temp file, then `os.replace`: it always replaces; `core/io_xyz.py:320,366`).
- `scan_dihedral(asset, atoms, targets, *, mode="double", ...)`: `double` moves side A by -Δ/2 and side B by +Δ/2, `single` moves side B by Δ (`geom/ring_scan.py:742`, the shift applied at `:651`); targets are stored normalised to (-180, 180]; `_check_targets` raises `INVALID_GEOMETRY_INPUT` for target faults (`ring_scan.py:157`). "Double-ended" in this codebase names `build_double_ended_zmatrix` (`ring_scan.py:458`), a different thing.
- `RunnerContract.__init__(..., preflight_active_bonds=(), ...)` (`runners/contract.py:326`) checks the bonds itself and runs preflight itself; the process group is killed and scratch removed in a `finally` on every exit path (`contract.py:475-511`). `tests/_fake_engines.py` has `make_fake(directory, name, body)` for any `/bin/sh` body.
- `pyproject.toml`: `requires-python = ">=3.12"`; extras `cli`, `oin`, `rdkit` empty; `[dependency-groups] dev = ["pytest"]`; licence-gate tables `admit`, `lock-only`, `build-time`. The locked interpreter is CPython 3.12.16.
- HACF's pre-commit hook (`.agents/scripts/pre-commit`) runs `ruff check --force-exclude` and `ruff format --check --force-exclude` on **staged `.py` files only**, using `.venv/bin/ruff` when present, else ruff on PATH, else it skips. Non-`.py` commits are never linted (R4, hook).
- Suite parts (release-0.5.0 R18, release-0.6.0): see R20.

**Deviations from the handoff (`docs/handoff/v0.7.0.md`), each with its reason.**

| Handoff item | This mission | Why |
|---|---|---|
| "Typer CLI" | Typer behind the optional `[cli]` extra from slice 11 (TJ Q-1 A); slices 05-08 build on argparse first, behind the framework-neutral `COMMANDS` spec. | shellingham (ISC) needed TJ's word, given after the commands were under way (R23). |
| `scan dihedral ... [--double-ended]` | `--mode double\|single`, default `double`. | The SDK's parameter is `mode`; "double-ended" names a different builder here (R7). |
| `--start -180 --end 180 --step 15` gives both ends | 24 frames: the end target equal to the start modulo 360 is dropped. | No duplicate frame (R8). |
| "Every subcommand emits valid JSON when `--json` is passed" | Exits 0, 1, 3 and 4 carry JSON; exit 2 (usage), 70 (bug), 129/130/143 (signals) and 141 (closed pipe) carry none. | No usage error code exists and D-1 adds none; Q-A asks TJ. |
| `run <xtb\|mace\|uma\|pyscf>` | `mace` and `uma` return `MISSING_OPTIONAL_BACKEND`, exit 3. | No runner exists (D-3; TJ's open ASE item). |

## 2. Confidence Mandate

**Score: 9/10.** Every red-team finding has a recorded resolution (R1-R18) that names its rule, its code and its test; every command maps onto an existing function whose result round-trips through JSON; the lead's rulings fix the framework, the import budget, the JSON shapes and the ruff conditions. The point short of 10 is the external facts only a builder can measure: the ruff wheels' bundled crate sets on each platform (they did differ: R22 moved the ruff slices after slice 09 and Q-R is open for TJ; the CLI and skill slices do not depend on it), and the 120 s part budgets. Each is a stop for the lead, not an improvisation.

### Settled (the lead's rulings, quoted from `lead-rulings.md` and the resolve row; do not re-ask)

- **Q-1:** "letter to TJ; ISC is a licence exception beyond the project's MIT/Apache/BSD rule. Build as B (argparse) until TJ answers, with a framework-neutral command layer." **TJ answered A** (advisor row `qitem-20270101111639-f7bb527ec8509637`): shellingham (ISC) is allowed for that one package, only through the optional `[cli]` extra; use Typer (R23).
- **Q-2: A.** "Lazy core: `import eta_chemkit` loads no numpy or pydantic. The public names stay the same, through the existing _LAZY seam."
- **Q-3: A.** "The existing model per command, plus AlignOutput, ScanOutput and ZMatrixOutput."
- **Q-4: A.** "Double-ended by default, matching the SDK; the CLI flag mirrors it." (Named by R7.)
- **Q-5: A.** "--to-xyz reads the ZMatrixOutput JSON."
- **Q-6: A.** "Proven on Linux; recorded as unverified on macOS, with a check TJ can run. An FYI to TJ."
- **Q-7: A.** "Agent Skills frontmatter."
- **ruff first run:** "format plus safe fixes only, with the format step proven AST-identical." TJ's ruff ruling A (advisor row `qitem-20270101095705-6b162491b0601fa9`): dev-only, pinned, hashed in `uv.lock`, never shipped, bundled or imported; the gate lists it separately naming the 23 bundled crates (no release matches exactly; see Q-R and R22) and fails if ruff reaches the wheel or the runtime environment. The 23: 3 MPL-2.0 (colored, option-ext, version-ranges), 1 WTFPL (terminfo), 18 Unicode-3.0 (the icu_* / zerovec family), 1 Apache-2.0 WITH LLVM-exception (ar_archive_writer).
- **Lead direction on RT-01 to RT-04, RT-07, RT-08, RT-11** (resolve row `qitem-20270101100637-39b789eb0f9d190b`), applied in R1-R4, R7, R8, R11. Mediums and Lows: the red team's recommendation where given, otherwise the simplest fail-closed choice.
- **D-1..D-6** stand as drafted, amended by R1 (D-5), R7/R8 (Q-4), R17 (D-4). `ERROR_CODES` stays at 56.

### Questions for TJ (lettered; the default is built and is first)

- **Q-1 (answered A, R23).** shellingham (ISC) admitted for that package only, through `[cli]`; slice 11 swaps the front end to Typer.
- **Q-A (handoff criterion 2, new; from RT-06).** **A (built):** usage errors exit 2 with empty stdout even under `--json`; the criterion is read as "every run that reaches the command". **B:** a 57th code `USAGE_ERROR`, and exit 2 prints an `ErrorPayload` when `--json` is in argv (a new code, against D-1).
- **Q-6 (FYI).** macOS is unverified this release; slice 10 hands TJ a three-command check for a Mac.
- **Q-R (answered A, 01-01 11:03Z, advisor row `qitem-20270101110346-28e86d8b28d45694`, under TJ's tool-use rule).** Extend ruling A to 25 crates (`unicode-ident`, Unicode-3.0; `ruff_unicode_names2`, Unicode-DFS-2016) and pin ruff 0.17.8. Slice 01 records the proof line (ruff is not in the wheel, the repository or any required runtime dependency; the two crates live only inside the ruff binary). The ruff slices stay after 09 (R22).

## 3. Scope

### In scope
1. ruff pinned in the dev group, `[tool.ruff]` with the fixed rule set (R4), one restyle of `src/`, `tests/`, `tools/` proven by R4, `.git-blame-ignore-revs`, and the gate's dev-only table (R12).
2. `eta_chemkit/__init__.py`: core names lazy (Q-2 A) with R9's amendments.
3. `src/eta_chemkit/cli/`: `__init__.py`, `__main__.py`, `main.py` (argparse and the command spec), `_io.py` (standard-library I/O glue: path checks, exclusive writes, output emission), `_commands.py`, `models.py`; `[project.scripts] eta-chem = "eta_chemkit.cli.main:main"`; `python -m eta_chemkit.cli`.
4. `skills/eta-chemkit/SKILL.md`, `skills/eta-chemkit/API_REFERENCE.md`, `tools/gen_api_reference.py`.
5. `tests/test_cli.py`, `tests/test_api_reference.py`, extensions of `tests/test_lazy_exports.py` and `tests/test_licence_gate.py`.
6. README, CHANGELOG `[0.7.0]`, `docs/Living_Master_Plan.md` (working copy), `docs/ROADMAP.md`, `__version__ = "0.7.0"` with its pin (`tests/test_core_asset.py`).

### Out of scope (v0.7.0)
- Any new science, algorithm, error code, model field in `core`/`geom`/`validators`/`runners`/`logging`, or chemistry file format (D-1). The CLI models and the `ZMatrixOutput` JSON are CLI contract schemas (R13), not chemistry formats.
- Typer's tree in the base install (only under `[cli]`, R23).
- MACE/UMA runners, ASE, xtb tasks other than `opt`, PySCF tasks other than `energy`, PySCF `opt` (geomeTRIC, planned after v0.7.0).
- Any real-engine run (v0.5.0 Q-3 A). GPU.
- OIN-SMILES, `[oin]`, RDKit or SMILES commands. An MCP server or daemon. Windows. CI (v0.9.0). stdin input (R16). `py.typed` (R9).

## 4. User Stories (Atomic)

- **US1 (P0).** As a maintainer, I want ruff in the dev env under TJ's conditions. *Acceptance:* `ruff==<V>` in `[dependency-groups] dev` with its hashes in `uv.lock`; the slice proof records ruff's licence and the bundled crate list read from the SBOM of every ruff wheel `uv.lock` lists for Linux and macOS, each equal to the admitted set (Q-R); the gate's dev-only table and its tests per R12 pass; a dev-only package in `project.dependencies`, an extra, `uv export --no-dev --all-extras`, a wheel's `Requires-Dist` or file list, or a stale pin, fails the gate (one test each).
- **US2 (P0).** As a maintainer, I want the repository ruff-clean with no behaviour change. *Acceptance:* R4: the docstring-normalised AST of every changed file is identical before and after; the public-surface snapshot is identical; `ruff format --check` and `ruff check` exit 0 on `src tests tools`; every `ignore`/`per-file-ignores` entry is listed with its reason; parts 1-3 pass; `.git-blame-ignore-revs` names the restyle commit.
- **US3 (P0).** As a caller, I want `import eta_chemkit` cheap with the same public names. *Acceptance:* R9: in a subprocess `import eta_chemkit` loads none of `numpy`, `pydantic`, `eta_chemkit.core`; each of the 12 core names is the same object as `eta_chemkit.core.<module>.<name>`; `eta_chemkit.core` is reachable as an attribute after a bare `import eta_chemkit`; a resolved name is cached in the module globals; a top-level model pickles and unpickles, and `isinstance` holds across both import paths.
- **US4 (P0).** As a shell user, I want `eta-chem --help`, `--version` and each `<command> --help` to start without scientific libraries. *Acceptance:* R10's test, over the three entry paths, exit 0, with none of §5.5's prefixes in `sys.modules` and an environment baseline check.
- **US5 (P0).** As an agent, I want every fault as a stable exit code and, with `--json`, one parseable document. *Acceptance:* §5.3's table holds; R3's fault table holds row by row (each row one test); one parametrised test runs every command's success, negative and fault paths with `--json` and asserts stdout is exactly one line ending in `\n` that parses with the model the exit code names; no traceback on stdout ever.
- **US6 (P0).** As an agent, I want `eta-chem validate IN [--profile P] [--active-bond I,J]... [--json]` to give me `preflight`'s report. *Acceptance:* `--json` stdout equals `preflight(read_xyz(Path(IN)), P, active_bonds=...)` as a `ValidationReport`; exit 0 when `passed`, 1 when not; `ts_guess` without `--active-bond` and `--active-bond` without `ts_guess` give preflight's own code (`INVALID_VALIDATION_INPUT`), exit 3 (R6, R17).
- **US7 (P0).** As an agent, I want `eta-chem diff BEFORE AFTER [--json]`. *Acceptance:* stdout parses as `TopologyDiffResult` equal to `diff_topology(before, after)`; exit 1 iff `tier == "CHEMICALLY_CHANGED"`, else 0.
- **US8 (P0).** As an agent, I want `eta-chem zmat convert IN [--to-zmat|--to-xyz] [--json]` to round-trip. *Acceptance:* `--to-zmat --json` parses as `ZMatrixOutput` equal to `xyz_to_zmatrix(asset)` plus the asset's charge and multiplicity; `--to-xyz` on that file gives the asset `zmatrix_to_xyz` returns (`ChemicalAsset` with `--json`, XYZ text without); a malformed or non-`ZMatrixOutput` JSON input is `INVALID_ZMATRIX`, exit 3 (R3).
- **US9 (P0).** As an agent, I want `eta-chem align MOBILE REFERENCE [--out F] [--force] [--json]` that never loses or clobbers a file. *Acceptance:* stdout parses as `AlignOutput` equal to `kabsch_align(mobile, reference)`; `--out` writes `write_xyz(aligned)` and reads back equal; R1: an existing target without `--force` is `IO_ERROR`, exit 3, checked before computing, nothing written; the exclusive write refuses a target created after the check; a failed write after the result gives the model on stdout and exit 4.
- **US10 (P0).** As an agent, I want `eta-chem scan dihedral IN --atoms i,j,k,l --start S --end E --step D [--mode double|single] [--out-dir DIR] [--force] [--json]`. *Acceptance:* targets per R8 (`-180 180 15` gives 24); frames equal `scan_dihedral(asset, atoms, targets, mode=M)`; `--out-dir` per R1 (`frame_0000.xyz`..., stale frames refused); the CLI's own target faults are `INVALID_SCAN_DEFINITION`, the SDK's are passed through with their own codes; help and `SKILL.md` state `mode`'s meaning (R7).
- **US11 (P0).** As an agent, I want `eta-chem run ENGINE IN [options] [--json]` through the existing runners. *Acceptance:* with fakes, stdout parses as `CalculationRecord`; exit 0 iff `CONVERGED`, else 1; engine absent gives a `MISSING_OPTIONAL_BACKEND` record, exit 1; `mace`/`uma` give an `ErrorPayload` with `MISSING_OPTIONAL_BACKEND`, exit 3, before the input is read and with no process started (R5); R17's option rules; a failed `--out`/`--record` write after the run prints the record and exits 4 (R1).
- **US12 (P0).** As an agent, I want a terminated `eta-chem run` to leave no engine behind. *Acceptance:* R2: SIGTERM and SIGHUP mid-run with a sleeping fake exit 143 and 129, SIGINT 130; after each, the fake's process group is gone and its scratch directory removed; stdout empty.
- **US13 (P0).** As an agent author, I want `SKILL.md` to teach one-script CodeMode use with an example that runs. *Acceptance:* frontmatter `name: eta-chemkit` (lowercase-hyphenated, equal to the directory) and a non-empty `description`; exactly one `<!-- runnable-example -->` marker, directly before a fenced `python` block, which runs under pytest against a fixture and exits 0; every `eta_chemkit` name it imports resolves; it states R5's joint exit rule and R7's `mode` meaning (R18).
- **US14 (P0).** As an agent, I want `API_REFERENCE.md` to match the real API exactly. *Acceptance:* `tools/gen_api_reference.py --check` exits 0 on the locked env, the lowest-direct floor env and CPython 3.13 and 3.14 (R11); a test fails when a public name, signature, model field, `ERROR_CODES` entry or CLI option is added, removed or changed without regenerating.
- **US15 (P0).** As TJ, I want the release documented and versioned. *Acceptance:* `__version__ == "0.7.0"` and its pin; README and CHANGELOG checked claim by claim against code, including every limit and deviation this mission names; the Living Master Plan working copy ticks v0.7.0 and lists the open items (Q-1, Q-A, Q-6); ROADMAP updated; `git diff v0.6.0 -- docs/handoff` empty; the Q-6 Mac check is written for TJ.
- **US16 (P1).** As a user without the `[cli]` extra, I want `eta-chem` to tell me how to install it. *Acceptance:* with typer absent or failing to import, `eta-chem`, `python -m eta_chemkit.cli` and `main()` exit 3 with `MISSING_OPTIONAL_BACKEND` and `suggested_fix` naming `pip install 'eta-chemkit[cli]'`, as JSON on stdout when `--json` is in argv, else `[CODE] message` on stderr, `--help` and `--version` included; the base install (`uv export --frozen --no-dev --no-extras`) holds neither typer nor shellingham (R23).

## 5. Technical Specifications

### 5.1 Resolutions (one per red-team finding)

| R | Finding | Status | Resolution |
|---|---|---|---|
| R1 | RT-01 (high) | resolved (lead) | **Output safety.** (a) *Check first:* before any input is parsed into a computation or any engine starts, `_io.check_outputs` checks every target: `--out F`: parent exists, is a directory and is writable; `F` absent (by `lstat`, so a dangling symlink counts as present) unless `--force`; under `--force` an existing `F` must not be a directory. `--out-dir D`: an existing `D` is a writable directory; an absent `D` has an existing writable parent (created with `mkdir(exist_ok=False)` only after the result exists). `--record LOG`: parent exists and is writable; an existing `LOG` is a regular file (append-only, so `--force` does not apply). Any failure: `IO_ERROR`, exit 3, nothing computed, nothing written. (b) *Write exclusively:* without `--force`, `_io.write_new(path, text)` writes `text` (from `write_xyz(asset)`, path `None`) to a temp file `.{name}.{token}.tmp` created `O_CREAT\|O_EXCL` in the target's directory, then `os.link(temp, path)`, then unlinks the temp in a `finally`. `FileExistsError` is `IO_ERROR` ("exists"); any other `OSError`, including a filesystem without hard links, is `IO_ERROR` with no fallback to replacing. With `--force`: `write_xyz(asset, path)` (atomic replace). (c) *`--out-dir` with `--force`* (the simpler of the lead's two options): **refuse**; the directory may not hold any `frame_*.xyz` whose name is not one of this scan's names. Without `--force` it may hold no `frame_*.xyz` at all. Other files are ignored. Checked in (a), from the target count R8 computes before scanning. The CLI never deletes a file. (d) *After the result:* writes happen only once the result model exists (the whole scan, the run's record). If any requested write fails, the command still prints its model on stdout as it would have, each failed write is reported on stderr as `[CODE] message`, and the exit is **4**. Writes already done stay; stderr lists them. Each written XYZ is read back and compared equal (align, scan, run `--out`): the file's bytes equal the `write_xyz` text, and `read_xyz(file)` equals `read_xyz(text)`. |
| R2 | RT-02 (high) | resolved (lead) | **Signals.** `main()` installs SIGTERM and SIGHUP handlers (only inside `main`, restoring the previous handlers on return) that raise `_Terminated(signum)`, a `BaseException` subclass, so no `except Exception` swallows it and it propagates through the runner's `finally` (process group killed, scratch removed per ADR-0031). `main` catches it and exits `128 + signum` (143, 129), stdout empty, one stderr line. SIGINT stays `KeyboardInterrupt`, exit 130. Test: a fake made with `make_fake` whose body writes a ready marker and sleeps 60 s; `eta-chem run` in a subprocess; after the marker, send the signal; assert the exit code, that `os.killpg(pgid, 0)` raises `ProcessLookupError` within 5 s, and that the scratch root holds no directory (`run` has no scratch option; the subprocess gets `TMPDIR=tmp_path`, which the runner's default `tempfile.mkdtemp` honours, `contract.py:245,333`; if it does not, stop for the lead, never add an option). One case per signal. `tests/_fake_engines.py` is not edited. |
| R3 | RT-03 (high) | resolved (lead) | **No input or environment fault is exit 70.** Rule: an exception caused by the caller's input or environment maps to a named existing code (exit 3) or a stated exit; exit 70 is only an unexpected exception (a bug), traceback on stderr. Table, one test per row: (1) `--to-xyz` input that is not valid JSON or not a `ZMatrixOutput` (pydantic `ValidationError`) → `INVALID_ZMATRIX`, message from the first error's location and type, clipped to 200 characters, never echoing the input. (2) A path argument whose bytes are not valid UTF-8 (`os.fsencode(arg).decode("utf-8")` fails) → `IO_ERROR` before any use, the path shown as `os.fsencode(arg).decode("utf-8", "backslashreplace")`, so no lone surrogate ever reaches a model. (3) An input that is missing, not a regular file (`/dev/zero`, a FIFO, a directory) or larger than 64 MiB (by `stat`, before reading) → `IO_ERROR`. (4) An `OSError` in the CLI's own checks or writes before the result → `IO_ERROR`. (5) `MemoryError` → `RUNTIME_ERROR`, message "out of memory". (6) stdout: every byte written through `sys.stdout.buffer` as UTF-8, so the locale (`PYTHONIOENCODING=ascii`) never matters; stderr is reconfigured with `errors="backslashreplace"`. (7) `BrokenPipeError` on stdout: stdout is pointed at `os.devnull` (the Python documentation's recipe), no traceback, exit **141**. The test for (6) runs with `PYTHONIOENCODING=ascii` and a non-ASCII XYZ comment; for (7), `eta-chem ... --json \| head -c 10` equivalent through a closed pipe. |
| R4 | RT-04 (high) | resolved (lead) | **The restyle, its own slice (02), mechanical only.** *Config (slice 01, final):* `[tool.ruff]` `target-version = "py312"`, `line-length = 100`, `extend-exclude = [".agents", "docs", "spec", "missions", "lore", "skills"]`; `[tool.ruff.lint]` `select = ["E4", "E7", "E9", "F"]` (ruff's default set, the floor; no other rule is selected and none of the four is removed), `unfixable = ["F401"]`; `[tool.ruff.format]` defaults. *Steps:* (0) before any change, snapshot the public surface: for `eta_chemkit`, `.geom`, `.validators`, `.runners`, `.logging`, `.adapters`: `sorted(__all__)`, `sorted(dir(m))`, and for each `__all__` name the `inspect.signature` string of a callable, the `model_fields` names and annotations of a model, or the `repr` of a constant; the script and both outputs' sha256 go in the proof. (1) `ruff format src tests tools`; proof: for every changed `.py`, `ast.dump(ast.parse(src))` before and after are equal after each docstring (the first statement of a module, class or function when it is an expression of a `str` constant) is replaced by `" ".join(value.split())`; any other difference fails; files whose docstrings changed are listed, and the normalisation proves their change is whitespace only. (2) `ruff check --fix src tests tools` (safe fixes only; never `--unsafe-fixes`); each rule applied is listed with the files; the AST diff of each changed file is summarised. (3) What remains: each finding gets a `per-file-ignores` entry scoped to that file and code, listed in the proof with its reason, and in `NOTES.md`; no manual code edit. (4) The surface snapshot is identical. (5) Parts 1-3 pass. (6) A second commit adds `.git-blame-ignore-revs` naming the restyle commit's sha. *Hook:* the pre-commit hook lints only staged `.py` files with `--force-exclude`; slice 01 commits no `.py` file, so the restyle commit is the first one the hook lints, and it is clean by construction. Slices after the restyle (03 and 10 under R22's order) keep `ruff format --check` and `ruff check` at exit 0 on `src tests tools`; a later slice may **remove** an ignore it made unnecessary, never add one without listing it in its proof with a reason. |
| R5 | RT-05 (medium) | resolved | **Joint rule, documented.** For `run`, exit 1 means "the engine ran or could not be started; read `record.status` and `record.errors`" (this includes an absent xtb/pyscf: a `MISSING_OPTIONAL_BACKEND` record). Exit 3 with `MISSING_OPTIONAL_BACKEND` means no runner exists (`mace`, `uma`). The `mace`/`uma` refusal happens before any input is read or checked, so `run uma missing.xyz` gives the deferral, not `IO_ERROR`. §5.3, `SKILL.md` and the README state this. |
| R6 | RT-06 (medium) | resolved; Q-A to TJ | **Exit 2 is argv shape only:** an unknown option or command, a missing argument, a value that fails its type conversion (int, float, `I,J`, `i,j,k,l`), a value outside a literal `choices`, mutually exclusive options given together (`--to-zmat`/`--to-xyz`, `--profile`/`--no-preflight`, `--no-preflight`/`--active-bond`), and an engine-only option given to the other engine. `run --task` is a free string (no `choices`), so another task reaches the runner's `INVALID_RUNNER_INPUT`, exit 3. Everything about values the API judges (ranges, profile/active-bond compatibility, index validity) is the API's code, exit 3. Exit 2 prints usage on stderr and nothing on stdout, also under `--json` (Q-A A). |
| R7 | RT-07 (medium) | resolved (lead) | **Name it by the SDK.** `scan dihedral --mode double\|single`, default `double`, passed as `scan_dihedral(..., mode=M)`. Help text, `SKILL.md` and README: "`double`: side A (atoms on i's side) rotates by -Δ/2 and side B by +Δ/2; `single`: only side B rotates by Δ. This is the SDK's `mode`, not the double-ended Z-matrix builder." No `--double-ended` flag. |
| R8 | RT-08 (medium) | resolved (lead) | **Targets.** `S`, `E`, `D` finite; `D != 0`; `E - S` zero or of the sign of `D`; `n = floor((E - S) / D + 1e-9) + 1`; targets `S + k*D`, `k = 0..n-1`. Then, with `norm(x)` mapping into (-180, 180] as the SDK does: if `n > 1` and `norm(last) == norm(first)` within 1e-9, the last target is dropped (no duplicate endpoint frame; `-180 180 15` gives 24 frames). Any other repeat among the normalised targets (a span over 360°) is refused. `n` (after the drop) above **1,000** is refused. All of these are the CLI's own checks → `INVALID_SCAN_DEFINITION`, exit 3, before scanning and before `--out-dir` is touched. Faults the SDK raises (`INVALID_ATOM_INDEX` for atoms, `INVALID_GEOMETRY_INPUT` for targets or mode) pass through with their own codes; tests assert each side's code. Frame files are `frame_{k:04d}.xyz`. |
| R9 | RT-09 (medium) | resolved | **Lazy core, amended.** In `eta_chemkit/__init__.py`: the 12 core names join `_LAZY`; `"core"` is added as a lazy submodule entry so `eta_chemkit.core` resolves after a bare `import eta_chemkit`; `__getattr__` caches the resolved object in `globals()`; an `if TYPE_CHECKING:` block imports every lazy name for type checkers and ruff (no run-time cost). `__all__`, `__dir__` and eager `__version__` unchanged. `py.typed` is not added (a packaging claim; out of scope). `tests/test_lazy_exports.py` gains US3's checks (subprocess for the import checks). The CHANGELOG states that an import fault in `core` now surfaces at first attribute access. |
| R10 | RT-10 (medium) | resolved | **Budget on three entry paths.** Each in its own subprocess (`sys.executable -I`): `eta_chemkit.cli.main.main(argv)`; `runpy.run_module("eta_chemkit.cli", run_name="__main__")` with `sys.argv` set; and the installed `console_scripts` entry point `eta-chem` loaded through `importlib.metadata.entry_points`. For `--help`, `--version` and each subcommand's `--help` (including `scan dihedral --help`), catching `SystemExit(0)`; each writes `sorted(sys.modules)` to a temp file, never stdout. A baseline subprocess `-I -c pass` records its modules first; if the baseline holds a forbidden prefix the test fails with "environment preloads X", not as a CLI failure. `choices` (profiles, engines, modes) are literals in `main.py`; a separate test (which may import chemistry) asserts they equal `validators.PROFILES`, the runner engines, and `("double", "single")`. |
| R11 | RT-11 (medium) | resolved (lead) | **Reference stable across interpreters and floors.** The generator never uses `str(inspect.signature(...))` or pydantic reprs: it renders parameters from `inspect.signature` (names, kinds, defaults) and annotations from `typing.get_type_hints(include_extras=True)` through its own formatter (builtins and `typing` constructs by name, classes by `__qualname__`, `X \| None` for optionals, `Literal[...]` by values, sorted for sets), and defaults through its own formatter (None, bool, int, float `repr`, str `repr`, tuples, enums as `Enum.NAME`); any other value, or any rendering containing `0x`, makes the generator exit 2 naming the object. The CLI section is rendered from `main.py`'s framework-neutral command spec (R14), never from argparse's private attributes. **The project's Python range is CPython 3.12, 3.13 and 3.14** (`requires-python` stays `>=3.12`; 3.14 is the newest minor this release claims, and the README says "tested on 3.12-3.14"). `--check` and `tests/test_api_reference.py` must exit 0 on the locked env (3.12), on the ADR-0004 lowest-direct floor env (the "CI floor"; there is no CI until v0.9.0), and on 3.13 and 3.14 envs built in a scratch directory outside the repository from `uv export --frozen`; `uv.lock` and `.venv` unchanged. Interpreters come from `uv python` (CPython, PSF-2.0); any package version not in `uv.lock` has its licence read and recorded first. |
| R12 | RT-12 (medium) | resolved | **Dev-only gate, stated checks.** `[[tool.eta-chemkit.licence-gate.dev-only]]`, one entry: `package`, `version`, `licence = "MIT"`, `bundled = [{crate, licence}, ...]` (the admitted set of Q-R), `decision`. `tools/licence_gate.py` passes a dev-only package only when: (1) `uv.lock` holds it at exactly `version`; (2) it is reachable only from `[dependency-groups]`; (3) it is absent from `project.dependencies` and every `optional-dependencies` extra; (4) it is absent from `uv export --frozen --no-dev --all-extras` (this is "the runtime environment", defined); (5) under `--wheel`, absent from the wheel's `Requires-Dist` and file list; (6) when installed in the env the gate runs in, the crate list in its `dist-info` SBOM equals `bundled` (names and licences). A stale entry (not locked, or another version) fails. One failing test per check. **Platforms:** slice 01 reads, as metadata only (the SBOM file inside each wheel, nothing else), the SBOM of every ruff wheel `uv.lock` lists for Linux x86_64/aarch64 and macOS x86_64/arm64; any crate set that differs from the admitted set (Q-R) stops the slice and the lead asks TJ. The `allowed` list does not widen. |
| R13 | RT-13 (low) | resolved | **Contract schemas counted.** The `--json` contract is the five API models (`ValidationReport`, `TopologyDiffResult`, `CalculationRecord`, `ChemicalAsset`, `ErrorPayload`) plus three CLI models (`AlignOutput`, `ScanOutput`, `ZMatrixOutput`); `ZMatrixOutput` is also `--to-xyz`'s input. Q-3 A adds three schemas; B would have added one. The CHANGELOG names all eight as candidates for TJ's v1.0.0 freeze list (FYI). |
| R14 | RT-14 (low) | resolved | **Swap checklist for Q-1 A (built by slice 11, R23).** `main.py` exposes `COMMANDS`, a tuple of frozen dataclasses (command path, arguments, options with type, default, choices, help), read by both the argparse builder and the generator. Swapping to Typer then touches `main.py`'s builder, `pyproject.toml` (`[cli]`, dev group), the gate table (the ISC admit), and `uv.lock`; `API_REFERENCE.md` changes only if the spec changes. Before the swap: re-read §5.6's licence fields for the versions that land and for the lowest-direct resolution; any new dependency stops the swap for TJ. US-10 of the draft (missing extra) is added then. |
| R15 | RT-15 (low) | resolved | **Audit set from the diff.** The ledger has 19 nodes (`frozen` included). Slice 02's audit set is `hypergraph_updater.py --from-diff` over the restyle commit, reconciled node by node in one audit pass with a per-node checklist (mechanical change only). |
| R16 | RT-16 (low) | resolved | **Paths.** No stdin: `-` is an ordinary path name. `--` ends options (argparse). Messages show a path as given on the command line (never `abspath`/`resolve`). `--force` on a symlinked `--out` replaces the link, never writes through it; without `--force` a symlink (even dangling) counts as an existing target. R3 (3)'s 64 MiB ceiling is the input size NFR. README states all four. |
| R17 | RT-17 (low) | resolved | **Active bonds.** `validate --active-bond I,J` → `preflight(..., active_bonds=...)`. `run --active-bond I,J` → the runner's `preflight_active_bonds=` constructor argument (the draft's name was wrong). `run --no-preflight --active-bond` and `--profile` with `--no-preflight` are usage errors (exit 2, R6). `run --profile organic --active-bond 0,1`: the runner's own check decides (its code, exit 3); the test asserts the code the runner raises (`contract.py:355` region). |
| R18 | RT-18 (low) | resolved | **Skill checks.** Exactly one `<!-- runnable-example -->` line directly before a fenced `python` block; zero or more than one fails the test. Frontmatter: `name` matches `^[a-z0-9]+(-[a-z0-9]+)*$`, equals the directory name `eta-chemkit`; `description` non-empty, at most 1,024 characters; tested. |
| R19 | draft §3, RT §3 | resolved | **Lint scope.** ruff covers `src tests tools` only; `skills/` (including the example block) and generated `API_REFERENCE.md` are excluded (R4 config). The example block is executed by the test, not linted. |
| R20 | lead direction | resolved | **Lane runs, never the whole suite.** Each part runs separately as `timeout -s KILL 120 /usr/bin/time -v uv run pytest <part> -q` through the host heavy-job lane; the proof records counts, wall time and max RSS. Part 1: `tests/test_geom_transforms.py tests/test_geom_graph.py tests/test_zmatrix_ring_scan.py`. Part 2: `tests/test_bond_rules.py tests/test_bond_rules_tsopt.py tests/test_core_asset.py tests/test_core_elements.py tests/test_element_data_quantities.py tests/test_formal_charges.py tests/test_graph_key.py tests/test_isomorphism.py tests/test_lazy_exports.py tests/test_licence_gate.py tests/test_preflight_valence.py tests/test_preflight_validator.py tests/test_scan_fixtures.py tests/test_topology_diff.py tests/test_topology_stereo.py tests/rdkit_check` (plus `tests/test_api_reference.py` from slice 09). Part 3: `tests/test_records.py tests/test_runner_contract.py tests/test_runners.py tests/test_adapters.py`. `tests/test_cli.py` joins part 3 only if part 3 with it measures under 30 s; otherwise it is part 4 alone. Slice 05 measures and records the choice; later slices use it. A part killed at 120 s is a stop for the lead. |
| R21 | draft §5.2 | resolved; amended by R23 | **Dev group.** Under Q-1 B `[cli]` was empty and the dev group did not self-reference it. Under Q-1 A (slice 11): `cli = ["typer>=0.35.0"]`, and the dev group installs it as `eta-chemkit[cli]`; if uv refuses the self-reference, the typer pin is duplicated in the dev group and a test asserts the two strings are equal. `uv run pytest tests/test_cli.py` passes after a plain `uv sync`. |
| R22 | replan (builder stops `qitem-20270101102304-a77a5b49`, `qitem-20270101102934-66fdd4ae`; lead ruling 10:30Z in `NOTES.md`) | replanned; Q-R to TJ | **The ruff slices move after slice 09.** No ruff release carries exactly TJ's 23 non-safe crates: every release with an SBOM (0.15.13-0.17.8) adds `unicode-ident` ((MIT OR Apache-2.0) AND Unicode-3.0) and a `unicode_names2` crate ((MIT OR Apache-2.0) AND Unicode-DFS-2016); older wheels ship no SBOM and cannot be verified. Nothing is pinned. New chain: 04 → 05 → 06 → 07 → 08 → 09 → 01 → 02 → 03 → 10. 04 depends on nothing; 01 on 09; 10 on 03 (on 09 under Q-R B). Slices 04-09 run without ruff and drop the ruff commands from their oracles; slice 02's restyle then also covers the CLI, the generator and their tests, and must leave `API_REFERENCE.md` byte-unchanged. Under Q-R A, 01-03 run with 0.17.8 and the 25-crate set; under B, a further replan closes 01-03 as deferred (`hyper_scope.py slice close`), marks US1 and US2 deferred, and slice 10 states ruff is not used. R4 and R12 stand, with "TJ's 23" read as the admitted set of Q-R. |
| R23 | replan (TJ Q-1 = A, advisor row `qitem-20270101111639-f7bb527ec8509637`; lead plan 11:17Z in `NOTES.md`) | replanned | **Add slice 11-typer-swap (OPR.0.7.0.11) after 08; 09 depends on 11.** Slices 05-08 stay on argparse (07 and 08 unchanged); 11 swaps the whole front end once all six commands exist, so `SKILL.md` and `API_REFERENCE.md` (slice 09) describe the final CLI. R14's checklist is the content: licence-read typer's tree first (§5.6), `[cli] = ["typer>=0.35.0"]` pinned in `uv.lock`, the package-scoped shellingham ISC admit, the base install typer-free, Typer built from `COMMANDS` through its public API only, run in non-standalone mode so `main` keeps every exit of §5.3 (2 with empty stdout under `--json`, 141 on every stdout path including help and version, 130/143/129). **Missing extra:** without typer (absent, or its import raising anything), `main` writes `MISSING_OPTIONAL_BACKEND` as an `ErrorPayload` (JSON on stdout under `--json`, else `[CODE] message` on stderr) with `suggested_fix` `pip install 'eta-chemkit[cli]'`, exit 3: RT-05's one shape and code for "no backend" (R5). `python -m eta_chemkit.cli` behaves identically; no argparse fallback (two front ends would be two contracts to pin). **Import budget:** the §5.5 forbidden list is unchanged; typer, its vendored click, rich, markdown_it, mdurl, pygments and shellingham are allowed. Rich's cost is accepted (a text library; the budget is module-based): slice 11 records `-X importtime` and wall time for `--help` before and after, as information. **Tests:** `tests/test_cli.py` passes unchanged except assertions on usage or help text format, each listed in the proof; a behaviour Typer cannot keep is a stop for the lead, and argparse stays. Part 3 includes `tests/test_cli.py` (slice 05's measurement). |

**Seed deviations (replan R22).**

| Slice | Change |
|---|---|
| OPR.0.7.0.1 | depends on OPR.0.7.0.9 (was none); crate check against the admitted set (Q-R); `<V>` is 0.17.8 under Q-R A; stays blocked until TJ answers. |
| OPR.0.7.0.2 | also restyles the CLI, the generator and their tests; step 0 snapshots `eta_chemkit.cli` too; `API_REFERENCE.md` byte-unchanged and `--check` exit 0; oracle adds `tests/test_cli.py`, `tests/test_api_reference.py` in part 2, and `--check`. |
| OPR.0.7.0.3 | the dev-only entry's `bundled` is the admitted set (Q-R). |
| OPR.0.7.0.4 | depends on nothing (was OPR.0.7.0.3); v0.6.0 counts as its baseline; ruff commands dropped. |
| OPR.0.7.0.5-9 | ruff commands dropped from oracles, plans and proofs; the hook's "ruff not found" noted as expected. |
| OPR.0.7.0.10 | depends on OPR.0.7.0.3 (was OPR.0.7.0.9); ruff commands moved out of the oracle into item 7's Q-R branch (A or B); item 8 records TJ's versioning rule from the lead's notes. |
| OPR.0.7.0.11 | new (R23): the Typer swap, depends on OPR.0.7.0.8. |
| OPR.0.7.0.9 | depends on OPR.0.7.0.11 (was OPR.0.7.0.8); the skill and reference describe the Typer CLI and `SKILL.md` gives the `[cli]` install line (R23). |
| OPR.0.7.0.10 | README install line for `[cli]`, CHANGELOG (Typer behind `[cli]`, the shellingham ISC admit, US16), the gate table; Q-1 and Q-R recorded as answered A (R23). |

### 5.2 Architecture

```
eta-chem / python -m eta_chemkit.cli ──> cli.main   (argparse + COMMANDS spec + exit mapping; stdlib only at module level)
                                            │ lazily, inside dispatch
                                            v
                                         cli._commands (one function per command: inputs -> (model, exit_code, writes); raises ChemKitError; never prints)
                                            │ imports inside each function       cli._io (stdlib: path checks, write_new, emit)
                                            v
                                         core · geom · validators · runners · logging (unchanged public API)
                                         cli.models (AlignOutput, ScanOutput, ZMatrixOutput: FrozenModel, lazy-exported from cli/__init__)
```

- `_commands` returns the model, the exit code (0 or 1) and the pending writes; `main` runs R1 (a) before calling it and (b)-(d) after, then emits. Tests drive `_commands` directly and `main` through all entry paths.
- Inputs are passed to `read_xyz` as `pathlib.Path`, never `str` (a `str` with a newline is XYZ text).
- `--json`: exactly one line, `model.model_dump_json()` + `\n`, UTF-8 bytes to stdout (R3 (6)); everything else to stderr.

### 5.3 Commands and exit codes

| Command | API call | `--json` model | Exit |
|---|---|---|---|
| `validate IN [--profile organic\|organometallic\|ts_guess] [--active-bond I,J]...` | `preflight(read_xyz(IN), profile, active_bonds=...)` | `ValidationReport` | 0 passed, 1 not |
| `diff BEFORE AFTER` | `diff_topology(read_xyz(BEFORE), read_xyz(AFTER))` | `TopologyDiffResult` | 1 iff `CHEMICALLY_CHANGED`, else 0 |
| `align MOBILE REFERENCE [--out F] [--force]` | `kabsch_align`; `write_xyz` per R1 | `AlignOutput` | 0 (4 on a failed write) |
| `scan dihedral IN --atoms i,j,k,l --start S --end E --step D [--mode double\|single] [--out-dir DIR] [--force]` | `scan_dihedral(asset, atoms, targets, mode=M)`; R8 targets; R1 writes | `ScanOutput` | 0 (4 on a failed write) |
| `zmat convert IN [--to-zmat\|--to-xyz]` (default `--to-zmat`) | `xyz_to_zmatrix(read_xyz(IN))` / `zmatrix_to_xyz(rows, charge, multiplicity)` from a `ZMatrixOutput` file | `ZMatrixOutput` / `ChemicalAsset` | 0 |
| `run ENGINE IN [--task T] [--executable P] [--python P] [--profile P\|--no-preflight] [--active-bond I,J]... [--timeout S] [--threads N] [--gfn N] [--opt-level L] [--method M] [--basis B] [--xc X] [--record LOG.jsonl] [--out F] [--force]` | `XtbRunner(...)`/`PyscfRunner(...).run(asset, task)`; `append_jsonl`; `write_xyz(record.output_asset)` per R1 | `CalculationRecord` | 0 iff `CONVERGED`, else 1 (4 on a failed write) |

`--version` prints `eta_chemkit.__version__` and loads no chemistry. `validate`'s default `--profile` is `organic`, `preflight`'s own default (`validators/preflight.py:429`). `run`: default task `opt` (xtb), `energy` (pyscf); another task reaches the runner's `INVALID_RUNNER_INPUT`; `--executable`/`--python` are passed through unchanged, the CLI adds no lookup of its own (ADR-0033; a test passes a bad path and asserts the runner's own outcome); preflight defaults to `organic` as the runner does (ADR-0034); `--out` writes `output_asset` only when the record has one (else stderr says so, exit unaffected). Default text output per draft D-6 (not a contract).

| Exit | Meaning | stdout with `--json` | stdout without |
|---|---|---|---|
| 0 | ran; the result is good | the command's model | text |
| 1 | ran; the result says no (`validate` not passed, `diff` CHEMICALLY_CHANGED, `run` not CONVERGED: read `status` and `errors`) | the command's model | text |
| 2 | usage error (R6) | empty; usage on stderr | empty |
| 3 | a `ChemKitError` or an R3 input/environment fault; `MISSING_OPTIONAL_BACKEND` for `mace`/`uma` (R5) | `ErrorPayload` | empty; `[CODE] message` on stderr |
| 4 | ran; the model is complete but a requested write failed (R1 (d)) | the command's model | text; `[CODE] message` per failed write on stderr |
| 70 | unexpected exception (a bug) | empty; traceback on stderr | empty |
| 129 / 143 | SIGHUP / SIGTERM (R2); the runner's group is killed | empty | empty |
| 130 | SIGINT | empty | empty |
| 141 | stdout closed by the reader (R3 (7)) | — | — |

An agent reads the exit code first: 0, 1 or 4, parse the command's model (and for 4 read stderr); 3, parse `ErrorPayload`; anything else, read stderr.

`eta_chemkit.cli.models`, each a `FrozenModel` built only from existing models: `AlignOutput(aligned: ChemicalAsset, result: AlignmentResult)`, `ScanOutput(frames: tuple[ScanFrame, ...])`, `ZMatrixOutput(rows: tuple[ZMatrixRow, ...], charge: int, multiplicity: int)`.

### 5.4 Verified facts for builders (do not re-derive)

argparse writes usage to stderr; the runner sends child stdout and stderr to captured files (`contract.py:490-492`); Python `warnings` go to stderr. So with `--json` nothing but the emitted document reaches stdout unless CLI code prints; a single parametrised test guards it (US5).

### 5.5 The import budget

Forbidden after `--help`/`--version`/each `<cmd> --help` (a key equal to `name` or starting `name.`): `numpy`, `pydantic`, `pydantic_core`, `scipy`, `rdkit`, `eta_chemkit.core`, `eta_chemkit.geom`, `eta_chemkit.validators`, `eta_chemkit.runners`, `eta_chemkit.logging`, `eta_chemkit.adapters`, `eta_chemkit.cli._commands`, `eta_chemkit.cli.models`. Three entry paths and the baseline per R10.

### 5.6 Licence record

No package enters the base install. Slice 01 records ruff per R12 (package, version, licence, how read, and the crate list per platform wheel). Slice 09 records any interpreter or package version it fetches for R11's runs that is not in `uv.lock`. Slice 11 records typer's tree (R14, R23). The draft's read of 2027-01-01 (metadata and LICENSE files only, a scratch venv outside the repository; Python 3.12, linux and macos the same set), copied here as the reference the builder re-reads for the versions that land:

| Package | Version | Licence | How read | Gate |
|---|---|---|---|---|
| typer | 0.35.0 | MIT | `License-Expression: MIT`; `dist-info/licenses/LICENSE` | pass |
| (click, vendored in typer as `typer/_click/`) | — | BSD-3-Clause (Pallets) | `typer/_click/LICENSE.txt`, three numbered clauses | not a separate dist |
| annotated-doc | 0.0.7 | MIT | `License-Expression: MIT`; LICENSE | pass |
| rich | 15.0.0 | MIT | `License: MIT`, classifier MIT; LICENSE | pass |
| markdown-it-py | 4.4.0 | MIT | classifier MIT; LICENSE, LICENSE.markdown-it | pass |
| mdurl | 0.1.2 | MIT | classifier MIT; LICENSE | pass |
| pygments | 2.21.1 | BSD-2-Clause | `License-Expression: BSD-2-Clause`; LICENSE | pass |
| shellingham | 1.5.4 | ISC | `License: ISC License`, classifier `ISC License (ISCL)`; LICENSE (ISC permission notice) | pass by TJ's package-scoped admit (Q-1 A) |
| pydantic, pydantic-core, annotated-types, typing-inspection, typing-extensions | locked | as today | already in `uv.lock` | pass (typing-extensions by its admit) |
| colorama (Windows only) | 0.4.6 | BSD-3-Clause | existing `lock-only` entry | pass if the locked version is unchanged |

typer's `Requires-Dist` (as read): pydantic>=2.5.3, shellingham>=1.3.0, rich>=13.8.0, annotated-doc>=0.0.2, typing-extensions (<3.13), colorama (Windows). A required dependency outside this table stops slice 11 for the lead.

### 5.7 Skill files

`SKILL.md` (hand-written, about one page): when to use ChemKit; "write one Python script that imports `eta_chemkit`; do not chain `eta-chem` calls"; the import map; faults (`ChemKitError.payload`, an `ErrorPayload`); 0-based indices; engines external, never auto-installed; R5's joint exit rule; R7's `mode` meaning; the marked example (R18: read two XYZ files, `preflight`, `kabsch_align`, `diff_topology`, print JSON); a pointer to `eta-chem`. `API_REFERENCE.md` generated by `tools/gen_api_reference.py` (stdlib plus `eta_chemkit`, deterministic, no timestamps) per draft §5.7 and R11: each public module's `__all__` sorted; callables, model fields, constants (`TASKS`, `PROFILES`, `TIERS`, `STATUSES`, `BOND_RULES` keys); first docstring line; every `ERROR_CODES` entry; the CLI from `COMMANDS`. `--check` exits 1 on any difference.

### 5.8 Blast radius

Ledger: 19 nodes. Changed: `eta_chemkit` (`__init__.py`, `pyproject.toml`, `uv.lock`, gate, tests, docs); every node's files by slice 02's restyle only (R15). New nodes (proposed; created by the builder's `hypergraph_updater.py`, never by hand): `cli` (Module, `member_of: eta_chemkit`, `depends_on: core, geom, validators, runners, logging`; `src/eta_chemkit/cli/**`, `tests/test_cli.py`) and `agent_skill` (Module, `depends_on: eta_chemkit, cli`; `skills/eta-chemkit/**`, `tools/gen_api_reference.py`, `tests/test_api_reference.py`). Read-only users: `core`, `geom`, `validators`, `runners`, `logging`, `adapters`; any non-restyle change a slice finds it needs there is a stop for the lead.

### 5.9 Older-test edits (exhaustive)

Slice 02's restyle (mechanical, R4); `tests/test_lazy_exports.py` and `tests/test_licence_gate.py` gain tests (additions only); slice 10 moves the version pin in `tests/test_core_asset.py` to `"0.7.0"`. Any other edit to an older test is a stop for the lead.

### 5.10 Execution checklist (slice order)

Execution order after replans R22 and R23 (slice ids and directories unchanged; `depends_on` carries the chain):

1. **04-lazy-core** (no dependency): Q-2 A with R9.
2. **05-cli-shell:** `cli/` skeleton, `COMMANDS`, argparse, `--help`/`--version`, `_io` (R3 rules, emission, exit mapping), R10 budget, `[project.scripts]`, R20 part 3/4 measurement.
3. **06-cli-read:** `validate`, `diff`, `zmat convert`, `ZMatrixOutput`.
4. **07-cli-write:** `align`, `scan dihedral`, R1 writes, R7, R8, `AlignOutput`, `ScanOutput`.
5. **08-cli-run:** `run`, R2, R5, R17, R1 post-run writes.
6. **11-typer-swap** (after 08; R23): licence-read typer's tree, `[cli]` = typer, the shellingham admit, the Typer front end from `COMMANDS`, the missing-extra error (US16), every audited behaviour kept.
7. **09-skill** (after 11): `SKILL.md`, the generator, `API_REFERENCE.md`, `tests/test_api_reference.py`, R11 runs, R18.
8. **01-ruff-pin** (after 09; Q-R A: ruff 0.17.8, the 25-crate set): ruff in the dev group and `uv.lock`, the R12 platform SBOM record against the admitted set, `[tool.ruff]` per R4. No `.py` file changes.
9. **02-restyle:** R4 steps (0)-(6), now also over `src/eta_chemkit/cli/`, `tools/gen_api_reference.py`, `tests/test_cli.py` and `tests/test_api_reference.py`; R15 audit set. Mechanical only.
10. **03-ruff-gate:** the dev-only table and gate checks R12 (1)-(6), tests.
11. **10-release** (after 03, or after 09 under Q-R B): version, README, CHANGELOG, Living Master Plan, ROADMAP, Q-6 check, the Q-R branch, the versioning rule, all parts through the lane, the lowest-direct floor run, the wheel gate.

Per slice, each gate command: the slice's parts per R20; `uv run python -I tools/licence_gate.py`; from slice 09, `uv run python -I tools/gen_api_reference.py --check`; from slice 02 (after the restyle, Q-R A only), `uv run ruff format --check src tests tools` and `uv run ruff check src tests tools`; `python3 .agents/scripts/hyper_ledger.py validate` after audit. Slices 04-09 run with no ruff installed: the pre-commit hook's "ruff not found" skip is expected.

## 6. Negative Constraints

- **DO NOT** read any dependency's code before its licence is confirmed safe; shellingham's code is not read under any answer to Q-1.
- **DO NOT** add a dependency to the base install; typer and its tree live only in `[cli]` (and the dev group that installs it).
- **DO NOT** add science, error codes, model fields or chemistry file formats to `core`, `geom`, `validators`, `runners`, `logging` or `adapters`.
- **DO NOT** import numpy, pydantic or any `eta_chemkit` subpackage at module level in `cli/main.py`, `cli/_io.py` or `cli/__init__.py`.
- **DO NOT** fall back from one engine to another, or from a missing engine to anything; **DO NOT** fall back from an exclusive write to a replacing one.
- **DO NOT** print anything but the one JSON document on stdout under `--json`; **DO NOT** let an input or environment fault reach exit 70.
- **DO NOT** overwrite a file without `--force`, and **DO NOT** delete any file the CLI did not create as its own temp file.
- **DO NOT** hand-edit `API_REFERENCE.md`.
- **DO NOT** let ruff reach `dependencies`, an extra, a wheel, the no-dev export or `src/` imports; **DO NOT** run `--unsafe-fixes`; **DO NOT** make a manual code edit in the restyle; **DO NOT** restyle `.agents/`, `docs/`, spec, mission, lore or skill files.
- **DO NOT** run the whole suite in one command; run parts (R20).
- **DO NOT** run a real engine, bundle engine code, or import ASE.
- **DO NOT** read or reference `Eta_Scripts`, OIN-SMILES or any `oin-*` path; **DO NOT** edit `docs/handoff/`.
- **DO NOT** use `git commit --no-verify`.

## 7. Risks & Mitigation

| Risk | Mitigation |
|---|---|
| TJ refuses ISC or answers late. | argparse built (Q-1 B); R14 swap checklist. |
| Lazy core changes when an import fault surfaces. | R9 tests all 12 names, `eta_chemkit.core`, pickling and `isinstance`; CHANGELOG states it. |
| SIGTERM orphans an engine. | R2 handlers and test. |
| Overwrite race, or a lost record after an hour's run. | R1 exclusive writes and exit 4 with the record on stdout. |
| The restyle proof stalls on docstrings, or hides a change. | R4 docstring-normalised compare, surface snapshot, fixed rule set, listed ignores. |
| `--check` differs by interpreter or floor. | R11 own formatter, four-environment run. |
| A ruff wheel bundles other crates on another platform. | R12 per-platform SBOM read; a difference stops for TJ; gate checks the installed SBOM. |
| No ruff release matches TJ's 23 (happened, R22). | Ruff slices moved after 09; Q-R to TJ; under B they close as deferred and the release ships without ruff. |
| A part exceeds 120 s. | R20: a stop for the lead; part 4 for `test_cli.py` if part 3 would pass 30 s. |
| macOS unverified. | Q-6 A; the Mac check for TJ; v0.9.0 CI. |

## 8. Success Metrics

- `uv run pytest tests/test_cli.py` passes after a plain `uv sync` (handoff criterion 1).
- For every subcommand, the `--json` output of its success, negative, fault and failed-write paths parses with the model §5.3 names (criterion 2, under Q-A A).
- `eta-chem --help` exits 0 on Linux with §5.5's modules absent on all three entry paths (criterion 3; macOS per Q-6).
- The SIGTERM/SIGHUP/SIGINT no-orphan tests pass (R2).
- The restyle's docstring-normalised AST compare and public-surface snapshot are identical (R4).
- `tools/gen_api_reference.py --check` exits 0 on 3.12 (locked), the floor env, 3.13 and 3.14 (R11).
- `tools/licence_gate.py` exits 0, and with `--wheel` on the built wheel; `ERROR_CODES` count 56; under Q-R A, ruff pinned dev-only with its gate entry and `ruff format --check` and `ruff check` exit 0; under Q-R B, no ruff and the release says so.
- Parts 1-3 (and 4 if made) pass through the lane under 120 s each; files under `core`, `geom`, `validators`, `runners`, `logging`, `adapters` change only by the restyle.

## Slices

<!-- BEGIN HACF GENERATED: slices -->
| id | slice | intent |
|---|---|---|
| OPR.0.7.0.1 | slices/01-ruff-pin | Pin ruff in the dev dependency group with its hashes in uv.lock, record its licence and the bundled crate list of every Linux and macOS ruff wheel the lock lists (each equal to the set TJ admits, or stop), and add mission R4's final [tool.ruff] configuration, changing no .py file. |
| OPR.0.7.0.2 | slices/02-restyle | Restyle src/, tests/ and tools/ with ruff format and safe fixes only, proven mechanical by mission R4 (docstring-normalised AST identity, an identical public-surface snapshot, listed rules and per-file ignores, parts 1-3 green), then name the commit in .git-blame-ignore-revs, audited node by node. |
| OPR.0.7.0.3 | slices/03-ruff-gate | Add the licence gate's dev-only table with ruff's entry and mission R12's six checks in tools/licence_gate.py, each with a passing case and a failing test, so ruff can never reach the runtime environment, an extra or a wheel, and a version bump cannot pass without its crate list. |
| OPR.0.7.0.4 | slices/04-lazy-core | Make the 12 core names of eta_chemkit/__init__.py lazy through the existing _LAZY seam (Q-2 A) with mission R9's amendments, so import eta_chemkit loads no numpy, pydantic or eta_chemkit.core while every public name resolves to the same object. |
| OPR.0.7.0.5 | slices/05-cli-shell | Create eta_chemkit.cli with an argparse front end built from a framework-neutral COMMANDS spec, --help/--version, mission R3's _io rules and section 5.3's exit mapping, the console script and python -m entry, and R10's three-path import-budget test, with every command registered but not yet implemented. |
| OPR.0.7.0.6 | slices/06-cli-read | Implement eta-chem validate, diff and zmat convert over the existing public API with eta_chemkit.cli.models, so each command's --json output parses as the model section 5.3 names and its exit status follows section 5.3, with mission R3 (1) for malformed ZMatrixOutput input. |
| OPR.0.7.0.7 | slices/07-cli-write | Implement eta-chem align and eta-chem scan dihedral over kabsch_align and scan_dihedral with mission R1 check-first, exclusive-write and exit-4 rules for --out and --out-dir, R7 --mode naming and R8 target rules, so no command loses a result or clobbers a file. |
| OPR.0.7.0.8 | slices/08-cli-run | Implement eta-chem run over the existing xtb and PySCF runners with mission R5 joint exit rule and mace/uma deferral, R17 option rules, R1 post-run --record/--out writes with exit 4, R2 signal handling that leaves no engine or scratch behind, and ADR-0033 pass-through of --executable/--python. |
| OPR.0.7.0.9 | slices/09-skill | Write skills/eta-chemkit/SKILL.md for one-script CodeMode use with one runnable tested example, and generate API_REFERENCE.md from the live API and COMMANDS with tools/gen_api_reference.py, whose --check and tests/test_api_reference.py pass on the locked env, the lowest-direct floor env and CPython 3.13 and 3.14 (mission R11, R18, R19). |
| OPR.0.7.0.10 | slices/10-release | Release v0.7.0: set __version__ and its pin, document the release in README, CHANGELOG, the Living Master Plan working copy and ROADMAP with every limit, deviation and open question and the Q-6 Mac check for TJ, and prove it with every part through the lane, the floor run, uv build and the wheel gate, and an empty git diff v0.6.0 -- docs/handoff. |
| OPR.0.7.0.11 | slices/11-typer-swap | Replace the argparse front end with Typer behind the optional [cli] extra (TJ Q-1 A), built from the unchanged COMMANDS spec by mission R14's checklist after licence-reading typer's required tree, keeping every audited behaviour tests/test_cli.py pins, the base install typer-free, and eta-chem without the extra failing with one clear MISSING_OPTIONAL_BACKEND. |
<!-- END HACF GENERATED: slices -->

## Status

- compiled
