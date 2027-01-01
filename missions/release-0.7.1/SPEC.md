---
id: OPR.0.7.1
mission: release-0.7.1
stage: wip
verified: "2027-01-01 against scaffold (hyper_scope mission create)"
created: "2027-01-01"
intent: "v0.7.1 point release: a bool in CalculationRecord.settings round-trips as a bool on every Pydantic the project declares (pydantic>=2.6), without changing the record format or the dependency range."
depends_on: []
hacf_schema: 1
hacf_type: SuperPRD
hacf_status: compiled
node_id: null
lore_refs: [ADR-0004, ADR-0035]
hacf_source: {draft: spec/active/Draft_PRD.md}
---

# SuperPRD: Release v0.7.1, the settings bool round trip on the Pydantic floor

## Intent

v0.7.1 point release: a bool in `CalculationRecord.settings` round-trips as a bool on every Pydantic the project declares (`pydantic>=2.6`), without changing the record format or the dependency range.

## 1. Introduction & Goals

**Problem.** On the lowest-direct floor env (pydantic 2.6.0, pydantic-core 2.16.1),
`CalculationRecord.settings` serialises a Python `True` as `1.0`, so a record read back from its JSON
line holds a float where the caller wrote a bool. The failing test is
`tests/test_records.py::test_settings_int_float_and_bool_types_survive_a_round_trip`. The locked env
(pydantic 2.14.4) passes. The defect exists since v0.5.0; v0.7.0 shipped it as a Known issue
(CHANGELOG `[0.7.0]`, README tested-on note, `missions/release-0.7.0/slices/10-release/proof/01-guard.md`).

**Cause.** `settings` is `FrozenMap[str, str | int | float | bool]` (`src/eta_chemkit/logging/records.py:104`).
`FrozenMap`'s core schema (`src/eta_chemkit/core/frozen.py`) serialises through the union's serialiser,
which picks the member. Validation is not at fault: the JSON text already holds `1.0`. Pydantic's
changelog (MIT; read by the architect 2027-01-01) has 2.6.0 "Use stricter serializer for unions of
simple types" and 2.9.0 "Try each option in `Union` serializer before inference"; no entry names the
fixing release.

**Solution.** Serialise `settings` values by their runtime type with a `field_serializer` on
`CalculationRecord.settings` in `records.py` (Q-A A, R1). The annotation, validation and every byte
written on the locked env stay as they are. The direct `pydantic>=2.6` floor does not move. Dev
`pytest` gets the floor `>=8` the floor run already needed (Q-B A). Then release v0.7.1.

**Audience.** Users on an older Pydantic (2.6 to 2.8 at least) who write `CalculationRecord`s with bool
settings; the floor-env proof (ADR-0004), green again on every part.

**Goals.**
1. A bool, int, float and str in `settings` keep their exact Python types through `model_dump_json()`
   then `model_validate_json()`, through `model_dump()`, and through `append_jsonl` then `read_jsonl`,
   on the locked env and on the floor env.
2. Nothing already written changes meaning: on the locked env the JSONL bytes of any record are
   identical to v0.7.0's, and lines v0.5.0-v0.7.0 wrote read back as they did. The read half is proved
   by the existing `tests/test_records.py` (unchanged), by US3's v0.7.0-written lines, and by one new
   test that a floor-written `"flag":1.0` line reads back as a `float` (R8).
3. The floor env passes every suite part with no known failure and the same skip count as the locked env.

## 2. Confidence Mandate

**Score: 9/10.** The defect, its test and its environment are measured (v0.7.0 slice 10 proof); the
fix sits in one field of one model in node `logging`; every red-team finding has a resolution below
that names its rule and its check. The point short of 10: that a `dict[str, Any]`-returning serialiser
gives `true` on pydantic-core 2.16.1 is from Pydantic's documented inference, not yet measured; slice
01's red/green run on the floor is the measurement, and if it does not hold the slice stops for the
lead (R1, §7).

### Settled: lead rulings under TJ's standing rule (do not re-ask)

From `lead-rulings.md` (01-01 13:47Z, kept with the drafts), taken as the recommended defaults under
TJ's standing rule of 12-31 (row qitem-20261231201149-02a7b3d1c11e1e01: "Everything should be
building."). TJ had them as an FYI; they are **lead rulings, not TJ's answers** (F9), and every public
document says so in those words.

- **Q-A = A.** Fix the serialisation in `records.py` with a `field_serializer` on
  `CalculationRecord.settings`; the `pydantic>=2.6` floor stays.
- **Q-B = A.** Dev `pytest>=8` goes in.
- **Q-C = B.** `read_xyz` quoting the offending line stays out (later release).
- **Q-D = B.** The pre-help placeholder message stays out (later release).

The red team found no evidence against any of them (F10).

### Resolutions of the red-team report (68a392a)

Each takes the red team's recommended fix as the default, under the same standing rule (resolve,
01-01; none is push, spend, science judgement, a real fork or a licence exception).

| R | Finding | Resolution (binding on the slices) |
|---|---|---|
| R1 | draft R1, F5, F6 | The serialiser is `@field_serializer("settings")` on `CalculationRecord`, a method named with a leading underscore (`_settings_by_runtime_type`, so `tools/gen_api_reference.py` does not publish it), returning `dict(value)` with the return annotation **`dict[str, Any]`**. A return annotation naming the union is a defect. It applies in JSON and python modes; key order is insertion order. If it does not turn the floor green, the builder may try an equivalent inside `records.py` that keeps US1-US4; anything needing `core/`, a changed annotation, a reordered union or a Pydantic version check stops for the lead. |
| R2 | F1 (High) | US3's oracle proves its own provenance (§5.3). One record-building script, kept outside both trees, uses only public API present in v0.7.0 and fixes every field explicitly (`chemkit_version`, `started_at`, `run_id`, ...). The v0.7.0 process runs with cwd = a `git archive v0.7.0` scratch dir and `PYTHONPATH=<that dir>/src`, **without `-I`** and not under `uv run` from the repo; it prints `eta_chemkit.__file__` (must be under the v0.7.0 scratch dir) and `eta_chemkit.__version__` (must be `0.7.0`). The new-code process prints its own path and version. Each process writes a file; the proof compares them with `cmp` and gives both sha256. Control: on the **floor** env the bool-holding records must **differ** between the v0.7.0 and new code; if they do not, the comparison ran the same code twice and US3 fails. |
| R3 | F2 | Red-first on the floor uses a scratch copy, not a red commit: `git archive HEAD` into a scratch dir, copy in the working `pyproject.toml` (with US5's `pytest>=8`) **before** the floor lock, build the floor env with the project editable from that copy, copy in the new `tests/test_records.py` and run it (red), then copy in the fixed `records.py` and run again (green). An editable install needs no rebuild for `.py` changes. The proof records the sha256 of each copied file and shows they equal the committed files. |
| R4 | F3 | Every lane job is listed in its slice, in order, one per line, each with its own wrapper (§5.5). Floor env setup, never measured, goes to the host heavy-job queue as one job, not by hand. The reinstall after the version bump is a planned job. |
| R5 | F4 | Type tests and the US3 byte set cover the edges (§5.4). The indented CLI path (`model_dump_json(indent=2)`, `cli/main.py:480`) gets one byte comparison for the mixed record. "Large int" means `2**63 - 1` and `-(2**63)` in the tests (both envs); `2**63` is in the US3 byte set and its floor behaviour is measured and recorded, not asserted by a test. Subclass values (`IntEnum`, `StrEnum`; `bool` cannot be subclassed) are measured first; a test pins what strict validation does with each, and that outcome must be the same on both envs, or the slice stops for the lead. |
| R6 | F6 | `model_json_schema(mode="serialization")` **will** change for `settings` values (the four-type `anyOf` becomes an untyped value). The proof shows the value schema before and after; no other key of the serialization schema may change. The validation-mode schema is unchanged (US4). |
| R7 | F7 | Slice 01 touches nodes `logging` (`records.py`, `tests/test_records.py`) and `eta_chemkit` (`pyproject.toml`, `uv.lock`); blast radius `agent_skill, cli, eta_chemkit, logging, runners`. |
| R8 | §1 of report | A test pins §3's "not migrated": a line holding `"flag":1.0` reads back with `type(...) is float`. The CHANGELOG says old floor-written lines still compare `==` to new ones (`True == 1.0`, equal hashes) while holding a float. |
| R9 | F8 | README's tested-on note is reworded (option b, no lane time): it states which release measured what ("the generated reference check and its test on Python 3.13 and 3.14 as of v0.7.0; v0.7.1 re-checked on 3.12, locked and floor"). No 3.13/3.14 runs in this release. |
| R10 | F9 | The Living Master Plan working copy, CHANGELOG and ROADMAP record Q-A..Q-D as "lead ruling under TJ's standing rule (defaults taken)", never as TJ's answers. |
| R11 | §6 of report | No `skip`, `skipif` or `xfail` keyed on the Pydantic version, in `src` or in tests. Floor part 3's pass and skip counts equal the locked env's. |
| R12 | §6 of report | The US3 script is not committed as code under `tools/` or `tests/`. Its full text goes in the slice 01 proof, so the auditor can re-run it. No fixture produced by running code is committed. |
| R13 | §8 of report | `git diff v0.7.0 --stat -- src` names only `src/eta_chemkit/logging/records.py` and `src/eta_chemkit/__init__.py`. |

### Questions for TJ

None. Q-A..Q-D are ruled; R1-R13 are defaults under the standing rule. An answer from TJ other than a
default is a replan.

## 3. Scope

### In scope
- `src/eta_chemkit/logging/records.py`: the `settings` serialiser (R1).
- `tests/test_records.py`: new tests on the JSON **text** and the read-back **types** (`type(...) is`,
  never only `==`), for `model_dump_json`, `model_dump()` and `append_jsonl`/`read_jsonl`, over §5.4's
  values; the subclass pin (R5); the old-floor-line pin (R8). The existing round-trip test stays unchanged.
- `pyproject.toml`: dev `pytest>=8` (Q-B A); `uv.lock` re-locked, resolved versions unchanged.
- Release: `__version__ = "0.7.1"` and its two pins (`tests/test_core_asset.py:1719`,
  `tests/test_lazy_exports.py:81`); CHANGELOG `[0.7.1]`; README tested-on note (R9); the Living Master
  Plan working copy ticks v0.7.1 (line 28's "The v0.7.1 architect decides" becomes the decision, R10);
  ROADMAP moves v0.7.1 from Planned to done.

### Out of scope
- Raising the direct pydantic floor, any other dependency range, any new dependency.
- `core/frozen.py` and every other `FrozenMap` field.
- Rewriting records written with `1.0` by the bug (a float `1.0` cannot be told from a real one).
- Q-C, Q-D, the single version pin in tests (NOTES follow-up 3), anything new for users (v0.8.0).
- A new record schema version; Python 3.13/3.14 runs (R9).

## 4. User Stories (Atomic)

- **US1 (P0).** As a user on pydantic 2.6.0, I want a bool in `settings` to read back as a bool. *Acceptance:* On the floor env and the locked env: for each map of §5.4, `model_dump_json()` text has JSON `true`/`false` for bools, integers without a decimal point, floats as floats; `model_validate_json` of it gives back values whose `type(...) is` the written type and whose `repr` equals the written value's (so `-0.0` stays `-0.0`). The existing `test_settings_int_float_and_bool_types_survive_a_round_trip` passes unchanged. On the floor, the new tests fail before R1 and pass after.
- **US2 (P0).** As a user, I want the log file path and python mode to keep the types too. *Acceptance:* `append_jsonl` then `read_jsonl` of the mixed record: the line's text has `true`/`false` and the types read back exactly, on both envs. `model_dump()` gives values with the same exact types. A line holding `"flag":1.0` reads back as a `float` (R8).
- **US3 (P0).** As a user with v0.5.0-v0.7.0 logs, I want them to read and write exactly as before. *Acceptance:* Locked env: for §5.4's US3 record set, the new code's `model_dump_json()` bytes, and `model_dump_json(indent=2)` bytes of the mixed record, equal v0.7.0's for the same records (`cmp` exit 0, both sha256), under R2's provenance rules. Each v0.7.0 line reads back `==` and type-identical under the new code. `record_schema` values unchanged. Floor control: bool records differ between v0.7.0 and new code; any other floor difference is allowed only where the v0.7.0 bytes mistyped a value, else stop.
- **US4 (P0).** As the project, I want the model's contract surface unchanged. *Acceptance:* `CalculationRecord.model_fields["settings"].annotation` and `model_json_schema()` (validation mode) equal v0.7.0's on the locked env (printed by both US3 processes, compared); the serialization-mode change is only `settings`' value schema, shown before and after (R6); `tools/gen_api_reference.py --check` exit 0 with no regeneration, run in slice 01; existing `tests/test_records.py` tests pass unchanged.
- **US5 (P1).** As the project, I want the floor env built from the repo as is. *Acceptance:* Dev `pytest>=8` in `pyproject.toml`; `uv lock` leaves every resolved version unchanged (the `uv.lock` diff is specifier lines only); lowest-direct resolves pytest 8.0.0 with no scratch edit.
- **US6 (P0).** As TJ, I want v0.7.1 released and documented. *Acceptance:* `__version__ == "0.7.1"`, both pins; CHANGELOG `[0.7.1]` with **Fixed** (the bool round trip on older Pydantic, since v0.5.0; old floor-written `1.0` stays a float and compares equal, R8), **Changed** (dev `pytest>=8`), the rulings as lead rulings (R10) and the data-licence line; README tested-on note per R9 without the known failure; Living Master Plan v0.7.1 ticked with Q-A..Q-D as lead rulings; ROADMAP v0.7.1 done.
- **US7 (P0).** As the operator, I want the gate green inside the lane. *Acceptance:* Locked env: parts 1-4 each exit 0. Floor env: parts 1-4 each exit 0, no known failure, skip counts equal the locked env's (R11). Licence gate exit 0; `uv build` and the wheel gate on `dist/eta_chemkit-0.7.1-py3-none-any.whl` exit 0; `gen_api_reference.py --check` exit 0; `ruff format --check` and `ruff check` on `src tests tools` exit 0. Every by-hand job under 60 s and 300 MB per §5.5.

## 5. Technical Specifications

### 5.1 Architecture

R1 is the whole code change. Why not reorder the union: it changes the annotation (US4) and relies on
a member order that moved between Pydantic 2.6 and 2.9. Why not fix `FrozenMap`: `core` has a 20-node
blast radius, no other `FrozenMap` field has a bool in a union, and it would touch every model's
serialization schema. Validation is untouched: on the floor, JSON `true` already validates to `bool`.

### 5.2 Blast radius (ledger, `hyper_ledger.py impact`)
- `records.py`, `tests/test_records.py` -> node `logging`; blast radius `agent_skill, cli, logging, runners`.
- `pyproject.toml`, `uv.lock` -> node `eta_chemkit`; blast radius `agent_skill, eta_chemkit` (R7).
- `core/frozen.py` (not touched): 20 nodes.

### 5.3 The US3 oracle (R2, R12)
- Scratch dir `V` = `git archive v0.7.0` extracted outside the repo. Scratch dir `A` = slice 01's floor
  copy (R3). The script `us3.py` lives in a third scratch location, in neither tree.
- `us3.py --out <file>` builds §5.4's US3 records with every field fixed, writes, one per line:
  `eta_chemkit.__file__`, `eta_chemkit.__version__`, the pydantic and pydantic-core versions, each
  record's `model_dump_json()`, the mixed record's `model_dump_json(indent=2)`,
  `repr(CalculationRecord.model_fields["settings"].annotation)`, and the validation- and
  serialization-mode `model_json_schema()` as sorted-key JSON. It also reads each line it wrote back
  and asserts type identity.
- Runs (each a lane job): locked-old (`<repo>/.venv/bin/python us3.py`, cwd `V`, `PYTHONPATH=V/src`),
  locked-new (`<repo>/.venv/bin/python us3.py`, cwd repo), floor-old (floor python, cwd `V`,
  `PYTHONPATH=V/src`), floor-new (floor python, cwd `A`). No `-I` on the `-old` runs.
- Compare: the provenance lines first (old `__file__` under `V`, version `0.7.0`; new under the repo or
  `A`, version `0.7.0` in slice 01); then the record lines: locked old vs new identical (`cmp` on the
  record-line extract, both sha256); validation schema and annotation identical; serialization schema
  differs only in `settings`' value schema; floor bool records differ (control).
- Also read back each locked-old line with the new code (in the locked-new run, from the old output file).

### 5.4 Values (R5)
- Type tests (pytest, both envs): `{"t": True}`, `{"f": False}`, `{"z": 0, "o": 1, "x": 1.0, "b": True}`,
  `{"nz": -0.0}`, `{"big": 1e16}`, `{"tiny": 5e-324}`, `{"imax": 2**63 - 1, "imin": -(2**63)}`,
  `{"s1": "1", "st": "true"}`, and the draft's mixed map `{"n": 2, "x": 1.0, "flag": True, "off": False, "name": "organic"}`.
- US3 record set: settings empty; each of the four types alone; the mixed map; every map above;
  `{"huge": 2**63}`; a negative float; a unicode str; one ck-record/2 record.
- Subclasses (measured first, then pinned): an `IntEnum` member and a `StrEnum` member. (`bool` cannot
  be subclassed in Python, so the report's bool-subclass case does not arise.)

### 5.5 Lane rules (R4; the operator's grant is at three strikes)
- A lane job is any command that runs uv, python, pytest or ruff. `git`, `cp`, `cmp`, `sha256sum` and
  `grep` are not. HACF's own `.agents/scripts` calls run by hand as in v0.7.0, one at a time, never
  beside a lane job.
- Every by-hand lane job: its own `timeout -s KILL 120 /usr/bin/time -v <cmd>`; one after another in
  separate commands; never parallel tool calls, never in the background; each under 60 s and 300 MB;
  any run over 50 s reported before it is repeated; the whole suite never at once. A killed job is not
  retried: it goes to the host queue and the lead is told.
- Suite parts (v0.7.0 slice 10 layout, the lead's):
  - Part 1: `tests/test_geom_transforms.py tests/test_geom_graph.py tests/test_zmatrix_ring_scan.py`
  - Part 2: `tests/test_bond_rules.py tests/test_bond_rules_tsopt.py tests/test_core_asset.py tests/test_core_elements.py tests/test_element_data_quantities.py tests/test_formal_charges.py tests/test_graph_key.py tests/test_isomorphism.py tests/test_lazy_exports.py tests/test_licence_gate.py tests/test_preflight_valence.py tests/test_preflight_validator.py tests/test_scan_fixtures.py tests/test_topology_diff.py tests/test_topology_stereo.py tests/rdkit_check`
  - Part 3: `tests/test_records.py tests/test_runner_contract.py tests/test_runners.py tests/test_adapters.py tests/test_api_reference.py`
  - Part 4: `tests/test_cli.py`
  Measured in v0.7.0: 15-33 s, 60-173 MB.
- Floor env setup (lowest-direct lock, export, venv, hashed install, editable install, the licence gate
  in that env) has never been measured. It runs as **one host heavy-job queue job**
  (`hacf-host.py job run`, path in the run record), a script kept in scratch with each step under
  `/usr/bin/time -v`, its text in the proof. Its measured figures are recorded; they do not make it a
  by-hand job in this release.
- Repo `uv lock` (slice 01) runs by hand; its first run is its measurement under the 120 s kill.
- After the version bump (slice 02), `uv sync --offline --reinstall-package eta-chemkit` and the fresh
  floor build run together in one host-queue job, before any part.

### 5.6 The floor recipe (ADR-0004; R3)
`git archive HEAD` into scratch `A`; copy in the slice's working files (listed, sha256 recorded);
`uv lock --resolution lowest-direct`; `uv export --frozen`; `uv venv --python 3.12`; hashed install;
the project editable so the console script exists. The repo's `uv.lock` and `.venv` are untouched. If
the resolution differs from v0.7.0's (pydantic 2.6.0, pydantic-core 2.16.1, numpy 2.4.1,
annotated-types 0.9.0, pytest 8.0.0), each new version's licence is read and recorded before anything
runs in that env, and a new version is a stop for the lead.

### 5.7 Contracts
- JSONL record lines (ADR-0035): unchanged bytes on the locked env (US3); on Pydantic versions with the
  bug, new lines carry `true`/`false` where they carried `1.0`/`0.0`. That is the fix, in the CHANGELOG.
- `CalculationRecord` fields, annotations, validation, `record_schema`: unchanged.
- Install range: unchanged (`pydantic>=2.6`, `requires-python >=3.12`).

### 5.8 Licence record
pydantic 2.14.4 and pydantic-core 2.50.5 (locked): `License-Expression: MIT` from each `.dist-info/METADATA`
(architect, 2027-01-01). pydantic 2.6.0, pydantic-core 2.16.1, pytest 8.0.0 (floor): MIT, in v0.7.0's
slice 10 proof. No new package. Only Pydantic's licence, changelog and documentation are read, never
its source.

### 5.9 Execution checklist
1. **OPR.0.7.1.1 `01-settings-bool`** (nodes `logging`, `eta_chemkit`): US1-US5.
2. **OPR.0.7.1.2 `02-release`** (node `eta_chemkit`): US6, US7.

## 6. Negative Constraints

- **DO NOT** read Pydantic's or pydantic-core's source.
- **DO NOT** change `settings`' annotation, the union order, validation, `FrozenMap`, or any file under `core/`.
- **DO NOT** annotate the serialiser's return with the union (R1), or give it a public name (R1).
- **DO NOT** raise the pydantic floor or change any runtime dependency range.
- **DO NOT** branch on the installed Pydantic version, in `src` or tests: no version-keyed skip or xfail (R11).
- **DO NOT** add a record schema version, migrate existing logs, or commit a fixture or script produced for US3 (R12).
- **DO NOT** run the v0.7.0 side of US3 with `-I` or under `uv run` from the repo (R2).
- **DO NOT** call Q-A..Q-D TJ's answers in any document (R10).
- **DO NOT** touch `docs/handoff/` (`git diff v0.7.0 -- docs/handoff` is empty), `Eta_Scripts`, OIN, Eta-RxnCat or Eta-TSOpt.
- **DO NOT** run a lane job outside §5.5: no parallel tool calls, no background job, nothing over 60 s / 300 MB by hand; no GPU.
- **DO NOT** `git add` with `.`, `-A` or `-N`; stage explicit paths. No push, no tag, no `--no-verify`, no amend.

## 7. Risks & Mitigation

| Risk | Mitigation |
|---|---|
| R1 still emits `1.0` on pydantic-core 2.16.1. | Red-first on the floor (R3); an equivalent inside `records.py`, else stop for the lead (possible replan to Q-A B). |
| US3 compares the new code with itself. | R2: provenance lines and the floor control. |
| The serialiser changes locked bytes. | US3 over §5.4's edges, indent path included. |
| A test passes on the bug because `True == 1.0`. | `type(...) is` and the JSON text (US1, US2). |
| A version-keyed skip hides a floor failure. | R11: skip counts compared. |
| Re-locking moves a version. | US5: the `uv.lock` diff is specifier lines only, else stop. |
| An unmeasured setup step breaks the operator's grant. | R4: it runs in the host queue. |
| Stale install metadata after the version bump fails part 2. | The reinstall is a planned host-queue job before any part (§5.5). |

## 8. Success Metrics

- Floor env: parts 1-4 exit 0, no known failure, skip counts equal the locked env's.
- Locked env: parts 1-4 exit 0; US3 `cmp` identical with provenance shown; floor control differs.
- `pyproject.toml` runtime dependencies unchanged; `git diff v0.7.0 --stat -- src` names only `logging/records.py` and `__init__.py`.
- v0.7.1 documented: the Known issue moved to Fixed; the rulings recorded as lead rulings.

## Slices

<!-- BEGIN HACF GENERATED: slices -->
| id | slice | intent |
|---|---|---|
| OPR.0.7.1.1 | slices/01-settings-bool | Make a bool, int, float and str in CalculationRecord.settings keep their exact types through JSON, python mode and the JSONL log on both the floor and locked envs, with a dict[str, Any]-returning private field_serializer in records.py, proven red-first on the floor, byte-identical to v0.7.0 on the locked env by a provenance-checked oracle, and with dev pytest>=8 re-locked. |
| OPR.0.7.1.2 | slices/02-release | Release v0.7.1: set __version__ and its two pins, document the fix in the CHANGELOG, README, Living Master Plan working copy and ROADMAP with the rulings recorded as lead rulings, and prove it with every suite part on the locked and floor envs, the licence gate, the reference check, ruff, uv build and the wheel gate, all inside the lane. |
<!-- END HACF GENERATED: slices -->

## Status

- compiled
