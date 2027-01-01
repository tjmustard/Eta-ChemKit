---
id: OPR.0.7.0.10
slice: 10-release
mission: release-0.7.0
status: active
stage: wip
verified: "2027-01-01 against scaffold (hyper_scope slice create)"
created: "2027-01-01"
intent: "Release v0.7.0: set __version__ and its pin, document the release in README, CHANGELOG, the Living Master Plan working copy and ROADMAP with every limit, deviation and open question and the Q-6 Mac check for TJ, and prove it with every part through the lane, the floor run, uv build and the wheel gate, and an empty git diff v0.6.0 -- docs/handoff."
depends_on: [OPR.0.7.0.3]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: eta_chemkit
parent: null
hacf_touches: [src/eta_chemkit/__init__.py, tests/test_core_asset.py, README.md, CHANGELOG.md, docs/Living_Master_Plan.md, docs/ROADMAP.md, "skills/eta-chemkit/**"]
hacf_oracle: [[timeout, "-s", KILL, "120", /usr/bin/time, "-v", uv, run, pytest, tests/test_geom_transforms.py, tests/test_geom_graph.py, tests/test_zmatrix_ring_scan.py, "-q"], [timeout, "-s", KILL, "120", /usr/bin/time, "-v", uv, run, pytest, tests/test_bond_rules.py, tests/test_bond_rules_tsopt.py, tests/test_core_asset.py, tests/test_core_elements.py, tests/test_element_data_quantities.py, tests/test_formal_charges.py, tests/test_graph_key.py, tests/test_isomorphism.py, tests/test_lazy_exports.py, tests/test_licence_gate.py, tests/test_preflight_valence.py, tests/test_preflight_validator.py, tests/test_scan_fixtures.py, tests/test_topology_diff.py, tests/test_topology_stereo.py, tests/rdkit_check, tests/test_api_reference.py, "-q"], [timeout, "-s", KILL, "120", /usr/bin/time, "-v", uv, run, pytest, tests/test_records.py, tests/test_runner_contract.py, tests/test_runners.py, tests/test_adapters.py, "-q"], [timeout, "-s", KILL, "120", /usr/bin/time, "-v", uv, run, pytest, tests/test_cli.py, "-q"], [uv, run, python, "-I", tools/gen_api_reference.py, "--check"], [uv, run, python, "-I", tools/licence_gate.py], [uv, build], [uv, run, python, "-I", tools/licence_gate.py, "--wheel", dist/eta_chemkit-0.7.0-py3-none-any.whl]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Release v0.7.0: version, documents, the Mac check and the release gates

## Intent

Set `__version__` to `0.7.0` with its pin, document the release (README, CHANGELOG `[0.7.0]` with every limit, deviation and open question, the Living Master Plan working copy, ROADMAP, the Q-6 Mac check for TJ), and prove it: every suite part through the lane separately, the lowest-direct floor run, `uv build` and the wheel gate, and an empty `git diff v0.6.0 -- docs/handoff`.

## Covers

US15

## 1. The Confidence Mandate

**Score: 9/10.** §5.9 allows exactly one older-test edit here (the pin), §1's deviation table, R5, R7, R9, R13, R16 and the Q list name every statement the documents must make, and §5.10 and §8 name every gate; no code changes but the version line. The point short of 10 is the lowest-direct floor run of all parts, whose resolution and timings are measured only here; a part over 120 s or a failure only on the floor is a stop for the lead.

## Mini-requirements

1. **Version** (US15, §5.9): `src/eta_chemkit/__init__.py` `__version__ = "0.7.0"` (the hatch version source); `tests/test_core_asset.py`'s pin `assert eta_chemkit.__version__ == "0.7.0"`, that line only. If `API_REFERENCE.md` renders the version, it is regenerated with `tools/gen_api_reference.py`, never edited by hand.
2. **README** (US15, US16, R23): the CLI's install line, `pip install 'eta-chemkit[cli]'` (Typer behind the optional extra; the base install has no typer), and what `eta-chem` does without it (exit 3, `MISSING_OPTIONAL_BACKEND`); the `eta-chem` commands and options of §5.3; the `--json` contract (the eight models, R13) and the exit table with the agent's reading order; R5's joint exit rule; R7's `mode` sentence; R16's four statements (no stdin, `--` ends options, paths shown as given, `--force` on a symlink replaces the link) and the 64 MiB input ceiling; `mace`/`uma` deferred; argparse under Q-1 B; "tested on 3.12-3.14" (R11); Linux proven, macOS unverified (Q-6); the skill and its reference; ruff as a dev-only tool. Each claim is checked against code or a test, listed in the proof as claim → file or test.
3. **CHANGELOG `[0.7.0]`**: Added (the CLI, built on Typer behind the optional `[cli]` extra (TJ Q-1 A), with the licence gate's package-scoped shellingham ISC admit and the missing-extra error of US16; the three CLI models, the skill, the generated reference, under Q-R A only: ruff dev-only with the gate's dev-only table and `.git-blame-ignore-revs`, per item 7); Changed (lazy core per Q-2 A, with R9's note that an import fault in `core` now surfaces at first attribute access); every deviation of §1's table with its reason; every limit (no stdin, no `mace`/`uma` runner, xtb `opt` and PySCF `energy` only, no Windows, macOS unverified, the 64 MiB ceiling, exit 2 carries no JSON); R13's FYI naming all eight schemas as candidates for TJ's v1.0.0 freeze list; Q-A and Q-6 listed as open and Q-1 and Q-R recorded as answered A.
4. **Q-6 Mac check for TJ** (Q-6 A): three commands TJ can run in a clean clone on a Mac, written in the Living Master Plan's Q-6 item and referenced from the CHANGELOG: `uv sync --frozen`; `uv run pytest tests/test_cli.py -q`; `uv run python -I tools/gen_api_reference.py --check`; with what a pass looks like (exit 0 each). None of them needs GNU `timeout` or `/usr/bin/time -v`.
5. **`docs/Living_Master_Plan.md`** (the working copy; the handoff copy untouched): v0.7.0 ticked, with the deviations, and the open items Q-A and Q-6, with Q-1 and Q-R recorded as answered A. **`docs/ROADMAP.md`**: v0.7.0 done, next release named as the handoff plans it.
6. **Gates** (§5.10, §8): parts 1, 2 (with `tests/test_api_reference.py`) and 3, and `tests/test_cli.py` as slice 05 recorded (in part 3 or as part 4), each separately through the lane under 120 s; the lowest-direct floor env (ADR-0004) runs the same parts separately through the lane, with licences of any version not in `uv.lock` read first and recorded; `gen_api_reference.py --check`; the ruff checks of item 7 (Q-R A only); the licence gate; `uv build`, then the gate with `--wheel dist/eta_chemkit-0.7.0-py3-none-any.whl`; `ERROR_CODES` has 56 entries; `git diff v0.6.0 -- docs/handoff` is empty; files under `core`, `geom`, `validators`, `runners`, `logging` and `adapters` differ from `v0.6.0` only by slice 02's restyle commit under Q-R A (`git diff <restyle-sha> HEAD` over those paths is empty), and not at all under Q-R B (`git diff v0.6.0 HEAD` over those paths is empty).
7. **ruff branch** (mission Q-R, R22), decided by the state of slices 01-03 when this slice starts: **A** (01-03 audited): `ruff format --check` and `ruff check` on `src tests tools` exit 0 through the lane; the CHANGELOG lists ruff as a dev-only tool with its pinned version and the admitted crate set, the gate's dev-only table and `.git-blame-ignore-revs`. **B** (01-03 closed as deferred by a replan that moves this slice's dependency to OPR.0.7.0.9): no ruff in `pyproject.toml` or `uv.lock`, no dev-only table, no restyle; the CHANGELOG and README say ruff is not used in this release (TJ's answer to Q-R), and the Living Master Plan lists it as a dropped item. Either way the proof names the branch taken. Anything else (01-03 neither audited nor closed) is a stop for the lead.
8. **Versioning rule** (lead notes 10:24Z and later, TJ's rule via advisor rows `qitem-20270101102330-55e8243d4cc644ab` and `qitem-20270101102510-49a2984ca2c1466c`, quoted in `NOTES.md`): the Living Master Plan and the CHANGELOG's conventions state TJ's minor-change test (a point release 0.x.y fixes or adjusts something that exists; the next 0.x adds something new a user would use), that handoff milestones keep their numbers, and that the runner update after v0.7.0 is v0.8.0.

## 3. Implementation Plan (Task List)

- [x] Move the pin in `tests/test_core_asset.py` to `"0.7.0"` first; run part 2 through the lane and record the failure.
- [x] Bump `__version__`; regenerate `API_REFERENCE.md` if `--check` fails (item 1).
- [x] README, CHANGELOG, Living Master Plan working copy, ROADMAP, the Mac check (items 2-5); the claim-by-claim check.
- [x] Every part separately through the lane; the floor run; `uv build` and the wheel gate; the remaining gates of item 6.
- [x] `hypergraph_updater.py --from-diff`; write the proof with `hyper_spec.py proof`, with each part's counts, wall time and max RSS.

**Operating notes.** Every test run goes through the host heavy-job lane under `timeout -s KILL 120 /usr/bin/time -v`, one part per command, never the whole suite; a part killed at 120 s is a stop for the lead. Stage explicit paths only (never `dist/`). No tag, no push: both wait for TJ's go. No `--no-verify`.

## 4. The Negative Space (Constraints)

- **DO NOT** change any code but the version line, or any older test but the pin (§5.9); a failing gate that needs a code change is a stop for the lead.
- **DO NOT** edit `docs/handoff/`; the Living Master Plan change goes to `docs/Living_Master_Plan.md` only.
- **DO NOT** hand-edit `API_REFERENCE.md`.
- **DO NOT** claim macOS, Windows, a real-engine run or Python outside 3.12-3.14 as tested.
- **DO NOT** run the whole suite in one command. **DO NOT** commit `dist/`. **DO NOT** use `git commit --no-verify`.

## Proof contract

- [ ] US15: `__version__ == "0.7.0"` and its pin pass; README and CHANGELOG are checked claim by claim against code, with every limit, deviation, R9 note, R13 FYI and open question (Q-A, Q-6; Q-1 and Q-R recorded as answered A); the Living Master Plan working copy ticks v0.7.0 and lists the open items; ROADMAP updated; the Q-6 Mac check is written for TJ; `git diff v0.6.0 -- docs/handoff` is empty.
- [ ] Parts 1, 2 and 3 and `tests/test_cli.py` pass separately through the lane under 120 s, on the locked env and on the floor env, with counts, wall time and max RSS recorded.
- [ ] `uv build` succeeds and the licence gate with `--wheel` on `dist/eta_chemkit-0.7.0-py3-none-any.whl` exits 0; the gate, `gen_api_reference.py --check`, `ERROR_CODES` count 56; protected packages changed only as item 6 states for the branch taken.
- [ ] R23: `pyproject.toml`'s gate `admit` table holds the shellingham ISC entry with TJ's decision row, `[cli]` holds typer and its tree is locked, and the licence gate (locked and `--wheel`) exits 0; the wheel's `Requires-Dist` carries typer only under `extra == "cli"`.
- [ ] Item 7: the proof names the Q-R branch taken and shows its evidence (A: both ruff commands exit 0 and the CHANGELOG entry; B: no ruff in `pyproject.toml`/`uv.lock` and the not-used statements).
- [ ] Item 8: the versioning rule is in the Living Master Plan and the CHANGELOG conventions, quoting TJ's test.

## Source material

- `missions/release-0.7.0/SPEC.md` §1 (deviations), §3, §5.3, §5.9, §5.10, §8, US15, R5, R7, R9, R11, R13, R16, R20, R22, R23, US16, Q-1, Q-A, Q-6, Q-R; lore ADR-0004.
- `missions/release-0.7.0/NOTES.md` (slice 05's part choice, the lead's Q-R and versioning notes); `.git-blame-ignore-revs` (slice 02's restyle sha).
- `docs/handoff/` (read only), `docs/Living_Master_Plan.md`, `docs/ROADMAP.md`, `README.md`, `CHANGELOG.md`.

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- OPR.0.7.0.3 (replan R22: the ruff chain 01-03 runs after slice 09, so this dependency also orders the release after the skill). If TJ answers Q-R B, a replan closes 01-03 as deferred and moves this dependency to OPR.0.7.0.9.
