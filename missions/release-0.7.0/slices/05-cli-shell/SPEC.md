---
id: OPR.0.7.0.5
slice: 05-cli-shell
mission: release-0.7.0
status: active
stage: wip
verified: "2027-01-01 against scaffold (hyper_scope slice create)"
created: "2027-01-01"
intent: "Create eta_chemkit.cli with an argparse front end built from a framework-neutral COMMANDS spec, --help/--version, mission R3's _io rules and section 5.3's exit mapping, the console script and python -m entry, and R10's three-path import-budget test, with every command registered but not yet implemented."
depends_on: [OPR.0.7.0.4]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: compiled
node_id: cli
parent: eta_chemkit
hacf_touches: ["src/eta_chemkit/cli/**", tests/test_cli.py, pyproject.toml, uv.lock, missions/release-0.7.0/NOTES.md]
hacf_oracle: [[timeout, "-s", KILL, "120", /usr/bin/time, "-v", uv, run, pytest, tests/test_cli.py, "-q"], [timeout, "-s", KILL, "120", /usr/bin/time, "-v", uv, run, pytest, tests/test_records.py, tests/test_runner_contract.py, tests/test_runners.py, tests/test_adapters.py, "-q"], [timeout, "-s", KILL, "120", /usr/bin/time, "-v", uv, run, pytest, tests/test_lazy_exports.py, "-q"], [uv, run, python, "-I", tools/licence_gate.py]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: The `eta-chem` shell: parser, command spec, I/O rules and the import budget

## Intent

Create `eta_chemkit.cli` with an argparse front end built from a framework-neutral `COMMANDS` spec, `--help`/`--version`, the `_io` rules of mission R3 and §5.3's exit mapping, the console script and `python -m` entry, and R10's three-path import-budget test, with every command registered but not yet implemented.

## Covers

US4, US5

## 1. The Confidence Mandate

**Score: 9/10.** §5.2, §5.3, R3, R6, R10, R14 and R16 fix the layout, the exit table, the fault table, the usage-error boundary, the budget test and the spec shape; argparse is standard library, so no licence check is needed. The point short of 10 is part 3's wall time with `tests/test_cli.py` added, which decides R20's part 3 versus part 4 and is measured here.

## Mini-requirements

1. **Files:** `src/eta_chemkit/cli/__init__.py` (lazy `_LAZY` exports of `AlignOutput`, `ScanOutput`, `ZMatrixOutput` from `cli.models`, which does not exist yet: the map is written now and tested in slice 06), `__main__.py` (`raise SystemExit(main())`), `main.py`, `_io.py`, `_commands.py` (one stub per command raising `NotImplementedError`, reached only by tests that expect exit 70), `[project.scripts] eta-chem = "eta_chemkit.cli.main:main"`.
2. **`COMMANDS`** (R14): a tuple of frozen dataclasses (command path, positional arguments, options with name, type, default, `choices`, `required`, mutually exclusive group, help) for all six commands of §5.3 with every option; `main.py` builds the argparse parser from it. `choices` are literals (profiles, engines `xtb pyscf mace uma`, modes `double single`).
3. **`main(argv=None) -> int`**: parses; dispatches lazily to `_commands`; maps outcomes to §5.3's exit codes; `--version` prints `eta_chemkit.__version__`. Usage errors per R6 exit 2 with usage on stderr and empty stdout, including engine-only options given to the other engine and the mutually exclusive pairs.
4. **`_io`** (standard library only): `check_input(arg)` per R3 (2)-(3) (UTF-8 path bytes, regular file, at most 64 MiB, path shown as given, R16); `check_outputs(...)` per R1 (a); `write_new(path, text)` per R1 (b); `emit(model_or_text)` writing UTF-8 bytes to `sys.stdout.buffer` and handling `BrokenPipeError` per R3 (7) (exit 141); stderr reconfigured with `errors="backslashreplace"`; `ChemKitError` rendered as `ErrorPayload` JSON on stdout under `--json`, else `[CODE] message` on stderr, exit 3; `MemoryError` to `RUNTIME_ERROR` (R3 (5)); any other exception exit 70 with a traceback on stderr. The helpers are unit-tested directly here; the commands that use them come in slices 06-08.
5. **Budget test** (R10) in `tests/test_cli.py`: the three entry paths (`main(argv)`, `runpy.run_module`, the installed `console_scripts` entry point) in `-I` subprocesses for `--help`, `--version` and each command's `--help`; the baseline check; §5.5's forbidden list; `sorted(sys.modules)` written to temp files. Plus the `choices` equality test (may import chemistry).
6. **Tests** in `tests/test_cli.py` for items 3-4: exit 2 cases of R6 with empty stdout; `_io` rows of R3 (2), (3), (5), (6), (7) and R1 (b) (exclusive create refuses an existing target and a symlink; no temp file left behind), each with its code and exit.
7. **R20 measurement:** run part 3 with `tests/test_cli.py` added through the lane; if under 30 s, `tests/test_cli.py` joins part 3, else it is part 4 alone. Record the numbers and the choice in the proof and in the mission's `NOTES.md`; later slices use it.

## 3. Implementation Plan (Task List)

- [ ] Write the budget test and the item 6 tests first; run through the lane and record failures.
- [ ] `COMMANDS`, the parser builder, `main`, `__main__`, the stubs, `[project.scripts]`; `uv sync` so the console script installs (items 1-3).
- [ ] `_io` (item 4).
- [ ] Run `tests/test_cli.py`, part 3 and `tests/test_lazy_exports.py` through the lane; measure (item 7); the licence gate.
- [ ] `hypergraph_updater.py --from-diff` (creates the proposed `cli` node per mission §5.8); write the proof with `hyper_spec.py proof`.

**Operating notes.** Every test run goes through the host heavy-job lane under `timeout -s KILL 120 /usr/bin/time -v`. ruff is not installed until slice 01 runs after slice 09 (mission R22), so the pre-commit hook's "ruff not found" skip is expected; slice 02 restyles this slice's files later. Stage explicit paths only. No push.

## 4. The Negative Space (Constraints)

- **DO NOT** import numpy, pydantic or any `eta_chemkit` subpackage at module level in `cli/main.py`, `cli/_io.py` or `cli/__init__.py`.
- **DO NOT** derive `choices` from the API at import time, or read argparse private attributes anywhere.
- **DO NOT** add a runtime dependency or fill `[cli]`.
- **DO NOT** implement a command's chemistry here (slices 06-08).
- **DO NOT** edit `tests/_fake_engines.py` or any older test.
- **DO NOT** use `git commit --no-verify`.

## Proof contract

- [ ] US4: the budget test passes on all three entry paths for `--help`, `--version` and each command's `--help`, with the baseline check; the `choices` equality test passes.
- [ ] US5 (shell): every R6 usage case exits 2 with empty stdout; each tested R3 row gives its code and exit; `write_new` refuses an existing file and a symlink and leaves no temp file.
- [ ] The part 3/part 4 measurement and choice are recorded in the proof and `NOTES.md`.
- [ ] `tests/test_cli.py`, part 3 and `tests/test_lazy_exports.py` pass through the lane; the licence gate exits 0.

## Source material

- `missions/release-0.7.0/SPEC.md` §5.2, §5.3, §5.5, R1 (a)-(b), R3, R6, R10, R14, R16, R20, R21.
- `src/eta_chemkit/__init__.py` (the `_LAZY` pattern), `src/eta_chemkit/core/errors.py` (`ChemKitError`, `ErrorPayload`).

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- OPR.0.7.0.4 (lazy core: the budget is reachable only with it).
