---
slice: OPR.0.7.0.9
candidate_sha: 1b0b89c
artifact_type: guard
verdict: CLEAR
money_evidence: red 3 failed 20 errors then 24 passed; lane parts 1-4 and gate
  rc0; --check and tests rc0 on locked, floor, 3.13, 3.14
---

# Proof: OPR.0.7.0.9 agent skill and generated API reference (guard)

Start d6b74901dc647a58c9f0f42b323f1bd5e264f7c6; build commit 1b0b89c. Touched: `skills/eta-chemkit/SKILL.md`, `skills/eta-chemkit/API_REFERENCE.md` (written only by the generator), `tools/gen_api_reference.py`, `tests/test_api_reference.py`, the ledger (new node `agent_skill`), the slice and mission PROGRESS and two NOTES lines.

## US13: the skill
- Frontmatter `name: eta-chemkit` (equals the directory, matches the name pattern); `description` non-empty, at most 1,024 characters.
- Exactly one `<!-- runnable-example -->` directly before a `python` fence; the test writes two XYZ files to `tmp_path`, runs the block with `sys.executable -I` and the paths as `sys.argv`, asserts exit 0 and JSON stdout, and resolves every imported `eta_chemkit` name by `ast`. Zero markers, two markers and a marker not followed by a `python` fence each fail (tested).
- R5's joint exit rule, R7's `mode` sentence, the `pip install 'eta-chemkit[cli]'` line with the exit-3 `MISSING_OPTIONAL_BACKEND` statement, and the v0.7.0 `run` limits (xtb opt and pyscf energy only; mace, uma and pyscf opt refused until v0.8.0) are present and asserted. No home path in either file (asserted).

## US14: the generator and the reference
- `uv run python -I tools/gen_api_reference.py --check` rc=0 on the committed file; two `--output` runs are byte-identical to each other and to the committed file.
- Drift cases (in-process, monkeypatched live API), each differs from the committed file: a public name added, a name removed, a signature changed, a model field added, removed, changed, an `ERROR_CODES` entry added, removed, a CLI option added, removed, changed.
- Formatter refusals exit 2 naming the object: an unknown default (`object()`), a `0x` rendering, an unresolvable annotation.

## Red then green
- Red (tests first, no skill or generator yet): `uv run pytest -q tests/test_api_reference.py` -> 3 failed, 1 passed, 20 errors, 0.26 s wall, 38.1 MB, exit 1.
- Green: 24 passed, 1.51 s wall, 56.3 MB, exit 0.

## Lane (each `timeout -s KILL 120 /usr/bin/time -v`, one after the other)
- part 1: 604 passed, 1 skipped, 28.12 s, 76.2 MB, run=manual rc=0
- part 2: 1050 passed, 7 skipped, 32.41 s, 170.5 MB, run=manual rc=0
- part 3 (with `tests/test_api_reference.py`): 295 passed, 22.16 s, 60.3 MB, run=manual rc=0 (it stayed under 30 s, so the file stays in part 3)
- part 4 (`tests/test_cli.py`): 432 passed, 14.83 s, 65.1 MB, run=manual rc=0
- `uv run python -I tools/licence_gate.py`: 19 packages, 0 failures, run=manual rc=0
- `uv run python -I tools/gen_api_reference.py --check`: run=manual rc=0
No part over 50 s, no kill. Older tests edited: none.

## R11 environments (`--check` and `tests/test_api_reference.py`, each under 60 s, `timeout -s KILL 60 /usr/bin/time -v`)
Scratch directory outside the repository; each env holds the project by a `.pth` to `src/` (no build, no edit of the repo), `PYTHONDONTWRITEBYTECODE=1`, `-p no:cacheprovider`.
| env | interpreter | packages from | `--check` | `test_api_reference.py` |
|---|---|---|---|---|
| (a) locked | CPython 3.12.16 (uv managed) | the repo `.venv` | rc=0 | 24 passed, rc=0 (above) |
| (b) floor | CPython 3.12.16 | `uv lock --resolution lowest-direct` in a `git archive` scratch copy with dev `pytest>=8`, then `uv export --frozen` | rc=0, 0.30 s, 51.5 MB | 24 passed, 1.73 s, 60.8 MB, rc=0 |
| (c) 3.13 | CPython 3.13.18 (`uv python install 3.13`) | `uv export --frozen` of the repo lock | rc=0, 0.47 s, 62.0 MB | 24 passed, 1.64 s, 65.4 MB, rc=0 |
| (d) 3.14 | CPython 3.14.4 (Debian system package, found by uv at `/usr/bin/python3.14`) | `uv export --frozen` of the repo lock | rc=0, 0.42 s, 54.5 MB | 24 passed, 1.75 s, 65.7 MB, rc=0 |
Every run is run=manual rc=0. The reference is identical on all four environments.

Unchanged before and after all runs: `uv.lock` sha256 `2828b0ddc54a295e1ad17f69a943d48d4122057c30efe0a08ee597987001d980`, `pyproject.toml` sha256 `9b344425293808a08cd8b63237752a461542829b93f971e1698c69e892b03d16`, and the `.venv` file list (paths and sizes, `__pycache__` excluded) sha256 `61620106f8e4a00ee9c193e8a5e70fa842b596c718c783e60ec45fd69b6dd4d1`.

## Licence record (read before running any of it: the licence field and LICENSE file names in `*.dist-info/METADATA` only; no package code read)
- CPython 3.13.18 (uv managed, python-build-standalone): PSF licence, head of `lib/python3.13/LICENSE.txt` read. CPython 3.14.4 (Debian `python3.14`): upstream PSF licence, head of `/usr/share/doc/python3.14/copyright` read. Neither is installed into any project file.
- Locked versions on 3.13 and 3.14 (the cp313 and cp314 wheels of the same versions as `uv.lock`): licences as the gate's table for the locked env (19 packages, 0 failures).
- Floor env, versions not in `uv.lock`: annotated-types 0.9.0 MIT (License-Expression); numpy 2.4.1 `BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0` (the same published expression as locked 2.5.5, TJ's numpy exception); pydantic 2.6.0 MIT; pydantic-core 2.16.1 MIT (License and classifier); pytest 8.0.0 MIT (dev only).
- Not in the floor export that the lock has: typing-inspection.

## Ledger
`ensure-node --from-spec .../09-skill/SPEC.md --dimension Module`: rc=0, `agent_skill (new node): written`, the glob `skills/eta-chemkit/**` skipped as usual; then `ensure-node --id agent_skill --depends-on eta_chemkit,cli` rc=0 and `ensure-node --id agent_skill --files tools/gen_api_reference.py,tests/test_api_reference.py,skills/eta-chemkit/**` rc=0 (the node was new, so no recorded entry could drop). `hypergraph_updater.py --from-diff d6b7490 --apply --slice OPR.0.7.0.9 --json` rc=0: nodes `agent_skill`, blast radius `agent_skill`; `unmapped`: the mission and slice PROGRESS and SPEC, `spec/compiled/architecture.yml` and the untracked `spec/archive/**` (pre-existing). No lore stale candidates. The ledger is tracked and committed with the build.

## Deviations for the auditor to rule on
1. **Formatter cases beyond R11's list.** The live API needed two: an empty `FrozenMap` default (`ChemicalAsset.provenance`, rendered `FrozenMap()`; a non-empty `FrozenMap` still exits 2) and PEP 695 `type` aliases in annotations (`centroid`, `rotate_quaternion`, `rotate_rodrigues`, `translate`; rendered by name). `Annotated[...]` renders its base type only (no public annotation uses it today). Nothing in `core`, `geom`, `validators`, `runners`, `logging`, `adapters` or `cli` changed.
2. **Part 3, not part 2,** holds `tests/test_api_reference.py`, as the lead's note says (the slice's item 8 said part 2).
3. **Network:** the 3.13 interpreter and the cp313, cp314 and floor wheels came from the network (offline uv had no cp314 wheels and no 3.13). No repo file, `.venv` or lock changed.
4. **Floor env** used a scratch `git archive` copy with dev `pytest>=8` (slice 11's known issue); it resolved to pytest 8.0.0.
5. `API_REFERENCE.md` is 833 lines because it lists every public model field and method; it is generated, never hand-edited.
