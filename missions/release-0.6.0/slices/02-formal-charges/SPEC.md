---
id: OPR.0.6.0.2
slice: 02-formal-charges
mission: release-0.6.0
status: active
stage: wip
verified: "2027-01-01 against scaffold (hyper_scope slice create)"
created: "2027-01-01"
intent: "Add the optional ChemicalAsset.formal_charges (validated per R7, omitted from every dump when None per R8, permuted per R6) and version records that carry it as ck-record/2 per R4, keeping every v0.5.0 asset and record byte-identical and proving the mechanism at pydantic 2.6."
depends_on: [OPR.0.6.0.1]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: asset
parent: core
hacf_touches: [src/eta_chemkit/core/asset.py, src/eta_chemkit/core/permutations.py, src/eta_chemkit/logging/records.py, src/eta_chemkit/runners/contract.py, tests/test_formal_charges.py]
hacf_oracle: [[uv, run, pytest, tests/test_formal_charges.py, tests/test_core_asset.py, tests/test_records.py, tests/test_runner_contract.py, tests/test_runners.py, tests/test_graph_key.py, tests/test_topology_diff.py, "-q"], [uv, run, python, "-I", tools/licence_gate.py]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Per-atom formal charges and ck-record/2

## Intent

Add the optional `ChemicalAsset.formal_charges` (validated per R7, left out of every dump when `None` per R8, permuted by `IndexPermutation.apply` per R6), and version records that carry it as `ck-record/2` per R4, keeping every v0.5.0 asset and record byte-identical and proving the mechanism at pydantic 2.6.

## Covers

US10, US11

## 1. The Confidence Mandate

**Score: 9/10.** The lead ruled Q-1 A, RT-04 and the RT-05..RT-08 conditions; mission R4-R8 and R24 fix the field, its codes, the omission rule, the build sites and the schema rule, and the affected lines are located (`core/asset.py` steps 0-9, `core/permutations.py:205`, `logging/records.py:36,94,302`, `tests/test_records.py:320,337,468`). The point short of 10 is the floor run: whether pydantic 2.6.4 installs on the host's Python 3.12 and documents the chosen serializer; a failure there is a stop, not an improvisation.

## Mini-requirements

1. **Field** (`core/asset.py`): `formal_charges: tuple[int, ...] | None = None`, after `atom_map_ids`. Step 0: not a sequence or a non-`int` element (a `bool` is refused) is a `ValueError`, as for `atom_map_ids`. Step 2: its length joins the per-atom lengths (`LENGTH_MISMATCH`). New step 10, after step 9: a sum different from `charge` is `INVALID_CHARGE`, naming both. Steps 0-9 otherwise unchanged (R7). `None` and a tuple of zeros stay distinct (R5).
2. **Omission** (R8): a serializer mechanism documented in pydantic 2.6 drops the `formal_charges` key from `model_dump()` and `model_dump_json()` only when it is `None`, including for a nested asset in `CalculationRecord`. Not `exclude_none`, not field-level `exclude_if`. `atom_map_ids: null` is still written. JSON without the key reads as `None`.
3. **Permutations** (R6): `IndexPermutation.apply` permutes `formal_charges` like `atom_map_ids`. No other build site changes (the XYZ reader, z-matrix builds and `runners/contract.py:831` leave it `None`; `model_copy` carries it).
4. **Records** (R4, `logging/records.py`): `record_schema: Literal["ck-record/1", "ck-record/2"]`; a before-validator sets the derived value when the field is absent; a stated value that differs from the derived one is a `ValueError`. `RECORD_SCHEMA` stays `"ck-record/1"`; add `RECORD_SCHEMAS = ("ck-record/1", "ck-record/2")`. `read_jsonl` accepts both and refuses any other schema before validation; every `INVALID_RECORD` message for a line whose `record_schema` is a string names that value. If `runners/contract.py` passes `record_schema` explicitly, remove that argument; no other runner change.
5. **Tests** (`tests/test_formal_charges.py`, new, added to part 2's explicit list): each R7 fault and its code, including the v0.5.0 faults still giving their old codes; `None` versus zeros (both valid, zeros dumped, `None` not); a v0.5.0 asset JSON literal and a v0.5.0 record JSON literal (captured from the code at 7d4b863 into the test module) reproduced byte for byte; a nested asset with charges dumps the key; `model_copy(update={"charge": 1})` on an asset with charges raises `INVALID_CHARGE`; `IndexPermutation.apply` permutes the charges and its inverse restores them; `graph_key` and `diff_topology` give the same results with and without `formal_charges` (R24); a fake-engine `CalculationRecord` on an asset with charges is `ck-record/2` and round-trips through `append_jsonl`/`read_jsonl`; a stated `/1` with charges and a stated `/2` without raise `ValueError`; a `ck-record/3` line is refused as unknown, naming its line.
6. **Floor run** (R8): `tests/test_formal_charges.py` and `tests/test_core_asset.py` pass through the lane in an ephemeral isolated environment outside the repository with `pydantic==2.6.4`, numpy at the lock's version, and pytest. Licences of the fetched packages are read first and recorded (package, version, licence, how read). `uv.lock` and `.venv` are unchanged.

## 3. Implementation Plan (Task List)

- [x] Capture the v0.5.0 asset and record JSON literals from the code at HEAD before any change; write `tests/test_formal_charges.py`; run through the lane and record which fail.
- [x] The field and validator steps (item 1), then the serializer (item 2).
- [x] `IndexPermutation.apply` (item 3).
- [x] The record schema rule and `read_jsonl` (item 4).
- [x] Parts 1, 2 (with the new file) and 3 and the licence gate through the lane; `tests/test_records.py` passes with no edit.
- [x] Licence checks, then the floor run (item 6).
- [x] `hypergraph_updater.py --from-diff`; write the proof with `hyper_spec.py proof`.

**Operating notes.** Every run goes through the host heavy-job lane. Cite the pydantic documentation page for the serializer mechanism and its availability in 2.6. Stage explicit paths only.

## 4. The Negative Space (Constraints)

- **DO NOT** edit `tests/test_records.py` or any other older test; `:320`, `:337` and `:468` must pass as they are. An edit is a stop for the lead.
- **DO NOT** use `exclude_none`, `exclude_if`, or anything that changes a v0.5.0 byte.
- **DO NOT** add `formal_charges` to `graph_key`, `diff_topology` or `ck1`.
- **DO NOT** change `validators/`, `geom/`, `core/io_xyz.py` or `runners/` (beyond removing an explicit `record_schema` argument).
- **DO NOT** raise the pydantic floor, change `uv.lock`, or build the floor environment inside a repository or `.venv`; a floor failure is a stop for the lead.
- **DO NOT** write to `tests/fixtures/` or `tests/candidate_outputs/`.

## Proof contract

- [x] The new tests fail before the code exists (recorded); then parts 1, 2 (with `tests/test_formal_charges.py`) and 3 and the licence gate exit 0 through the lane, and `git diff` shows no change under `tests/` except the new file.
- [x] US10: each R7 fault gives its code; `None` is omitted and zeros are dumped; the v0.5.0 asset literal is reproduced byte for byte; `IndexPermutation.apply` permutes the charges; `graph_key` and `diff_topology` are unchanged by them.
- [x] US11: a record with charges is `ck-record/2` and round-trips; one without is byte-identical to the v0.5.0 record literal; mismatched stated schemas raise; `ck-record/3` is refused; `tests/test_records.py` passes unchanged.
- [x] R8: the floor run at pydantic 2.6.4 exits 0 through the lane, with each fetched package's licence recorded and `uv.lock` unchanged.

## Source material

- `missions/release-0.6.0/SPEC.md` §2 (the Q-1 A and RT-04 rulings), R4-R8, R24.
- `src/eta_chemkit/core/asset.py` (ADR-0001's step order), `src/eta_chemkit/core/permutations.py`, `src/eta_chemkit/logging/records.py`, `src/eta_chemkit/runners/contract.py` (read only, for an explicit `record_schema`).
- `tests/test_records.py:320,337,468` (must pass unchanged).
- Pydantic's published documentation (serializers; the 2.6 release).

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- OPR.0.6.0.1 (the codes and the part-3 command lines).
