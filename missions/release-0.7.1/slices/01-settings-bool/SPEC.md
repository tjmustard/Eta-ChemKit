---
id: OPR.0.7.1.1
slice: 01-settings-bool
mission: release-0.7.1
status: active
stage: wip
verified: "2027-01-01 against scaffold (hyper_scope slice create)"
created: "2027-01-01"
intent: "Make a bool, int, float and str in CalculationRecord.settings keep their exact types through JSON, python mode and the JSONL log on both the floor and locked envs, with a dict[str, Any]-returning private field_serializer in records.py, proven red-first on the floor, byte-identical to v0.7.0 on the locked env by a provenance-checked oracle, and with dev pytest>=8 re-locked."
depends_on: []
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: compiled
node_id: logging
parent: null
hacf_touches: [src/eta_chemkit/logging/records.py, tests/test_records.py, pyproject.toml, uv.lock]
hacf_oracle: [[timeout, "-s", KILL, "120", /usr/bin/time, "-v", uv, run, pytest, "-q", tests/test_records.py], [timeout, "-s", KILL, "120", /usr/bin/time, "-v", uv, run, python, "-I", tools/gen_api_reference.py, "--check"], [timeout, "-s", KILL, "120", /usr/bin/time, "-v", uv, run, pytest, "-q", tests/test_records.py, tests/test_runner_contract.py, tests/test_runners.py, tests/test_adapters.py, tests/test_api_reference.py]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Settings values serialise by runtime type, proven red-first on the floor and byte-identical to v0.7.0 on the locked env

## Intent

Make a bool, int, float and str in `CalculationRecord.settings` keep their exact types through JSON, python mode and the JSONL log on both the floor and locked envs, with a `dict[str, Any]`-returning private `field_serializer` in `records.py`, proven red-first on the floor, byte-identical to v0.7.0 on the locked env by a provenance-checked oracle, and with dev `pytest>=8` re-locked.

## Covers

US1, US2, US3, US4, US5

## 1. The Confidence Mandate

**Score: 9/10.** The mission's R1-R8, R11-R13 and §5.3-§5.6 fix the mechanism, its name and return type, the test values, the oracle and its provenance, the floor recipe and every lane job below. The point short of 10 is R1 on pydantic-core 2.16.1, measured only here by the floor red/green; if R1 and an equivalent inside `records.py` both fail, stop for the lead.

## Mini-requirements

1. **Dev pytest** (US5): `pyproject.toml` `[dependency-groups] dev` changes `"pytest"` to `"pytest>=8"`, nothing else. `uv lock`; `git diff -- uv.lock` shows specifier lines only, every resolved version unchanged, else stop.
2. **Tests first** (US1, US2, R5, R8, R11), added to `tests/test_records.py`, existing tests unchanged:
   - for each map of mission §5.4's type-test list: the `model_dump_json()` text has the JSON literal expected for each value (`true`/`false`; integers without a point; floats as floats), and `model_validate_json` gives back `type(...) is` the written type with equal `repr`;
   - `model_dump()` of the mixed record: each value's `type(...) is` the written type;
   - `append_jsonl` then `read_jsonl` (in `tmp_path`) of the mixed record: the line's text and the types;
   - a JSONL line holding `"flag":1.0` in `settings` reads back with `type(...) is float` (R8);
   - `IntEnum` and `StrEnum` members in `settings`: measure what strict validation does on both envs first, then pin it (refused: the test expects the refusal; accepted: the test pins the read-back type). Different outcomes on the two envs stop the slice.
   - no skip, skipif or xfail keyed on the Pydantic version (R11).
3. **The serialiser** (US1, US2, R1): on `CalculationRecord`, `@field_serializer("settings")` on a method named `_settings_by_runtime_type`, returning `dict(value)`, return annotation `dict[str, Any]`. Nothing else in `src` changes.
4. **Red/green on the floor** (R3, mission §5.6): the floor env is built from scratch copy `A` (`git archive HEAD` plus the working `pyproject.toml`) by the host-queue job; the new `tests/test_records.py` copied in and run: the new bool/type tests fail, the rest pass (red). After item 3, the fixed `records.py` copied in, and floor part 3 passes (green). sha256 of every copied file recorded and equal to the committed file.
5. **US3 oracle** (US3, US4, R2, R6, R12): mission §5.3 exactly: `us3.py` in scratch outside both trees; four runs (locked-old, locked-new, floor-old, floor-new); provenance lines checked; locked record lines `cmp`-identical with both sha256; indent-2 mixed record identical; locked-old lines read back `==` and type-identical by the new code; validation schema and annotation identical; serialization schema differs only in `settings`' value schema, shown before and after; floor control: bool records differ, any other floor difference only where the old bytes mistyped a value, else stop. `us3.py`'s full text goes into the proof, not into the repo.
6. **Contract surface** (US4): `uv run python -I tools/gen_api_reference.py --check` exit 0, no regeneration.

## 3. Implementation Plan (Task List)

Lane jobs are numbered **L1-L10** and run **one after another, each in its own Bash call**, each as
`timeout -s KILL 120 /usr/bin/time -v <cmd>`: never as parallel tool calls, never in the background,
each under 60 s and 300 MB; any over 50 s is reported before it is repeated; a killed job is not
retried (host queue, tell the lead). **H1** is the one host-queue job. File copies, `git`, `cmp`,
`sha256sum` and `grep` are not lane jobs. The whole suite never runs at once.

- [ ] Edit `pyproject.toml` (item 1). **L1** `uv lock` (first run = its measurement). Check the `uv.lock` diff.
- [ ] Scratch `A` = `git archive HEAD` + working `pyproject.toml`; scratch `V` = `git archive v0.7.0`. Both outside the repo.
- [ ] **H1** (host queue, `hacf-host.py job run --job chemkit-opr-0-7-1-1-floor -- bash <scratch>/floor-setup.sh`): in `A`, each step under `/usr/bin/time -v`: `uv lock --resolution lowest-direct`; `uv export --frozen`; `uv venv --python 3.12`; hashed install; editable project install; the licence gate in that env. Record each step's wall, max RSS and exit, and the resolved pydantic, pydantic-core, numpy, annotated-types and pytest versions (mission §5.6: a new version is a stop).
- [ ] Write item 2's tests in the repo. Measure the subclass behaviour inside the red runs below (the test asserts what it sees; compare the two envs' outcomes).
- [ ] Copy `tests/test_records.py` into `A`. **L2** floor red: `<A floor python> -m pytest -q tests/test_records.py` (cwd `A`): new type tests fail, the rest pass.
- [ ] **L3** locked, before the fix: `uv run pytest -q tests/test_records.py`: all pass (the new tests guard the locked env).
- [ ] Item 3, the serialiser.
- [ ] Copy `src/eta_chemkit/logging/records.py` into `A`. Write `us3.py` in scratch.
- [ ] **L4** locked-old: `<repo>/.venv/bin/python <scratch>/us3.py --out <scratch>/locked-old.txt` (cwd `V`, `PYTHONPATH=V/src`, no `-I`).
- [ ] **L5** locked-new: `<repo>/.venv/bin/python <scratch>/us3.py --out <scratch>/locked-new.txt --read-back <scratch>/locked-old.txt` (cwd repo).
- [ ] **L6** floor-old: `<A floor python> <scratch>/us3.py --out <scratch>/floor-old.txt` (cwd `V`, `PYTHONPATH=V/src`, no `-I`).
- [ ] **L7** floor-new: `<A floor python> <scratch>/us3.py --out <scratch>/floor-new.txt` (cwd `A`).
- [ ] Compare per mission §5.3 (`cmp`, `sha256sum`, provenance lines).
- [ ] **L8** `uv run python -I tools/gen_api_reference.py --check`.
- [ ] **L9** locked part 3: `uv run pytest -q tests/test_records.py tests/test_runner_contract.py tests/test_runners.py tests/test_adapters.py tests/test_api_reference.py`.
- [ ] **L10** floor part 3, same files, `<A floor python> -m pytest -q ...` (cwd `A`, after the sha256 check of the copies). Pass and skip counts equal L9's.
- [ ] Stage explicit paths (`src/eta_chemkit/logging/records.py`, `tests/test_records.py`, `pyproject.toml`, `uv.lock`, the ledger file and the slice's own files); `hypergraph_updater.py --from-diff`; proof with `hyper_spec.py proof`, with each job's command, wall, max RSS and exit.

## 4. The Negative Space (Constraints)

- **DO NOT** touch `core/`, the `settings` annotation, the union order or validation.
- **DO NOT** annotate the serialiser's return with the union, or give the method a public name.
- **DO NOT** branch on the Pydantic version, in `src` or tests.
- **DO NOT** run the `-old` US3 runs with `-I` or under `uv run` from the repo.
- **DO NOT** commit `us3.py`, its outputs, or any scratch file.
- **DO NOT** change any resolved version in `uv.lock`, or any runtime dependency.
- **DO NOT** run any lane job outside the L1-L10/H1 list and rules above; **DO NOT** run floor setup by hand.
- **DO NOT** read Pydantic's source. **DO NOT** `git add .`/`-A`/`-N`; no `--no-verify`, no amend, no push.

## Proof contract

- [ ] US1: on the floor, L2 shows the new type tests failing before R1 and L10 shows them passing after; on the locked env L3 and L9 pass; the existing round-trip test unchanged and passing on both.
- [ ] US2: the JSONL, python-mode and old-floor-line (`1.0` reads as `float`) tests pass on both envs (L9, L10).
- [ ] US3: locked-old and locked-new record lines `cmp`-identical with both sha256, indent-2 included; provenance lines show `V` and `0.7.0` for the old runs and the repo/`A` for the new; locked-old lines read back type-identical; floor control shows bool records differing; `us3.py`'s text in the proof.
- [ ] US4: annotation and validation schema identical; serialization schema diff limited to `settings`' value schema, shown before and after; L8 `--check` exit 0 with no regeneration.
- [ ] US5: `pyproject.toml` dev `pytest>=8`; the `uv.lock` diff specifier-only; H1's floor resolves pytest 8.0.0 and the v0.7.0 versions, with no scratch edit to `pyproject.toml`.
- [ ] Lane: L1-L10 each with command, wall, max RSS and exit, all under 60 s and 300 MB; H1's per-step figures and its script text.

## Source material

- `missions/release-0.7.1/SPEC.md`: R1-R8, R11-R13, §5.3-§5.6, US1-US5.
- `src/eta_chemkit/logging/records.py:77-170`, `tests/test_records.py`, `pyproject.toml:27`, `cli/main.py:480`.
- `missions/release-0.7.0/slices/10-release/proof/01-guard.md` (the floor recipe, part 3's files and figures).
- Lore ADR-0004 (floor env), ADR-0035 (JSONL record format).

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- none (first slice of the mission; base 9ac7b16).
