---
intent: 'v0.7.1 point release: a bool in CalculationRecord.settings round-trips as a bool on every Pydantic the project declares (pydantic>=2.6), without changing the record format or the dependency range.'
hacf_schema: 1
hacf_type: SuperPRD
hacf_status: draft
lore_refs: [ADR-0004, ADR-0035]
---

# SuperPRD: v0.7.1, the settings bool round trip on the Pydantic floor

## 1. Introduction & Goals

**Problem.** On the lowest-direct floor env (pydantic 2.6.0, pydantic-core 2.16.1),
`CalculationRecord.settings` serialises a Python `True` as `1.0`, so a record read back from its
JSON line holds a float where the caller wrote a bool. The failing test is
`tests/test_records.py::test_settings_int_float_and_bool_types_survive_a_round_trip`. The locked env
(pydantic 2.14.4) passes. The defect exists since v0.5.0 (it fails the same way on the v0.6.0 source);
v0.7.0 shipped it as a Known issue (CHANGELOG `[0.7.0]`, README tested-on note; lead ruling
01-01 13:28Z in `missions/release-0.7.0/NOTES.md`).

**Cause (from the project's code, confirmed as far as Pydantic's changelog goes).**
`settings` is `FrozenMap[str, str | int | float | bool]` (`src/eta_chemkit/logging/records.py:104`).
`FrozenMap.__get_pydantic_core_schema__` (`src/eta_chemkit/core/frozen.py`) serialises with
`plain_serializer_function_ser_schema(dict, return_schema=dict_schema)`, so each value goes through
the union's serialiser, which picks the member. Validation is not at fault: the JSON text already
holds `1.0`. Pydantic's changelog (read 2027-01-01; Pydantic is MIT, see §5.6) has
2.6.0: "Use stricter serializer for unions of simple types" (pydantic-core#1132, the release the
floor resolves to) and 2.9.0: "Try each option in `Union` serializer before inference"
(pydantic-core#1398). No entry names bool, so **the changelog does not say which release fixes
it**: the first passing version is only knowable by trying versions. Pydantic's serialisation
docs describe inference by runtime type for values typed `Any`; that path is what the fix uses.

**Solution overview (Q-A, recommended A).** Serialise `settings` values by their runtime type
instead of through the union's member choice, with a serialiser on `CalculationRecord.settings` in
`records.py`. The field's annotation, its validation and every byte written on the locked env stay
as they are. The direct `pydantic>=2.6` floor does not move. Dev `pytest` gets the floor `>=8`
that the floor run already needed (Q-B). Then release v0.7.1.

**Audience.** Users who install on an older Pydantic (2.6 to 2.8 at least) and write
`CalculationRecord`s with bool settings; the floor-env proof (ADR-0004), which is green again on
every part.

**Goals.**
1. A bool, int, float and str in `settings` keep their exact Python types through
   `model_dump_json()` then `model_validate_json()`, and through `append_jsonl` then `read_jsonl`,
   on the locked env and on the floor env.
2. Nothing already written changes meaning: on the locked env the JSONL bytes of any record are
   identical to v0.7.0's, and every line v0.5.0-v0.7.0 wrote reads back as it did.
3. The floor env passes every suite part with no known failure.

## 2. Confidence Mandate

**Score: 9/10.** The defect, its test and its environment are measured (slice 10 proof,
`missions/release-0.7.0/slices/10-release/proof/01-guard.md`), the fix sits in one field of one
model in the `logging` node (blast radius `agent_skill`, `cli`, `logging`, `runners`; a fix in
`core/frozen.py` would reach 20 nodes, §5.2), and the proof runs in envs the last release already
built. The point short of 10: that the `Any`-typed serialiser gives `true` on pydantic-core
2.16.1 is from Pydantic's documented inference behaviour, not yet measured on the floor; the
slice's red/green run on the floor is the measurement, and if it does not hold the slice stops for
the lead (§7, R1).

**Questions for TJ** (TJ's standing rule: the recommended default is taken and the build goes on;
an answer other than the default is a replan):

- **Q-A. The fix.** *(A, recommended)* keep bool, int and float distinct on every Pydantic from
  2.6.0 up, by serialising `settings` values by runtime type; the install range is unchanged.
  *(B)* raise the direct floor to the first pydantic that passes. **Why A:** (1) B changes what
  users can install with, for a bug that is ours to fix; (2) the changelog names no fixing
  release, so B's version would come from a bisect of pydantic releases (2.6.x to 2.9.x, each a
  fresh env and licence read under the lane's 60 s / 300 MB bound), and a version picked by trial
  says nothing about why it passes; (3) A is one field in `records.py`, and B would still leave
  the union-serialiser choice as the thing that decides a value's type on whatever Pydantic comes
  next. *If B:* slice 01 becomes "find the first passing pydantic 2.x.y by lowest-direct envs,
  read each licence, set `pydantic>=2.x.y`, re-lock, floor run", and the CHANGELOG says the
  minimum Pydantic rose.
- **Q-B. Dev `pytest>=8`.** *(A, recommended)* in: set dev `pytest` to `pytest>=8` in
  `pyproject.toml`. The unbounded dev pytest resolves to an ancient pytest under lowest-direct,
  which is why the v0.7.0 floor run needed a scratch edit; 8.0.0 is what the floor run used and
  passed (MIT, read in v0.7.0's proof). Dev only: nothing a user installs changes. *(B)* out; the
  floor recipe keeps its scratch edit.
- **Q-C. `read_xyz` quoting the offending line in `XYZ_PARSE_ERROR`.** *(B, recommended)* out;
  later release. It changes the message of every XYZ parse error and copies user file content
  into `ErrorPayload`s that records store (`CalculationRecord.errors`), so it needs its own rules:
  a length cap, control-character escaping in `core` (which cannot import `cli._io.clean`), and a
  test per parse-error path. That is a design, not a one-line fix. *(A)* in, as its own slice.
- **Q-D. The generic message for a value rejected before `--help`.** *(B, recommended)* out;
  later release. It lives in `cli/main.py`'s pre-help scan, which failed audit twice in v0.7.0
  (NOTES 12:21Z) and is pinned by `tests/test_cli.py`; a point release for the floor bug is the
  wrong place to reopen it. *(A)* in: the message names the option and the escaped value
  (`_io.clean`), exit 2 unchanged, nothing on stdout.

## 3. Scope

**In scope.**
- `src/eta_chemkit/logging/records.py`: a serialiser for `CalculationRecord.settings` that emits
  each value by its runtime type (Q-A A).
- `tests/test_records.py`: tests that check the JSON **text** and the read-back **types** (not
  only `==`, since `True == 1 == 1.0` in Python), for `model_dump_json`, `model_dump()` (python
  mode) and the `append_jsonl`/`read_jsonl` path. The existing round-trip test stays unchanged.
- `pyproject.toml`: dev `pytest>=8` (Q-B A), with `uv.lock` re-locked (resolved versions unchanged).
- Release: `__version__` `0.7.1` and its two test pins (`tests/test_core_asset.py`,
  `tests/test_lazy_exports.py`); CHANGELOG `[0.7.1]` moves the Known issue to **Fixed**; README's
  tested-on note loses the known failure; the Living Master Plan working copy
  (`docs/Living_Master_Plan.md`) ticks v0.7.1; ROADMAP if it lists v0.7.1.

**Out of scope.**
- Raising the direct pydantic floor (Q-A B), any other dependency range, any new dependency.
- `core/frozen.py` and every other `FrozenMap` field (none other has a bool in a union; §5.2).
- Rewriting records already written with `1.0` by the bug: a float `1.0` in an old line cannot be
  told apart from a real `1.0`, so it reads back as a float, as it did before. The CHANGELOG says so.
- Q-C and Q-D (unless TJ says A), the single version pin in tests (NOTES follow-up 3), and
  anything new for users: that is v0.8.0.
- A new record schema version: `ck-record/1` and `ck-record/2` keep their meaning and bytes.

## 4. User Stories (Atomic)

| ID | User Story | Acceptance Criteria | Priority |
|---|---|---|---|
| US1 | As a user on pydantic 2.6.0, I want a bool in `settings` to read back as a bool. | On the floor env: `make(settings={"n": 2, "x": 1.0, "flag": True, "off": False, "name": "organic"})`; its `model_dump_json()` text has `"flag":true`, `"off":false`, `"n":2`, `"x":1.0`; `model_validate_json` of it gives `type(...) is` `bool`, `bool`, `int`, `float`, `str`. The existing `test_settings_int_float_and_bool_types_survive_a_round_trip` passes unchanged. Same on the locked env. | P0 |
| US2 | As a user, I want the log file path to keep the types too. | `append_jsonl` then `read_jsonl` of that record: the line's text has `true`/`false`, and the types read back exactly, on both envs. `model_dump()` (python mode) gives a `dict` whose values have the same exact types. | P0 |
| US3 | As a user with v0.5.0-v0.7.0 logs, I want them to read and write exactly as before. | Locked env: for a fixed set of records (settings empty; each of the four types alone; all four mixed; a large int; a negative float; a unicode str; a ck-record/2 record), the new code's `model_dump_json()` bytes equal the bytes v0.7.0's code writes for the same record (v0.7.0 run from `git archive v0.7.0` in a scratch dir, not a committed fixture). Each of those v0.7.0 lines reads back `==` and type-identical under the new code. `record_schema` values unchanged. | P0 |
| US4 | As the project, I want the model's contract surface unchanged. | `CalculationRecord.model_fields["settings"].annotation` unchanged; `model_json_schema()` (validation mode) equal to v0.7.0's on the locked env; `tools/gen_api_reference.py --check` exit 0 with no regeneration; settings validation (strict types, non-finite float refused with the same message) unchanged, shown by the existing `tests/test_records.py` passing unchanged. The serialisation-mode schema is recorded before and after in the proof; if it changes, only `settings`' value schema may change (nothing in `src`, `tests` or `tools` reads it today). | P0 |
| US5 | As the project, I want the floor env built from the repo as is. | Dev `pytest>=8` in `pyproject.toml`; `uv lock` leaves every resolved version unchanged (diff of `uv.lock` is the specifier line(s) only); lowest-direct resolves pytest 8.0.0 with no scratch edit to `pyproject.toml`. | P1 (Q-B A) |
| US6 | As TJ, I want v0.7.1 released and documented. | `__version__ == "0.7.1"`, both pins; CHANGELOG `[0.7.1]` with **Fixed** (the bool round trip on pydantic below the fixing version, since v0.5.0; old floor-written `1.0` stays a float), **Changed** (dev `pytest>=8`), the data-licence line; README tested-on note without the known failure; Living Master Plan v0.7.1 ticked with Q-A..Q-D and their answers. | P0 |
| US7 | As the operator, I want the gate green inside the lane. | Locked env: parts 1-4 each through the lane, each exit 0. Floor env: parts 1-4 each exit 0, **no known failure**. Licence gate exit 0; `uv build` and the wheel gate on `dist/eta_chemkit-0.7.1-py3-none-any.whl` exit 0; `gen_api_reference.py --check` exit 0; `ruff format --check` and `ruff check` on `src tests tools` exit 0. Every run under 60 s and 300 MB; any run over 50 s reported before it is repeated. | P0 |

## 5. Technical Specifications

### 5.1 Architecture and trade-offs

- **R1. The serialiser.** On `CalculationRecord`, a plain `field_serializer("settings")`
  (available since pydantic 2.0) returns `dict(value)` with its return typed so that values are
  serialised by runtime-type inference (e.g. `dict[str, Any]`), not by the
  `str | int | float | bool` union. It applies in JSON and python modes. Key order is the insertion
  order, as now. The builder may pick an equivalent mechanism **inside `records.py`** if R1's
  measurement fails, provided US1-US4 hold; a mechanism that needs `core/frozen.py`, a changed
  annotation, a reordered union, or a pydantic version check is a stop for the lead.
- **Why not reorder the union** (`bool | int | float | str`): it changes the annotation (US4), and
  it relies on the serialiser's member order, which the changelog shows moving between 2.6 and 2.9.
- **Why not fix `FrozenMap`**: `core` has a 20-node blast radius, every other `FrozenMap` field is
  unaffected, and a change to its serialisation `return_schema` would touch every model's
  serialisation schema.
- **Validation is untouched.** On the floor, JSON `true` already validates to `bool` in the strict
  union (the test fails on the dump, not the read); US1 measures it.

### 5.2 Blast radius (measured)

- `hyper_ledger.py impact --files src/eta_chemkit/logging/records.py`: nodes `logging`; blast radius
  `agent_skill`, `cli`, `logging`, `runners`.
- For comparison, `--files src/eta_chemkit/core/frozen.py`: nodes `core`, `frozen`; blast radius of
  20 nodes. Not touched.
- `grep` of `src`: `settings` is the only field with `bool` in a union. `model_json_schema` is not
  called in `src`, `tests` or `tools`.

### 5.3 Execution checklist (two slices)

1. **01-settings-bool** (`logging`; `pyproject.toml`, `uv.lock`): red first: the new text/type
   tests (US1, US2) fail on the floor env before the fix and pass after; on the locked env they
   pass before and after (they guard against regression there). Then R1, US3 byte-identity
   against `git archive v0.7.0`, US4 schema and API reference checks, US5 dev pytest and re-lock.
   Parts 3 on both envs; the floor recipe below.
2. **02-release** (docs, version): US6, then the whole gate (US7).

### 5.4 The floor recipe (ADR-0004; v0.7.0 slice 10, proof/01-guard.md)

A scratch `git archive` copy of HEAD outside the repository; `uv lock --resolution lowest-direct`;
`uv export --frozen`; `uv venv --python 3.12`; hashed install; the project editable so the console
script exists. The repo's `uv.lock` and `.venv` are untouched. With US5, no scratch edit to
`pyproject.toml` is needed; if the resolution differs from v0.7.0's (pydantic 2.6.0,
pydantic-core 2.16.1, numpy 2.4.1, annotated-types 0.9.0, pytest 8.0.0), each new version's licence
is read and recorded before anything runs. The four parts are those of v0.7.0 slice 10's proof
(the lead's layout there: `test_api_reference` in part 3, `test_cli` as part 4); `test_records`
is in part 3.

### 5.5 Contracts

- JSONL record line format (ADR-0035): unchanged bytes on the locked env (US3); on pydantic
  versions that had the bug, the new lines now carry `true`/`false` where they carried `1.0`/`0.0`.
  That is the fix, and it is in the CHANGELOG.
- `CalculationRecord` public fields, annotations, validation and `record_schema` values: unchanged.
- The dependency range users install with: unchanged (`pydantic>=2.6`, `requires-python >=3.12`).

### 5.6 Dependencies and licence checks

- pydantic 2.14.4 and pydantic-core 2.50.5 (locked): `License-Expression: MIT` read from each
  `.dist-info/METADATA` in `.venv` on 2027-01-01, before the changelog. pydantic 2.6.0 and
  pydantic-core 2.16.1 (floor): MIT, recorded in v0.7.0's slice 10 proof. Only Pydantic's licence,
  changelog and documentation were read for this draft, never its source.
- pytest 8.0.0 (floor, dev only): MIT, recorded in v0.7.0's proof. pytest 9.2.0 (locked): unchanged.
- No new package.

## 6. Negative Constraints

- **DO NOT** read Pydantic's (or pydantic-core's) source; licence, changelog and documentation only.
- **DO NOT** change `settings`' annotation, the union order, validation, `FrozenMap`, or any file
  under `core/`.
- **DO NOT** raise the pydantic floor or change any runtime dependency range (Q-A A).
- **DO NOT** add a record schema version, migrate or rewrite existing logs, or commit a fixture
  produced by running code (US3 compares against v0.7.0 run in a scratch dir).
- **DO NOT** branch on the installed pydantic version.
- **DO NOT** touch `docs/handoff/` (`git diff v0.7.0 -- docs/handoff` is empty), `Eta_Scripts`,
  OIN, or Eta-RxnCat/Eta-TSOpt.
- **DO NOT** add anything new for users; Q-C and Q-D stay out unless TJ answers A.
- **DO NOT** run anything outside the lane, or over 60 s / 300 MB; no GPU.
- **DO NOT** `git add` with `.`, `-A` or `-N .`; stage explicit paths. No push, no tag.

## 7. Risks & Mitigation

| Risk | Mitigation |
|---|---|
| R1's `Any`-typed serialiser still emits `1.0` on pydantic-core 2.16.1. | Slice 01 is red-first on the floor; if R1 does not turn it green, the builder tries an equivalent inside `records.py` (§5.1) and otherwise stops for the lead, who may replan to Q-A B. |
| The serialiser changes bytes on the locked env (key order, float or int formatting). | US3 byte-identity against v0.7.0 over the fixed record set, including large ints and negative floats. |
| A test that only checks `==` passes on the bug (`True == 1.0`). | US1/US2 assert on the JSON text and on `type(...) is`. |
| Re-locking moves a resolved version. | US5: the `uv.lock` diff is specifier lines only; otherwise stop. |
| Old floor-written logs hold `1.0` for a bool. | Documented, not migrated (§3). |
| A run breaks the operator's 60 s grant. | v0.7.0's parts ran 16-32 s; any run over 50 s is reported before it is repeated. |

## 8. Success Metrics

- Floor env: parts 1-4 exit 0 with no known failure (v0.7.0: part 3 had 1 failure).
- Locked env: parts 1-4 exit 0; JSONL bytes identical to v0.7.0 for the US3 set.
- `pyproject.toml` runtime dependencies unchanged; `git diff v0.7.0 -- src/eta_chemkit/core` empty.
- v0.7.1 documented: the Known issue moved to Fixed.
