---
id: OPR.0.7.0.11
slice: 11-typer-swap
mission: release-0.7.0
status: active
stage: wip
verified: "2027-01-01 against scaffold (hyper_scope slice create)"
created: "2027-01-01"
intent: "Replace the argparse front end with Typer behind the optional [cli] extra (TJ Q-1 A), built from the unchanged COMMANDS spec by mission R14's checklist after licence-reading typer's required tree, keeping every audited behaviour tests/test_cli.py pins, the base install typer-free, and eta-chem without the extra failing with one clear MISSING_OPTIONAL_BACKEND."
depends_on: [OPR.0.7.0.8]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: cli
parent: eta_chemkit
hacf_touches: ["src/eta_chemkit/cli/**", tests/test_cli.py, tools/licence_gate.py, tests/test_licence_gate.py, pyproject.toml, uv.lock]
hacf_oracle: [[uv, lock, "--check"], [timeout, "-s", KILL, "120", /usr/bin/time, "-v", uv, run, pytest, tests/test_records.py, tests/test_runner_contract.py, tests/test_runners.py, tests/test_adapters.py, tests/test_cli.py, "-q"], [timeout, "-s", KILL, "120", /usr/bin/time, "-v", uv, run, pytest, tests/test_licence_gate.py, tests/test_lazy_exports.py, "-q"], [uv, run, python, "-I", tools/licence_gate.py]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Swap the `eta-chem` front end from argparse to Typer (Q-1 A)

## Intent

Replace the argparse front end with Typer behind the optional `[cli]` extra (TJ's Q-1 A), built from the unchanged `COMMANDS` spec by mission R14's checklist, after licence-reading typer's whole required tree, so that every audited behaviour pinned by `tests/test_cli.py` holds, the base install stays typer-free, and `eta-chem` without the extra fails with one clear `MISSING_OPTIONAL_BACKEND`.

## Covers

US16, US4, US5

## 1. The Confidence Mandate

**Score: 9/10.** TJ's answer, R14's checklist and R23 fix the scope, the missing-extra shape and the stop rule; `COMMANDS` already keeps argparse out of the command layer (`cli/main.py`: `build_parser`, `_check_shape` and the Namespace in `_dispatch` are the only framework seam); the whole behaviour contract is pinned by the audited `tests/test_cli.py`. The point short of 10 is how the framework treats interrupts, pipes and usage errors (click, vendored in typer, is documented to turn `KeyboardInterrupt` into `Abort` and, in standalone mode, to exit on its own): the builder drives it in non-standalone mode and maps every outcome in `main`; if any pinned behaviour cannot be kept through Typer's public API, the slice stops for the lead and argparse stays.

## Mini-requirements

1. **Licence first** (R14, §5.6): before any typer code is read or any package is added, resolve `typer==0.35.0` (or the version that lands) in a scratch venv outside the repository and read only each dist's licence metadata and the LICENSE files its RECORD lists: typer (MIT), the click vendored in it (`typer/_click/LICENSE.txt`, BSD-3-Clause), annotated-doc, rich, markdown-it-py, mdurl (MIT), pygments (BSD-2-Clause), shellingham (ISC, TJ's exception), and any other required dist. Record package, version, licence and how read in the proof, for the locked resolution and for `uv lock --resolution lowest-direct` in a scratch copy. A required dependency not in mission §5.6's typer table, or any licence outside the safe list other than shellingham's ISC, is a stop for the lead. shellingham's code is never read.
2. **Dependencies:** `[project.optional-dependencies] cli = ["typer>=0.35.0"]`; `project.dependencies` unchanged (the base install stays typer-free). The dev group installs the extra: `dev = ["pytest", "eta-chemkit[cli]"]`; if uv refuses the self-reference, duplicate the typer pin in the dev group and add a test that the two strings are equal (R21). `uv lock` pins typer and its tree with hashes; the `uv.lock` diff adds only that tree.
3. **Gate** (`pyproject.toml`, `tools/licence_gate.py`): `[[tool.eta-chemkit.licence-gate.admit]] package = "shellingham", ids = ["ISC"], decision = "TJ Q-1 A (qitem-20270101111639-f7bb527ec8509637)"`, and `"ISC License" = "ISC"` under `names`; `allowed` does not widen. Tests in `tests/test_licence_gate.py` (additions only): the admit passes shellingham; an ISC package other than shellingham fails (the admit is package-scoped); `uv export --frozen --no-dev --no-extras` output holds neither typer nor shellingham (base install typer-free).
4. **The swap** (`cli/main.py`): a Typer app built from `COMMANDS` through Typer's public API only (no `typer._click` or other private import, no argparse left). `COMMANDS`, `_io`, `_commands`, `models` and `__main__.py` unchanged except the dispatch taking a mapping of values in place of an argparse Namespace. The app runs in non-standalone mode so `main` still owns every exit: usage errors (unknown option or command, missing argument, type conversion, a value outside literal `choices`, R6's mutually exclusive pairs, engine-only options) exit 2 with usage on stderr and nothing on stdout, also under `--json`; `KeyboardInterrupt`, including one the framework wraps, exits 130; SIGTERM/SIGHUP 143/129 (R2, unchanged); `BrokenPipeError` 141 on every stdout path, `--help` and `--version` included; negative numbers given as separate arguments (`--start -180`, `-1e1`, `-inf`) still parse as values (lead note 11:08Z). Help text is rendered by the framework; nothing asserts its format.
5. **Missing extra (R23, US16):** `main()` imports typer inside a `try`. If the import raises anything, `main` builds `ErrorPayload(MISSING_OPTIONAL_BACKEND)` with `suggested_fix = "pip install 'eta-chemkit[cli]'"` and a message naming the exception type only (never its text or a path), writes it as JSON on stdout when `--json` is in argv, else `[CODE] message` on stderr, and exits 3; this covers `--help` and `--version` too. `eta-chem` and `python -m eta_chemkit.cli` behave identically (both call `main`). No argparse fallback.
6. **Import budget** (R10, §5.5, unchanged list): after `--help`, `--version` and each command's `--help`, on all three entry paths, none of the forbidden prefixes is loaded; typer, click (vendored), rich, markdown_it, mdurl, pygments and shellingham are allowed. Rich's cost is acceptable (a text library, not a scientific one; the contract is module-based, not a stopwatch): the proof records `python -X importtime` cumulative totals for `eta-chem --help` before the swap (argparse) and after, and the wall time of five runs each, as information.
7. **Tests** (`tests/test_cli.py`): every existing test passes unchanged, except assertions on the exact usage or help text format; each such edit is listed in the proof with the old and new assertion. Added: the US16 cases in `-I` subprocesses with `sys.modules["typer"] = None`, and with a `typer` stub on `sys.path` that raises a non-`ImportError`, for `main([...])`, `python -m eta_chemkit.cli` and the console-script entry point, with and without `--json`; a test that the Typer app's commands, arguments, options, defaults and `choices` equal `COMMANDS`, read through Typer's public API.

## 3. Implementation Plan (Task List)

- [x] Licence-read typer's tree at the locked and the lowest-direct resolutions; record (item 1). Stop on any surprise.
- [x] Write the US16 tests, the spec-equality test and the gate tests; run through the lane and record which fail.
- [x] `pyproject.toml` extra, dev group and gate admit; `uv lock`; `uv sync`; show the `uv.lock` diff (items 2-3).
- [x] Measure the argparse `--help` import time (item 6, before).
- [x] Swap `cli/main.py` to Typer (item 4) and the missing-extra path (item 5).
- [x] Part 3 (which includes `tests/test_cli.py`), `tests/test_licence_gate.py` and `tests/test_lazy_exports.py` through the lane; the licence gate; measure (item 6, after).
- [x] `hypergraph_updater.py --from-diff`; write the proof with `hyper_spec.py proof`, listing every edited usage-text assertion.

**Operating notes.** ruff is not installed until slice 01 runs after slice 09 (mission R22), so the pre-commit hook's "ruff not found" skip is expected; slice 02 restyles this slice's files later. Every test run goes through the host heavy-job lane under `timeout -s KILL 120 /usr/bin/time -v`, one part per command, never the whole suite. Stage explicit paths only. No push.

## 4. The Negative Space (Constraints)

- **DO NOT** read any code of a typer-tree package before its licence is recorded; **DO NOT** read shellingham's code at all.
- **DO NOT** add typer or any of its tree to `project.dependencies`, or widen the gate's `allowed` list; ISC is admitted for shellingham only.
- **DO NOT** import a private typer module (`typer._click`, `typer.main` internals beyond the documented `typer.main.get_command`) or keep argparse as a fallback.
- **DO NOT** change `COMMANDS`, `_io`, `_commands`, `models`, the exit table, the `--json` contract or any chemistry package.
- **DO NOT** edit a `tests/test_cli.py` assertion other than one on usage or help text format; a behaviour test that fails is a stop for the lead, and argparse stays.
- **DO NOT** edit `tests/_fake_engines.py`; **DO NOT** use `git commit --no-verify`.

## Proof contract

- [ ] Item 1: the licence table for typer's tree at both resolutions (package, version, licence, how read), with no required dependency outside mission §5.6's typer table and only shellingham outside the safe list.
- [ ] US16: without typer (forced absent, or raising a non-ImportError), `eta-chem`, `python -m eta_chemkit.cli` and `main()` exit 3 with `MISSING_OPTIONAL_BACKEND` and `suggested_fix` naming `eta-chemkit[cli]`, as JSON on stdout under `--json` and `[CODE] message` on stderr otherwise.
- [ ] US4: the import budget passes on all three entry paths with typer; the before and after import-time and wall-time numbers are recorded.
- [ ] US5: part 3 (with `tests/test_cli.py`) passes through the lane with every pre-swap behaviour test unchanged; each edited usage-text assertion is listed; the spec-equality test passes.
- [ ] The gate tests pass; `uv run python -I tools/licence_gate.py` exits 0 with typer locked; the no-dev, no-extras export holds neither typer nor shellingham.

## Source material

- `missions/release-0.7.0/SPEC.md` §2 (Q-1 A), §5.3, §5.5, §5.6, R2, R3, R6, R10, R14, R21, R23; `NOTES.md` (the lead's 11:08Z and 11:17Z notes).
- `src/eta_chemkit/cli/main.py` (the seam), `tests/test_cli.py`, `tools/licence_gate.py`, `tests/test_licence_gate.py`, `pyproject.toml`.
- Typer's and click's published documentation (non-standalone mode, `get_command`, interrupt handling), read after item 1.

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- OPR.0.7.0.8 (all six commands exist on argparse and are audited; the swap replaces the front end once).
