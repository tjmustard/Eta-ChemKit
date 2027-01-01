# RedTeam_Report: v0.7.1, the settings bool round trip on the Pydantic floor

- Draft: `spec/active/Draft_PRD.md` at b23019a (branch `feature/v0.7.1-floor-fix`, base 9ac7b16).
- Red team: spec-red-team@eta-chemkit-hacf, 2027-01-01. Row qitem-20270101134639-f4f2d568.
- Inputs read: the draft; `src/eta_chemkit/logging/records.py`, `src/eta_chemkit/core/frozen.py`,
  `src/eta_chemkit/cli/main.py:465-485`, `tools/gen_api_reference.py` (enumeration only),
  `tests/test_records.py:362-367`, `pyproject.toml`, `uv.lock` (pytest entry), README/CHANGELOG
  known-issue lines, `docs/ROADMAP.md`, `missions/release-0.7.0/slices/10-release/proof/01-guard.md`,
  the lead rulings (`~/.hacf/eta-chemkit-hacf/drafts/release-0.7.1/lead-rulings.md`).
- Ledger (`hyper_ledger.py impact`): `records.py` and `tests/test_records.py` -> node `logging`, blast
  radius `agent_skill, cli, logging, runners`; `pyproject.toml` and `uv.lock` -> node `eta_chemkit`,
  blast radius `agent_skill, eta_chemkit`.
- Code graph: `hyper_codegraph.py search` returned `status: stale_index` (no index recorded); blast
  radius taken from the ledger and `grep` instead.
- Lore: `hyper_lore.py list --json` holds 52 nodes, all `PROPOSED`/`agent`. None is CANON or
  `user-decision`, so no lore binds this draft. ADR-0004 and ADR-0035, which the draft cites, are
  PROPOSED/agent. There is no graveyard node for the draft to repeat.
- No lane job was run. No third-party source was read. No new package appears, so no licence check
  was needed.

## Findings

| ID | Severity | Section | Finding |
|---|---|---|---|
| F1 | **High** | §4 US3, §6 | The v0.7.0 byte oracle can pass vacuously: the "v0.7.0" run may import the new code. |
| F2 | Medium | §5.3, §5.4 | Red-first on the floor is not executable as written: `git archive HEAD` holds no uncommitted tests. |
| F3 | Medium | §4 US7, §7 | The lane fit is asserted, not planned. Floor env setup was never measured, and the version bump costs a predictable failed run. |
| F4 | Medium | §4 US1-US3 | Byte and type coverage misses the CLI emit paths (`indent=2`, `run --json`) and the sharp edge values. "Large int" is undefined. |
| F5 | Low | §5.1 R1, §4 US4 | A serialiser method without a leading `_` is published by `gen_api_reference`, so `--check` fails. |
| F6 | Low | §5.1 R1, §4 US4 | R1's return type is only an example ("e.g."). The union return type brings the bug back. The serialization-mode schema change is certain, not an "if". |
| F7 | Low | §5.2 | The blast radius omits slice 01's `pyproject.toml`/`uv.lock` touch (node `eta_chemkit`). |
| F8 | Low | §3, §4 US6/US7 | The README tested-on note claims Python 3.13 and 3.14 checks that the v0.7.1 gate does not re-run. |
| F9 | Low | §2, §4 US6 | Q-A to Q-D are lead rulings under TJ's standing rule, but the public docs would record them as TJ's answers. |
| F10 | Info | §2 Q-A..Q-D | The rulings hold. No evidence against any of them. |

## §1 Introduction & Goals: Analysis

* **Clarifying Questions:**
  - Goal 2 says "every line v0.5.0-v0.7.0 wrote reads back as it did". Reading is unchanged by
    construction, because validation is not touched. Is Goal 2's read half meant to be proved by the
    existing `test_records.py` tests alone, or by US3's v0.7.0-written lines? US3 covers lines
    written by the locked env only. Floor-written `1.0` lines are covered by §3's "reads back as a
    float", which no test pins.
* **What-If Scenarios:**
  - A user mixes logs: v0.7.0 floor-written lines (`"flag":1.0`) and v0.7.1 lines (`"flag":true`) in
    one JSONL file. Both read, and the records compare `==` (`True == 1.0`, and `FrozenMap.__eq__` is
    dict equality). A consumer that dedupes or hashes records (`hash(True) == hash(1.0)`) treats them
    as one. That is existing behaviour and out of scope, but the CHANGELOG line should say that old
    floor lines still compare equal to new ones while holding a float.
* **Points for Improvement:**
  - Add one test that pins §3's promise: a line holding `"flag":1.0` reads back with
    `type(...) is float`. It is cheap, and it keeps the "not migrated" decision from being undone
    by accident.

## §2 Confidence Mandate (Q-A to Q-D): Analysis

* **Clarifying Questions:**
  - **F9.** Section 2 is headed "Questions for TJ", and US6 writes "Q-A..Q-D and their answers" into
    the Living Master Plan. The answers are the lead's rulings of 13:47Z, taken under TJ's standing
    rule of 12-31 (row qitem-20261231201149-02a7b3d1c11e1e01). TJ did not answer them himself
    (lead-rulings.md: "TJ gets these as an FYI"). The repository is public, and US6 should record
    them as "lead ruling under TJ's standing rule (defaults taken)" rather than as TJ's answers.
* **What-If Scenarios:**
  - R1 fails on pydantic-core 2.16.1, the draft's one unmeasured point. The stop is sound (§7 R1):
    the builder may try an equivalent inside `records.py`, or else stop for the lead. Nothing in the
    draft lets the builder drift into `frozen.py` or a version branch. No finding.
* **Points for Improvement:**
  - **F10 (Info).** I looked for evidence against each ruling and found none. Q-A = A: B changes
    what users can install, rests on a bisect that explains nothing, and leaves type choice to the
    union serialiser on future Pydantic. A is one field, and it removes that dependency. Q-B = A: the
    v0.7.0 floor run already needed `pytest>=8` as a scratch edit (01-guard.md, floor env line), so
    this makes the recipe reproducible from the repo, dev-only. Q-C = B and Q-D = B: both change
    user-visible messages, and Q-D reopens code that failed audit twice. They don't belong in a
    point release.

## §3 Scope: Analysis

* **Clarifying Questions:**
  - "ROADMAP if it lists v0.7.1": it does (`docs/ROADMAP.md:17` and `:28`). Say what changes. Is line
    28's "either keep bool on the floor or raise the direct pydantic floor. The v0.7.1 architect
    decides." rewritten to the decision, and is the box ticked?
* **What-If Scenarios:**
  - **F8.** The README tested-on note (`README.md:548`) claims "the generated reference check and its
    test on Python 3.12, 3.13 and 3.14, in the locked environment and in a lowest-direct floor
    environment". US6 removes only the known-failure clause, and US7's gate runs on 3.12 only. If
    the note keeps its 3.13/3.14 claim, v0.7.1 ships a claim nobody measured on its code. The risk
    is low, because the change is one serialiser and the reference check does not read it, but the
    repository is public.
* **Points for Improvement:**
  - Either (a) re-run `gen_api_reference.py --check` and `tests/test_api_reference.py` on 3.13 and 3.14
    as lane jobs in slice 02, or (b) word the note so it states which release measured what ("as of
    v0.7.0 on 3.13/3.14; v0.7.1 re-checked on 3.12"). (b) costs no lane time.

## §4 User Stories: Analysis

* **Clarifying Questions:**
  - **F4.** US3's fixed set names "a large int". How large? Within i64, past `2**63`, past `2**64`?
    With strict validation and pydantic-core's big-int support, a value past i64 goes through a
    different code path in both the union serialiser and inference. If it is in the set, say which,
    and say what the floor does with it.
  - **F4.** Can a subclass value reach `settings`, for example an `IntEnum`, a `StrEnum` or a `bool`
    subclass? If strict validation lets one through, inference and the union member may serialise it
    differently. Either pin with a test that strict validation refuses it, or add it to the US3 set.
    (Nested values are not a risk: the value schema is a scalar union, and validation refuses a dict
    or a list.)
* **What-If Scenarios:**
  - **F1 (High): US3 passes without comparing anything.** US3 runs "v0.7.0 from `git archive v0.7.0`
    in a scratch dir" against the locked env. The repo `.venv` installs `eta_chemkit` editable from
    the repo's `src/`. If the builder runs the old code with `uv run` from the repo, with
    `python -I` (the project's habit, which ignores `PYTHONPATH`), or with anything else that puts
    the editable path first, the "v0.7.0" process imports the **new** `records.py`. Both byte
    streams then come from the same code, and US3 is green whatever R1 does to the locked env. This
    is the one oracle guarding Goal 2, and nothing in the draft shows which code produced the old
    bytes.
  - The byte comparison can also fail for a reason that has nothing to do with the fix: if the
    record builder fills `chemkit_version` from `__version__` (0.7.0 vs 0.7.1), or takes a time, a
    path or a run id from the environment, the bytes differ in that field.
  - **F4.** US3 compares compact `model_dump_json()` only. The CLI prints a record two more ways:
    `run --json` through `_io.emit` (`model_dump_json()`, same bytes) and, without `--json`,
    `model_dump_json(indent=2)` (`cli/main.py:480`). The indented path goes through the same field
    serialiser but is never compared.
* **Points for Improvement:**
  - **F1.** Make the oracle prove its own provenance. The v0.7.0 process runs from outside the repo
    (cwd = scratch dir) with `PYTHONPATH=<scratch>/src`, without `-I` and not under `uv run` from
    the repo. In its output it records `eta_chemkit.__file__` (which must be under the scratch dir)
    and `eta_chemkit.__version__ == "0.7.0"`. The new-code process records the repo path and
    `0.7.1`. The proof shows both. One record-building script, kept outside both trees, uses only
    public API that exists in v0.7.0 and fixes every field explicitly (`chemkit_version`,
    `started_at`, `run_id`, and so on). The two processes write files, and the proof compares them
    with `cmp`, giving both sha256 values. A sanity control makes it non-vacuous: on the **floor**
    env, the same script's bool records must **differ** between v0.7.0 and v0.7.1 code. If the two
    runs were secretly the same code, that control fails.
  - **F4.** Add these values to the US1/US2 type tests and the US3 byte set: `True` alone, `False`
    alone, `0`, `1`, `1.0` and `True` in one map, `-0.0`, `1e16`, `5e-324`, `2**63`, a str `"1"` and
    a str `"true"`. Add one `model_dump_json(indent=2)` byte comparison for the mixed record.

## §5 Technical Specifications: Analysis

* **Clarifying Questions:**
  - **F2.** The red-first run on the floor: how do the new tests reach the floor copy before the fix?
    §5.4 builds the floor project from "a scratch `git archive` copy of HEAD". An archive holds
    committed files only, so red-first needs either a commit with the tests and without the fix (a
    red commit on the branch), or copying working-tree files into the scratch copy (what v0.7.0 did:
    "HEAD plus the three working edits"). The draft says neither. It also leaves open whether US5's
    `pyproject.toml` edit is in place before the floor lock. It must be, or the floor resolves an old
    pytest and needs the scratch edit US5 removes.
  - **F6.** R1 says the return is typed "so that values are serialised by runtime-type inference
    (e.g. `dict[str, Any]`)". Is `Any` mandatory? A builder who annotates the return as
    `dict[str, str | int | float | bool]`, to keep the serialization schema tidy, brings the union
    serialiser, and the bug, back on the floor. It would also pass every locked-env test.
* **What-If Scenarios:**
  - **F5.** `tools/gen_api_reference.py:191-192` lists every name in `vars(klass)` that does not start
    with `_`. A `@field_serializer("settings") def serialize_settings(...)` therefore appears in
    `API_REFERENCE.md`, `--check` exits non-zero, and US4's "no regeneration" fails late, in the gate.
  - **F6.** The serialization-mode `model_json_schema(mode="serialization")` **will** change: the
    `settings` values go from the four-type `anyOf` to an untyped value. US4 treats that as an "if".
    It is certain, and the proof should say what the new value schema is, not just that it changed.
  - **F7.** §5.2 gives the blast radius of `records.py` only. Slice 01 also touches `pyproject.toml`
    and `uv.lock` (US5), which map to node `eta_chemkit` with blast radius `agent_skill,
    eta_chemkit`. The slice's declared nodes and the auditor's range check should include it. The
    ledger run above confirms the mapping; `unmapped` is empty for all four files.
* **Points for Improvement:**
  - **F5.** R1 names the method with a leading underscore (for example `_settings_by_runtime_type`),
    and US4's `--check` runs in slice 01, not first in slice 02.
  - **F6.** R1: "the return annotation's value type is `Any`; a return annotation naming the union
    is a defect." The US1 floor run is the test that catches it, so the red/green evidence must be
    from the floor, not the locked env.
  - **F2.** §5.4: build the floor env once per slice, with the project installed editable from the
    scratch copy. Copy the working-tree `pyproject.toml` (US5) in before the lock. Copy in the new
    `tests/test_records.py` and run `pytest -q tests/test_records.py` (red). Then copy in
    `records.py` and run it again (green). An editable install needs no rebuild for `.py` changes.
    Record the copied files' sha256 against the later commit.
  - **F7.** Add `eta_chemkit` to slice 01's nodes in §5.2/§5.3.

## §6 Negative Constraints: Analysis

* **Clarifying Questions:**
  - "DO NOT ... commit a fixture produced by running code (US3 compares against v0.7.0 run in a
    scratch dir)" is sound and matches the Phase 3 rule. Is the US3 record-building script itself
    committed (under `tools/` or `tests/`), or only kept in the proof? If it is committed, it is
    code under review, and the auditor should be able to re-run it.
* **What-If Scenarios:**
  - "DO NOT branch on the installed pydantic version" can be broken quietly by a test: for example
    `pytest.mark.skipif(pydantic.VERSION < ...)` on the new tests would hide a floor failure as a
    skip. The floor part 3 result would read "passed, N skipped".
* **Points for Improvement:**
  - Extend the constraint to tests: no skip or xfail keyed on the Pydantic version. The floor proof
    reports part 3's skip count, which must equal the locked env's.

## §7 Risks & Mitigation: Analysis

* **Clarifying Questions:**
  - **F3.** "v0.7.0's parts ran 16-32 s" covers the test parts only. How long do the floor env setup
    steps take (`uv lock --resolution lowest-direct`, `uv export --frozen`, `uv venv`, the hashed
    install with numpy and pydantic-core), and how much memory do they use? 01-guard.md records no
    wall time or RSS for them. Under the operator's third strike, one unmeasured step over 60 s or
    300 MB ends the grant.
* **What-If Scenarios:**
  - **F3.** Slice 02 bumps `__version__` to 0.7.1. In v0.7.0 the first locked part 2 run failed
    `test_version_equals_the_installed_metadata_version` on stale install metadata and had to be
    repeated after `uv sync --offline --reinstall-package eta-chemkit` (01-guard.md). Repeating that
    costs a lane run. If it is mistaken for a product failure, it also costs a stop.
  - **F3.** Count of lane jobs: slice 01 needs floor setup (about 4 jobs), floor red and green (2),
    locked red-guard (1-2), US3 old and new runs on two envs (about 4), the `--check` and schema
    runs, and `uv lock`. Slice 02 needs a new floor setup (about 4), 8 test parts, licence gate,
    build, wheel gate, `--check` and two ruff commands. That is around 35 sequential wrapped jobs,
    each one a chance to slip.
* **Points for Improvement:**
  - **F3.** The slice SPECs list every lane job in order, one per line, each with its own
    `timeout -s KILL 120 /usr/bin/time -v` wrapper. Each setup step's first run is its measurement
    and is reported before anything depends on it. In slice 02, the
    `uv sync --offline --reinstall-package eta-chemkit` after the version bump is a planned job
    before part 2. Slice 02 may reuse slice 01's floor env if the scratch copy is refreshed by file
    copy (the lock is unchanged after US5). That saves a whole setup.

## §8 Success Metrics: Analysis

* **Clarifying Questions:**
  - "`git diff v0.7.0 -- src/eta_chemkit/core` empty" is a good guard. Should the same hold for
    every `src/` file except `records.py` and `__init__.py` (the version), so that no other source
    change slips into a point release?
* **What-If Scenarios:**
  - Floor part 3 "exit 0" with more skips than the locked env would meet the metric while hiding the
    fix (see §6).
* **Points for Improvement:**
  - Metric: `git diff v0.7.0 --stat -- src` names only `logging/records.py` and the version file.
    Floor and locked part 3 report the same pass and skip counts.

## Next

Run `/hyper-resolve` to triage F1-F10. F1 is the one that must be settled before a build: without
it, US3 proves nothing.
