---
slice: OPR.0.7.0.11
candidate_sha: 8919f24
artifact_type: guard
verdict: CLEAR
money_evidence: red 26+2 failed then green; test_cli 370, parts 1-3 and gate
  exit 0 (part 3 + test_cli 34.7 s, split as part 4); licence tree = mission
  table; import budget holds; 0 usage-text edits
---

# Proof: OPR.0.7.0.11 eta-chem front end on Typer behind the [cli] extra (guard)

Start 3770b959f1e1889039e9cfa5d7882fab2de4ac9d; build commit 8919f24. Touched `cli/main.py` (`build_parser` and argparse replaced by `build_app`, `_leaf`, `_help_text`, `_parse`, `_missing_backend`), `pyproject.toml`, `uv.lock`, `tests/test_cli.py`, `tests/test_licence_gate.py`, the ledger and slice files. `COMMANDS`, `_io`, `_commands`, `models`, `__main__.py` and `tests/_fake_engines.py` unchanged; `_dispatch` takes the mapping and wraps it in a `SimpleNamespace` for `_commands`.

## Item 1: licence table (read before any typer code was read)
Method: scratch venv under the scratchpad (outside the repo), `uv pip install typer==0.35.0`; read only `METADATA` (`License`, `License-Expression`, `Classifier`, `Requires-Dist`), the LICENSE names in `RECORD`, and the first lines of each LICENSE. Shellingham's code was never read (only `shellingham-1.5.4.dist-info/LICENSE` and `METADATA`).

| Package | Version | Licence | How read |
|---|---|---|---|
| typer | 0.35.0 | MIT | `License-Expression: MIT`; `dist-info/licenses/LICENSE` |
| click (vendored, `typer/_click/`) | n/a | BSD-3-Clause (Pallets) | `typer/_click/LICENSE.txt`, head read; not a separate dist |
| annotated-doc | 0.0.7 | MIT | `License-Expression: MIT`; LICENSE |
| rich | 15.0.0 | MIT | `License: MIT`, classifier; LICENSE |
| markdown-it-py | 4.4.0 | MIT | classifier MIT License; LICENSE, LICENSE.markdown-it (head) |
| mdurl | 0.1.2 | MIT | classifier MIT License; LICENSE (head) |
| pygments | 2.21.1 | BSD-2-Clause | `License-Expression: BSD-2-Clause`; LICENSE, AUTHORS |
| shellingham | 1.5.4 | ISC | `License: ISC License`, classifier `ISC License (ISCL)`; LICENSE (ISC permission notice); TJ Q-1 A admit |
| pydantic 2.14.4, pydantic-core 2.50.5, annotated-types, typing-inspection, typing-extensions 4.16.0 | as locked | MIT / PSF-2.0 (admit) | already in `uv.lock`, per typer's `Requires-Dist` |
| colorama (Windows only) | 0.4.6 | BSD-3-Clause | existing lock-only entry |

`Requires-Dist` of typer 0.35.0: pydantic>=2.5.3, shellingham>=1.3.0, rich>=13.8.0, annotated-doc>=0.0.2, typing-extensions (<3.13), colorama (Windows): exactly mission §5.6's table; no new required dependency. No bundled notice beyond the LICENSE files above.
Lowest-direct: `uv lock --resolution lowest-direct` in a scratch copy (outside the repo) first failed on the unbounded dev `pytest` (resolves to 2.0.0, a build failure, independent of this slice); with the scratch dev pin `pytest>=8` it resolved 18 packages with the same typer tree at the same versions (typer 0.35.0, rich 15.0.0, shellingham 1.5.4, markdown-it-py 4.4.0, mdurl 0.1.2, annotated-doc 0.0.7, pygments 2.21.1), pydantic 2.6.0 / pydantic-core 2.16.1 (satisfy >=2.5.3). The repo's own `pyproject.toml` dev group is unchanged apart from the extra.

## Red then green
- Red (tests first, current argparse front end, no `[cli]` pin): `uv run pytest -q tests/test_cli.py -k "missing_extra or equals_the_command_spec or cli_extra_pins"` -> 26 failed, 3.48 s wall, 69.8 MB, exit 1. `uv run pytest -q tests/test_licence_gate.py` -> 2 failed, 25 passed, 0.17 s, 34.4 MB, exit 1.
- Green: see the lane.

## What changed
- `[project.optional-dependencies] cli = ["typer>=0.35.0"]`; `dev = ["pytest", "eta-chemkit[cli]"]` (uv accepted the self-reference); `project.dependencies` unchanged. `uv.lock` adds typer, annotated-doc, rich, markdown-it-py, mdurl, shellingham and the extra/self-reference metadata; pygments, pydantic and the rest were already locked. `uv lock --check` exit 0.
- Gate: shellingham admit `["ISC"]` (decision cites TJ Q-1 A); `names` `"ISC License" = "ISC"` as the SPEC says, and **also** `classifiers` `"ISC License (ISCL)" = "ISC"` (deviation 1). `allowed` unchanged.
- `main.py`: Typer app built from `COMMANDS` through public API only (`typer.Typer`, `Option`, `Argument` with `parser=`, `Literal` for choices, `Context`, `get_command`); `rich_markup_mode=None`, no completion. Non-standalone: `command.main(..., standalone_mode=False)`; the command function only checks the R6 shape rules (`ctx.fail`) and records its values; `main` dispatches after Typer returns, so interrupts, signals and 141 stay in `main`. Usage errors: the framework's own exception `.show()` on stderr, exit 2, empty stdout. `typer.Abort` is 130; `_GuardedStdout` turns a closed pipe during help or version into exit 141.
- Missing extra: `import typer` in `try/except Exception` in `_main`; on any failure `MISSING_OPTIONAL_BACKEND`, exit 3, message names the exception type only plus the install line, `suggested_fix = "pip install 'eta-chemkit[cli]'"`, JSON on stdout if `--json` is in argv, else `[CODE] message` on stderr, `--help` and `--version` included; the same `main` serves the module and the console script.

## Lane (each `timeout -s KILL 120 /usr/bin/time -v`, one after the other)
- test_cli (part 4): 370 passed, 14.98 s, 64.7 MB, run=manual rc=0
- part 1: 604 passed, 1 skipped, 22.74 s, 75.9 MB, run=manual rc=0
- part 2: 1050 passed, 7 skipped, 29.54 s, 170.2 MB, run=manual rc=0
- part 3 with tests/test_cli.py: 641 passed, 34.72 s, 67.0 MB, run=manual rc=0. Over 30 s, so part 3 is split: part 3 without test_cli 271 passed, 20.99 s, 59.9 MB, rc=0; test_cli is part 4 above (lead instruction).
- tests/test_licence_gate.py + tests/test_lazy_exports.py: 36 passed, 1.37 s, 44.1 MB, run=manual rc=0
- `uv run python -I tools/licence_gate.py`: 19 packages, 0 failures, 0.06 s, 28.3 MB, run=manual rc=0 (typer locked, shellingham "pass" by the admit)
- `uv lock --check`: run=manual rc=0. `uv export --frozen --no-dev --no-emit-project`: no typer, shellingham, rich or click line; with `--extra cli`: `typer==0.35.0` and `shellingham==1.5.4`.
No part over 50 s, no kill. The operator summary row is sent separately.

## Proof contract
- Item 1: table above; no required dependency outside §5.6's table; only shellingham outside the safe list.
- US16: 24 cases (`sys.modules["typer"]=None` and a stub `typer` raising `RuntimeError`, x `main`, `python -m eta_chemkit.cli` via runpy, console-script entry point, x `--help`, `--version`, `diff`, `run`), each with and without `--json`, all in `-I` subprocesses: exit 3, `[MISSING_OPTIONAL_BACKEND] ...` on stderr with empty stdout, or `error_code` and `suggested_fix` JSON on stdout with empty stderr; the stub's text and path never appear. All pass.
- US4: `test_help_and_version_load_no_scientific_module` (all three entry paths, `--help`, `--version`, each command's `--help`) passes with typer (rich, markdown_it, pygments are not loaded either, because `rich_markup_mode=None`). Information: `python -X importtime -m eta_chemkit.cli --help`, cumulative `eta_chemkit.cli.main`: before (argparse) 13.1 ms, after 12.3 ms plus `typer` 12.7 ms (typer is imported inside `main`, so it is not a child of the module line). Wall time of five runs (median): before 0.034 s (0.033-0.035); after `--help` 0.047 s (0.045-0.047), `--version` 0.047 s, `run --help` 0.046 s.
- US5: all 344 pre-swap behaviour tests pass unchanged, with no edit to any usage or help text assertion (none needed): R7's `--mode` sentence with Δ under `PYTHONIOENCODING=ascii` and `LC_ALL=C` exit 0; negative numbers as separate arguments; 143/129/130 with handlers restored; 141 on every stdout path; exit 2 with empty stdout under `--json`. The spec-equality test (`test_typer_app_equals_the_command_spec`: commands, arguments, options, defaults, `choices`, metavar, required, repeatable, flag, read through `typer.main.get_command`) passes. The `--start -inf` / `--atoms -1,...` / `--timeout -5` rows are among the existing tests.
- Gate: new tests pass (shellingham admitted by classifier and by field, another ISC package fails, `ISC` not in `allowed`; the no-extras export holds neither typer nor shellingham, the `--extra cli` export holds both).

## Test edits to tests/test_cli.py (item 7)
- (a) Usage or help text assertions edited: none.
- (b) The lane fix from slice 08's audit: the signal test's marker wait `_wait_for(..., 20)` -> `_wait_for(..., 5)` (one line, in `test_signal_mid_run_exits_128_plus_n_and_leaves_no_engine_or_scratch`).
- Added only: `test_missing_extra_is_one_clear_error_exit_3` (24), `test_typer_app_equals_the_command_spec`, `test_the_cli_extra_pins_typer_and_the_base_install_does_not`; in `tests/test_licence_gate.py` two tests. No older test and no `tests/_fake_engines.py` edited.

## Ledger
`ensure-node --from-spec`: exit 0, `cli: no change`, no recorded entry dropped (globs and owned paths skipped as usual). `hypergraph_updater.py --from-diff 3770b95 --apply --slice OPR.0.7.0.11 --json`: exit 0, nodes `cli`, `eta_chemkit`; `unmapped` lists the three slice-tracking files and the 16 untracked `spec/archive/` files (present before this slice). Progress executing then executed: exit 0. Field note written.

## Deviations for the auditor
1. Gate: the SPEC names only the `names` entry `"ISC License"`, but shellingham's metadata has the classifier `ISC License (ISCL)` and `judge` reads classifiers before the `License` field, so the entry alone would fail the gate. Added `classifiers` `"ISC License (ISCL)" = "ISC"` as well; `allowed` still lacks ISC, so only the package-scoped admit passes it (tested).
2. Typer 0.35.0 imports pydantic (`typer/_adapters.py`) the first time it processes any command parameter, so `<cmd> --help` through `command.main` loaded pydantic and failed R10 (18 cases red). Kept without argparse: `_help_text` builds the help from the command object (`node.get_help(ctx)` with `typer.Context`) before `command.main`, so the help is still rendered by the framework and no pydantic is loaded. It follows argparse in one respect: the first `--help` wins (`diff --help --bogus` exits 0). Everything else (usage errors, missing arguments, real parses) goes through `command.main`, where pydantic loads as it may (not on the budget's paths).
3. Typer renders a positional's metavar as `{IN}` in usage and shows `<str>` in the help. Nothing asserts either.
4. `cli = ["typer>=0.35.0"]` and the dev self-reference: uv accepted `eta-chemkit[cli]`, so no duplicated pin and no equality test; a test pins the extra string instead.
5. `uv lock --resolution lowest-direct` cannot resolve the unbounded dev `pytest` (2.0.0 fails to build): pre-existing, outside this slice; the typer tree was read with a scratch `pytest>=8`.
6. Part 3 with test_cli is 34.7 s, so test_cli is run as part 4 (lead's instruction).
