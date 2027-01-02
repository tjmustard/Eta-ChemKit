---
id: OPR.0.7.1.2
slice: 02-release
mission: release-0.7.1
status: active
stage: wip
verified: "2027-01-01 against scaffold (hyper_scope slice create)"
created: "2027-01-01"
intent: "Release v0.7.1: set __version__ and its two pins, document the fix in the CHANGELOG, README, Living Master Plan working copy and ROADMAP with the rulings recorded as lead rulings, and prove it with every suite part on the locked and floor envs, the licence gate, the reference check, ruff, uv build and the wheel gate, all inside the lane."
depends_on: [OPR.0.7.1.1]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: eta_chemkit
parent: null
hacf_touches: [src/eta_chemkit/__init__.py, tests/test_core_asset.py, tests/test_lazy_exports.py, README.md, CHANGELOG.md, docs/Living_Master_Plan.md, docs/ROADMAP.md]
hacf_oracle: [[timeout, "-s", KILL, "120", /usr/bin/time, "-v", uv, run, pytest, "-q", tests/test_geom_transforms.py, tests/test_geom_graph.py, tests/test_zmatrix_ring_scan.py], [timeout, "-s", KILL, "120", /usr/bin/time, "-v", uv, run, pytest, "-q", tests/test_bond_rules.py, tests/test_bond_rules_tsopt.py, tests/test_core_asset.py, tests/test_core_elements.py, tests/test_element_data_quantities.py, tests/test_formal_charges.py, tests/test_graph_key.py, tests/test_isomorphism.py, tests/test_lazy_exports.py, tests/test_licence_gate.py, tests/test_preflight_valence.py, tests/test_preflight_validator.py, tests/test_scan_fixtures.py, tests/test_topology_diff.py, tests/test_topology_stereo.py, tests/rdkit_check], [timeout, "-s", KILL, "120", /usr/bin/time, "-v", uv, run, pytest, "-q", tests/test_records.py, tests/test_runner_contract.py, tests/test_runners.py, tests/test_adapters.py, tests/test_api_reference.py], [timeout, "-s", KILL, "120", /usr/bin/time, "-v", uv, run, pytest, "-q", tests/test_cli.py], [timeout, "-s", KILL, "120", /usr/bin/time, "-v", uv, run, python, "-I", tools/licence_gate.py], [timeout, "-s", KILL, "120", /usr/bin/time, "-v", uv, run, python, "-I", tools/gen_api_reference.py, "--check"], [timeout, "-s", KILL, "120", /usr/bin/time, "-v", uv, run, ruff, format, "--check", src, tests, tools], [timeout, "-s", KILL, "120", /usr/bin/time, "-v", uv, run, ruff, check, src, tests, tools], [timeout, "-s", KILL, "120", /usr/bin/time, "-v", uv, build], [timeout, "-s", KILL, "120", /usr/bin/time, "-v", uv, run, python, "-I", tools/licence_gate.py, "--wheel", dist/eta_chemkit-0.7.1-py3-none-any.whl]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Release v0.7.1: version, documents and the full gate on both envs

## Intent

Release v0.7.1: set `__version__` and its two pins, document the fix in the CHANGELOG, README, Living Master Plan working copy and ROADMAP with the rulings recorded as lead rulings, and prove it with every suite part on the locked and floor envs, the licence gate, the reference check, ruff, `uv build` and the wheel gate, all inside the lane.

## Covers

US6, US7

## 1. The Confidence Mandate

**Score: 9/10.** No code changes but the version line; mission US6, R8-R11 and R13 name every statement the documents make, and §5.5 names every gate and job. The point short of 10 is the floor parts after the fresh floor build, whose figures are measured only here (v0.7.0's were 16-33 s, 70-173 MB); a failure only on the floor, or a skip-count mismatch, is a stop for the lead.

## Mini-requirements

1. **Version** (US6): `src/eta_chemkit/__init__.py` `__version__ = "0.7.1"`; `tests/test_core_asset.py:1719` and `tests/test_lazy_exports.py:81` pins to `0.7.1`, those lines only. `API_REFERENCE.md` is regenerated with the tool only if `--check` fails; never edited by hand.
2. **CHANGELOG `[0.7.1]`** (US6, R8, R10): **Fixed**: on Pydantic releases below the one that fixed union serialisation (2.6.0 measured), a `bool` in `CalculationRecord.settings` was written as `1.0`/`0.0`; since v0.5.0; now written as `true`/`false` on every supported Pydantic; lines the bug already wrote keep a float, which still compares `==` to the bool (and hashes equal) and is not migrated. **Changed**: dev `pytest>=8` (dev only). The rulings: "Q-A..Q-D: lead rulings under TJ's standing rule (defaults taken)", naming Q-C and Q-D as deferred. The data-licence line as in earlier entries. The `[0.7.0]` Known issue stays as history; `[0.7.1]` says it is fixed.
3. **README** (R9): the tested-on note states which release measured what: the suite on Python 3.12, locked and lowest-direct floor env, with no known failure as of v0.7.1; the generated reference check and its test on 3.13 and 3.14 as of v0.7.0. The known-failure clause goes. macOS and Windows sentences unchanged.
4. **Living Master Plan working copy** (`docs/Living_Master_Plan.md`, R10): v0.7.1 ticked; line 28's "The v0.7.1 architect decides" replaced by the outcome (bool kept on the floor by a serialiser in `records.py`; floor not raised) with Q-A..Q-D as lead rulings under TJ's standing rule. The handoff copy untouched.
5. **ROADMAP**: v0.7.1 moves from Planned to the done list, one line in the existing style.
6. **Gates** (US7, R11, R13): every job of the task list passes; floor parts' pass and skip counts equal the locked parts'; `git diff v0.7.0 --stat -- src` names only `logging/records.py` and `__init__.py`; `git diff v0.7.0 -- docs/handoff` empty; `git diff v0.7.0 -- src/eta_chemkit/core` empty.

## 3. Implementation Plan (Task List)

Lane jobs **L1-L14** run **one after another, each in its own Bash call**, each as
`timeout -s KILL 120 /usr/bin/time -v <cmd>`: never as parallel tool calls, never in the background,
each under 60 s and 300 MB; any over 50 s is reported before it is repeated; a killed job is not
retried (host queue, tell the lead). **H1** is the one host-queue job. File copies, `git`, `cmp`,
`sha256sum` and `grep` are not lane jobs. The whole suite never runs at once.

- [x] Items 1-5 (version, pins, documents).
- [x] Scratch `A2` = `git archive HEAD` (slice 01's commit in it) + this slice's working `src/eta_chemkit/__init__.py`, `tests/test_core_asset.py`, `tests/test_lazy_exports.py` (sha256 recorded).
- [x] **H1** (host queue, `hacf-host.py job run --job chemkit-opr-0-7-1-2-reinstall-floor -- bash <scratch>/release-setup.sh`), each step under `/usr/bin/time -v`: in the repo, `uv sync --offline --reinstall-package eta-chemkit` (the planned reinstall after the bump); in `A2`, slice 01's floor recipe unchanged (lowest-direct lock, export, venv, hashed install, editable install, the licence gate in that env). Record each step's figures and the resolved versions (a version unlike slice 01's is a stop).
- [x] **L1** locked part 1: `uv run pytest -q tests/test_geom_transforms.py tests/test_geom_graph.py tests/test_zmatrix_ring_scan.py`
- [x] **L2** locked part 2: `uv run pytest -q tests/test_bond_rules.py tests/test_bond_rules_tsopt.py tests/test_core_asset.py tests/test_core_elements.py tests/test_element_data_quantities.py tests/test_formal_charges.py tests/test_graph_key.py tests/test_isomorphism.py tests/test_lazy_exports.py tests/test_licence_gate.py tests/test_preflight_valence.py tests/test_preflight_validator.py tests/test_scan_fixtures.py tests/test_topology_diff.py tests/test_topology_stereo.py tests/rdkit_check`
- [x] **L3** locked part 3: `uv run pytest -q tests/test_records.py tests/test_runner_contract.py tests/test_runners.py tests/test_adapters.py tests/test_api_reference.py`
- [x] **L4** locked part 4: `uv run pytest -q tests/test_cli.py`
- [x] **L5-L8** floor parts 1-4: the same file lists, `<A2 floor python> -m pytest -q ...`, cwd `A2`.
- [x] **L9** `uv run python -I tools/licence_gate.py`
- [x] **L10** `uv run python -I tools/gen_api_reference.py --check`
- [x] **L11** `uv run ruff format --check src tests tools`
- [x] **L12** `uv run ruff check src tests tools`
- [x] **L13** `uv build` (first run = its measurement under the kill)
- [x] **L14** `uv run python -I tools/licence_gate.py --wheel dist/eta_chemkit-0.7.1-py3-none-any.whl`
- [x] Item 6's `git diff` checks. Stage explicit paths only (never `dist/`); `hypergraph_updater.py --from-diff`; proof with `hyper_spec.py proof`, each job's command, counts, wall, max RSS and exit.

## 4. The Negative Space (Constraints)

- **DO NOT** change any code but the version line, or any older test but the two pins.
- **DO NOT** edit `docs/handoff/`; **DO NOT** hand-edit `API_REFERENCE.md`.
- **DO NOT** call Q-A..Q-D TJ's answers (R10); **DO NOT** claim Python 3.13/3.14 results for v0.7.1 (R9), macOS, Windows or a real-engine run.
- **DO NOT** run any lane job outside the L1-L14/H1 list and rules above; **DO NOT** run the reinstall or floor setup by hand.
- **DO NOT** commit `dist/`. **DO NOT** `git add .`/`-A`/`-N`; no `--no-verify`, no amend, no tag, no push.

## Proof contract

- [ ] US6: `__version__ == "0.7.1"` and both pins pass (L2); CHANGELOG `[0.7.1]`, README, Living Master Plan and ROADMAP checked claim by claim against code, tests or slice 01's proof, with the rulings worded as lead rulings.
- [ ] US7: L1-L8 exit 0 with counts, wall and max RSS; floor pass and skip counts equal the locked counts per part; no known failure.
- [ ] US7: L9-L14 exit 0; the wheel's `Requires-Dist` unchanged from v0.7.0 (`numpy>=2.4.1`, `pydantic>=2.6`, typer only under `extra == 'cli'`).
- [ ] Item 6: `git diff v0.7.0 --stat -- src` names only the two files; `docs/handoff` and `core` diffs empty.
- [ ] H1's script text and per-step figures.

## Source material

- `missions/release-0.7.1/SPEC.md`: US6, US7, R8-R11, R13, §5.5, §5.6, §8.
- `missions/release-0.7.1/slices/01-settings-bool/` proof (the floor recipe and figures).
- `CHANGELOG.md` `[0.7.0]` (Known issue at line 111), `README.md:548`, `docs/Living_Master_Plan.md:28`, `docs/ROADMAP.md:17`.
- `missions/release-0.7.0/slices/10-release/SPEC.md` and `proof/01-guard.md` (the release pattern).

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- OPR.0.7.1.1 (the fix must be committed and audited before the release proves it).
