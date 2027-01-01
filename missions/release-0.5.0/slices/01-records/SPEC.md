---
id: OPR.0.5.0.1
slice: 01-records
mission: release-0.5.0
status: active
stage: wip
verified: "2027-01-01 against scaffold (hyper_scope slice create)"
created: "2027-01-01"
intent: "Append the five new error codes with mission R2's pin amendments and create eta_chemkit.logging with CalculationRecord, STATUSES, R1's status-to-codes validator and R13's strict JSONL append and read."
depends_on: []
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: logging
parent: eta_chemkit
hacf_touches: [src/eta_chemkit/core/errors.py, "src/eta_chemkit/logging/*.py", tests/test_records.py, tests/test_core_asset.py, tests/test_core_elements.py, tests/test_geom_transforms.py, tests/test_preflight_validator.py]
hacf_oracle: [[uv, run, pytest, tests/test_records.py, tests/test_core_asset.py, tests/test_core_elements.py, tests/test_geom_transforms.py, tests/test_preflight_validator.py, "-q"], [uv, run, python, "-I", tools/licence_gate.py]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Error codes and calculation records

## Intent

Append the five new error codes with mission R2's pin amendments, and create `eta_chemkit.logging` with `CalculationRecord`, `STATUSES`, R1's status-to-codes validator and R13's strict JSONL append and read, proven without any runner.

## Covers

US1, US2

## 1. The Confidence Mandate

**Score: 9/10.** Mission §5.4, §5.5, R1, R2 and R13 fix every code, field, invariant and I/O rule, and the pins are located by line (`tests/test_core_asset.py:143,197-199`, `tests/test_core_elements.py:217`, `tests/test_geom_transforms.py:1579`, `tests/test_preflight_validator.py:70`). The point short of 10 is `fcntl.flock` semantics across processes. A two-process append test covers it on Linux; macOS is by documentation only (the project tests on the host's Linux).

## Mini-requirements

1. **Codes** (`src/eta_chemkit/core/errors.py`): append `MAX_STEPS`, `RUNTIME_ERROR`, `ENGINE_OUTPUT_UNPARSEABLE`, `INVALID_RUNNER_INPUT`, `INVALID_RECORD` after `TOPOLOGY_SEARCH_LIMIT`, in that order, each value equal to its name. `len(ErrorCode) == 52`.
2. **Pins** (R2, and only these): the four `len(ErrorCode) == 47` assertions become `52`; the five names are appended to `_EXPECTED_CODES` in `tests/test_core_asset.py`. No other line of an existing test changes.
3. **Package** `src/eta_chemkit/logging/__init__.py` and `records.py`, with absolute imports only. `__all__ = ["CalculationRecord", "STATUSES", "append_jsonl", "read_jsonl"]`. `records.py` imports `core` and `validators.topology_diff` (type only), never `runners`.
4. **`CalculationRecord`**: exactly mission §5.5's fields, types and per-field rules (finite floats, `>= 0` where stated, `run_id` pattern, `started_at` format `YYYY-MM-DDTHH:MM:SSZ`, `record_schema == "ck-record/1"`, `chemkit_version` a string).
5. **Validator** (`ValueError` on violation): R1's status-to-codes table on ERROR payloads (the PREFLIGHT_FAILED exclusion set is the seven runner-outcome codes, named once as a module constant); `CONVERGED` needs `energy_hartree` and no ERROR; every other status needs at least one ERROR; `opt` + `CONVERGED` needs `output_asset` with the same symbols in the same order; `output_asset` only for `opt`; `topology_diff` only with `output_asset`; `n_imag_freqs` only for `hess`; `errors` ordered ERROR, WARNING, INFO.
6. **`append_jsonl(record, path)`** per R13: a `CalculationRecord` only (any other argument raises `ChemKitError(INVALID_RECORD)`), `O_WRONLY|O_APPEND|O_CREAT` 0o644, `flock(LOCK_EX)`, one `os.write` of the full UTF-8 line (looping on a short write), unlock, close. An `OSError` raises `ChemKitError(IO_ERROR)` naming the path's basename only.
7. **`read_jsonl(path)`** per R13: strict, returns `tuple[CalculationRecord, ...]` in file order. Malformed JSON, a validation failure, an unknown `record_schema`, an empty line, or a final line without `\n` raises `ChemKitError(INVALID_RECORD)` whose message names the 1-based line; the torn case has a `suggested_fix`. An `OSError` raises `IO_ERROR`. An empty file returns `()`.
8. **Tests** (`tests/test_records.py`, new): a round trip for a record of each of the seven statuses; every R1 row accepted and each forbidden code rejected (including a `PREFLIGHT_FAILED` record carrying `TIMEOUT`, and a `RUNTIME_ERROR` record carrying `ENGINE_OUTPUT_UNPARSEABLE` only, which is valid); a `CONVERGED` record with a WARNING `TOPOLOGY_SEARCH_LIMIT` and a WARNING `IO_ERROR` is valid; each other invariant; immutability and `extra="forbid"`; `settings` int/float types survive a round trip; append creates the file and writes exactly one `\n`-terminated line; two records read back in order; two processes appending 50 records each give 100 parseable lines; each `INVALID_RECORD` case names its line; `ck-record/2` is refused; D-1: after `import logging` and `import eta_chemkit.logging`, they are different modules, and `eta_chemkit.logging` is not in `sys.modules["logging"]`.

## 3. Implementation Plan (Task List)

- [x] Write `tests/test_records.py` and the pin edits first; run through the lane and record which fail.
- [x] Append the five codes (item 1).
- [x] `CalculationRecord` and its validator (items 3-5).
- [x] `append_jsonl` and `read_jsonl` (items 6-7).
- [x] Write the part-2 command line (mission R18: every `tests/test_*.py` except the three part-3 files, by explicit path, plus `tests/rdkit_check`) into the proof; run parts 1, 2 and 3 and the licence gate through the lane; `hyper_ledger.py ensure-node` for `logging` (Module, parent `eta_chemkit`); `hypergraph_updater.py --from-diff`; write the proof with `hyper_spec.py proof`.

**Operating notes.** Run every test through the host heavy-job lane (`hacf-host.py job run`; CPU, under 60 s and 300 MB per run). Write each proof item with `python3 .agents/scripts/hyper_spec.py proof`, never by hand. Stage explicit paths only.

## 4. The Negative Space (Constraints)

- **DO NOT** change any existing test beyond item 2, or any code in `validators` or `geom`.
- **DO NOT** give `PREFLIGHT_FAILED` an error code of its own (mission R1: the count is 52).
- **DO NOT** import `runners` (it does not exist yet, and `logging` must never import it), or use a relative import inside `eta_chemkit.logging`.
- **DO NOT** add a dependency, `fsync`, or a lenient read mode.
- **DO NOT** write a home path or the host name into any fixture.

## Proof contract

- [ ] The new tests fail before the code exists (recorded); then `uv run pytest tests/test_records.py -q`, parts 1 and 2 (with R2's amended pins, part 2's exact command recorded) and the licence gate exit 0 through the lane.
- [ ] US1: a record of every status round-trips; every R1 row constructs and every forbidden combination raises `ValueError`; the other invariants are each tested.
- [ ] US2: append writes one `\n`-terminated line under `flock`; the two-process append gives 100 valid lines; `read_jsonl` returns records in order; each malformed, unknown-schema, empty and torn line raises `INVALID_RECORD` naming its line; an unreadable path raises `IO_ERROR`.
- [ ] `len(ErrorCode) == 52`; the only changes to existing tests are R2's five (the diff is shown in the proof); D-1's module-identity test passes.

## Source material

- `missions/release-0.5.0/SPEC.md` §5.4, §5.5, R1, R2, R13, R18; D-1, D-3.
- `docs/handoff/v0.5.0.md` (`CalculationRecord`, `append_jsonl`).
- `src/eta_chemkit/core/errors.py`, `src/eta_chemkit/core/asset.py` (`FrozenModel`, `FrozenMap`), `src/eta_chemkit/validators/topology_diff.py` (`TopologyDiffResult`, type only).
- The four pinned test files.

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- None (first slice).
