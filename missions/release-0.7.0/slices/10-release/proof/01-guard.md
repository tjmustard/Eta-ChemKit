---
slice: OPR.0.7.0.10
candidate_sha: 18b3521
artifact_type: guard
verdict: CLEAR
money_evidence: lane parts 1-4 locked rc0; floor parts 1,2,4 rc0, part 3 one
  known pydantic 2.6.0 failure (lead ruling a); gate, wheel gate, ruff, --check
  rc0
---

## Guard: OPR.0.7.0.10 (release v0.7.0)

Start b6a145ec280e9a4a5eae1f51ae76e11430e7808e; code commit 18b3521. Ruff branch: **A** (slices 01-03 audited). No tag, no push.

### Proof contract
- **US15 version:** `__version__ == "0.7.0"`; pins in `tests/test_core_asset.py:1719` and `tests/test_lazy_exports.py:81` (only two; sweep `grep -rn "0\.6\.0" tests/` found research paths and OPR.0.6.0.x docstrings, not pins). Red run (pins 0.7.0, version 0.6.0): 2 failed, 0.25 s, 66.7 MB, exit 1; then 2 passed, exit 0. `API_REFERENCE.md` does not render the version: `gen_api_reference.py --check` exit 0, no regeneration.
- **Docs:** README, CHANGELOG `[0.7.0]` + Conventions, Living Master Plan working copy (v0.7.0 ticked, v0.8.0, Q-A and Q-6 open with the three Mac commands, Q-1 and Q-R answered A, TJ's versioning rule and test), ROADMAP. Claims checked by running: `eta-chem --version` -> 0.7.0; typer absent (`sys.modules['typer']=None`) `main(['--help'])` exit 3 `[MISSING_OPTIONAL_BACKEND]` on stderr, `main(['validate','x','--json'])` exit 3 ErrorPayload with suggested_fix; `run uma nothere.xyz --json` exit 3 before reading the input; `validate --help extra` exit 0 help; `validate --profile bogus --help` exit 2; commands, options and choices = `COMMANDS` in `cli/main.py`; 1,000 frames and wrap refusal `cli/_commands.py:47-92`; 64 MiB `cli/_io.py` (`test_check_input_accepts_exactly_64_mib_and_refuses_one_byte_more`); `--` and `-` (`test_double_dash_ends_options_and_a_dash_is_a_plain_path`); symlink rules (`test_align_force_replaces_a_file_and_replaces_a_symlink_never_writing_through_it`, `test_out_dangling_symlink_counts_as_present`); pyscf `opt` refusal `runners/pyscf_runner.py:29,68`; 25 crates in `pyproject.toml` dev-only table and gate output.
- **Handoff untouched:** `git diff v0.6.0 -- docs/handoff` is empty (0 bytes).
- **Protected packages:** `git diff a25bec9 -- src/eta_chemkit/{core,geom,validators,runners,logging,adapters}` is empty (restyle sha a25bec9).
- **Gates, all exit 0:** `uv run python -I tools/licence_gate.py` (22 packages, 0 failures; ruff dev-only checked, 25 crates); `uv run python -I tools/gen_api_reference.py --check`; `uv run ruff format --check src tests tools` (78 files); `uv run ruff check src tests tools`; `ERROR_CODES` = 56.
- **Build:** `uv build` exit 0 (`dist/eta_chemkit-0.7.0-py3-none-any.whl`, `.tar.gz`; dist/ ignored, never staged). `licence_gate.py --wheel dist/eta_chemkit-0.7.0-py3-none-any.whl` exit 0 (22 packages, 0 failures). Wheel METADATA: `Requires-Dist: numpy>=2.4.1`, `pydantic>=2.6`, `typer>=0.35.0; extra == 'cli'`; no ruff among its 47 files. `uv export --frozen --no-dev --no-emit-project | grep -ci "typer|shellingham|ruff"` = 0. R23: the gate `admit` table holds shellingham ISC with TJ's row.
- **Ruff branch A evidence:** both ruff commands exit 0; CHANGELOG lists ruff 0.17.8 dev-only, its 25 crates, the dev-only table and `.git-blame-ignore-revs`.
- **Item 8:** TJ's rule and minor-change test are in the Living Master Plan ("Versioning rule") and the CHANGELOG `## Conventions`.

### Lane runs (`timeout -s KILL 120 /usr/bin/time -v`, one after another)
Locked env (`uv run pytest -q`):
| Part | Result | Wall | Max RSS | Exit |
|---|---|---|---|---|
| 1 | 604 passed, 1 skipped | 21.62 s | 75.9 MB | 0 |
| 2 | 1059 passed, 7 skipped | 29.41 s | 170.2 MB | 0 |
| 3 (records, runner_contract, runners, adapters, api_reference) | 295 passed | 22.48 s | 60.2 MB | 0 |
| 4 (test_cli) | 432 passed | 15.09 s | 65.0 MB | 0 |
Part 2's first run failed 1 (`test_version_equals_the_installed_metadata_version`: stale install metadata, setup); `uv sync --offline --reinstall-package eta-chemkit` exit 0, then the run above. Parts 3 and 4 were once issued in one tool block (possible overlap) and rerun solo; the figures are the solo reruns.

Floor env (ADR-0004; scratch `git archive` copy of HEAD plus the three working edits, `uv lock --resolution lowest-direct` with dev `pytest>=8`, `uv export --frozen`, `uv venv --python 3.12`, hashed install, editable project so the console script exists; repo `uv.lock` and `.venv` untouched). Licences of versions not in `uv.lock` read first, by running the gate in that env (21 packages, 0 failures, exit 0): annotated-types 0.9.0 MIT, numpy 2.4.1 `BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0` (TJ's numpy exception), pydantic 2.6.0 MIT, pydantic-core 2.16.1 (classifier MIT), pytest 8.0.0 (classifier MIT, dev only).
| Part | Result | Wall | Max RSS | Exit |
|---|---|---|---|---|
| 1 | 604 passed, 1 skipped | 22.80 s | 87.8 MB | 0 |
| 2 | 1059 passed, 7 skipped | 32.14 s | 172.2 MB | 0 |
| 3 | **1 failed**, 294 passed | 23.00 s | 70.5 MB | 1 |
| 4 | 432 passed | 15.91 s | 75.0 MB | 0 |

**The one known failure (lead ruling (a), 13:28Z, NOTES):** `tests/test_records.py::test_settings_int_float_and_bool_types_survive_a_round_trip` on pydantic 2.6.0: `CalculationRecord.settings` dumps `True` as `1.0`. The same test fails on the v0.6.0 source in the same env (1 failed, 0.27 s, 58.5 MB), so it is pre-existing since v0.5.0; the locked env passes. Shipped with a CHANGELOG "Known issue" and the README tested-on note; v0.7.1 fixes it. Every other floor test passes.

### Ledger
`ensure-node --from-spec`: exit 0, `eta_chemkit: no change`; stderr: skipped glob `skills/eta-chemkit/**` (already on `agent_skill`), skipped `tests/test_core_asset.py` (owned by `core`). `hypergraph_updater.py --from-diff b6a145e --apply --slice OPR.0.7.0.10 --json`: exit 0; nodes `core`, `eta_chemkit` dirty; blast radius adapters, agent_skill, cli, core, eta_chemkit, logging, runners, validators; `unmapped`: the mission and slice PROGRESS/SPEC files and the untracked `spec/archive/*` files (pre-existing, not staged); no lore stale marks. `spec/compiled/architecture.yml` is tracked and staged with the code.

### Deviations for the auditor
1. Parts follow the lead's brief (api_reference in part 3, cli as part 4), not the SPEC oracle's layout.
2. Red run used the two pin tests, not all of part 2.
3. `tools/licence_gate.py`'s docstring nit is outside the slice's touches; listed in NOTES.
4. Floor project root is a scratch copy, not the repo.
5. The floor part 3 failure above, ruled (a).
