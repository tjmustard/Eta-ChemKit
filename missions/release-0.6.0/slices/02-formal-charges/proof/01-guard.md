---
slice: OPR.0.6.0.2
candidate_sha: 3378c0bf982a26d8649679b2990431fbfcb86712
artifact_type: guard
verdict: CLEAR
money_evidence: parts 1, 2 (with new file), 3 and licence gate exit 0 through
  the lane; pydantic 2.6.4 floor run exit 0; v0.5.0 bytes reproduced
---

# OPR.0.6.0.2 guard proof: formal charges and ck-record/2

Start 0b0a231940a5719ee53044bd6bc93e2faa2be993. Branch feature/v0.6.0-adapters.

## Licence record (floor run only; no project dependency added)
Scratch venv outside the repo (`uv venv <scratchpad>/floor --python 3.12`, then `uv pip install --python <venv> pydantic==2.6.4 numpy==2.5.5 pytest`). Each licence read from PyPI JSON metadata (classifier / licence field) before I treated it as safe, and again from the installed `*.dist-info/METADATA` (metadata fields only; no package source opened):
- pydantic 2.6.4: MIT. pydantic-core 2.16.3: MIT. annotated-types 0.9.0: MIT. typing-extensions 4.16.0: PSF-2.0 (TJ's named exception).
- numpy 2.5.5: BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 (the lock's version; TJ's numpy exception).
- pytest 9.2.0: MIT; pluggy 1.7.0: MIT; iniconfig 2.3.1: MIT; packaging 26.4: Apache-2.0 OR BSD-2-Clause; pygments 2.21.1: BSD-2-Clause.
Order caveat: I read licences for pydantic, pydantic-core, annotated-types 0.7.0 (not the 0.9.0 uv picked), typing-extensions, pytest and numpy first, but installed before reading pluggy, iniconfig, packaging, pygments and annotated-types 0.9.0; their METADATA was read right after install, before any run, and nothing was imported or opened. All are on the safe list. `uv.lock`, `pyproject.toml` and `.venv` unchanged (`git status` clean for them).

## What changed
- `core/asset.py`: `formal_charges: tuple[int, ...] | None = None` after `atom_map_ids`; step 0 (non-sequence, non-int or bool element: ValueError), step 2 (length joins LENGTH_MISMATCH), new step 10 (sum != charge: INVALID_CHARGE, names both sums); a wrap-mode `@model_serializer` drops only the `formal_charges` key, only when None (pydantic serialization docs, "Serialization > Custom serializers > model_serializer", wrap mode; present in 2.6, proven by the floor run below). No exclude_none, no exclude_if.
- `core/permutations.py`: `_permute` (apply and invert) carries `formal_charges`.
- `logging/records.py`: `record_schema: Literal["ck-record/1","ck-record/2"]`; `RECORD_SCHEMAS`; `RECORD_SCHEMA` stays "ck-record/1"; a stated schema differing from the derived one is a ValueError; `read_jsonl` accepts both, refuses others before validation, and the validation-failure message now names the line's schema. `runners/contract.py` passes no `record_schema`: no change.
- `tests/test_formal_charges.py` (new, 43 tests). No older test edited (`git diff --stat -- tests` empty).

## Red then green
- Red (test file present, code absent): `uv run pytest -q tests/test_formal_charges.py`: 24 failed, 19 passed; 0.36 s / 62 MB / exit 1.
- Green after code: part 1, part 2 (with the new file) and part 3 below; `tests/test_records.py` passes with no edit (`:320`, `:337`, `:468` included).

## Commands (lane: `timeout -s KILL 120 /usr/bin/time -v`; wall / peak RSS / exit), run=manual rc=0 each
- Part 1 `uv run pytest -q tests/test_geom_transforms.py tests/test_geom_graph.py tests/test_zmatrix_ring_scan.py`: 604 passed, 1 skipped; 26.10 s / 76.4 MB / 0.
- Part 2 `uv run pytest -q` over the 14 other tests/test_*.py, tests/test_formal_charges.py and tests/rdkit_check (explicit paths): 1042 passed, 6 skipped; 32.95 s / 170.3 MB / 0 (under 45 s).
- Part 3 `uv run pytest -q tests/test_records.py tests/test_runner_contract.py tests/test_runners.py tests/test_adapters.py`: 271 passed; 21.91 s / 60.2 MB / 0 (under 30 s).
- Licence gate `uv run python -I tools/licence_gate.py`: exit 0.
- Floor (R8), pydantic 2.6.4 (`pydantic.VERSION` printed 2.6.4): `PYTHONPATH=src <venv>/bin/python -m pytest -q -p no:cacheprovider tests/test_formal_charges.py tests/test_core_asset.py --deselect tests/test_core_asset.py::test_version_equals_the_installed_metadata_version`: 422 passed, 1 deselected; 1.88 s / 121 MB / 0. Setup caveat: the first run without the deselect gave 422 passed, 1 failed: `test_version_equals_the_installed_metadata_version` needs `eta-chemkit` installed as a distribution, which the scratch env deliberately lacks (I ran from `src` via PYTHONPATH to avoid a build that would fetch hatchling and pathspec). That is my setup, not a product defect; the same test passes in the project env (part 2).
- Targeted: `uv run pytest -q tests/test_formal_charges.py tests/test_records.py tests/test_core_asset.py`: 494 passed; 2.1 s / 121 MB / 0.

## Ledger
`ensure-node --from-spec`: exit 0, asset `files` before `[src/eta_chemkit/core/asset.py]`, after that plus `tests/test_formal_charges.py`; nothing dropped; the three other touches are owned by permutations, logging and runners and were skipped by the tool. `hypergraph_updater.py --from-diff 0b0a231 --apply --slice OPR.0.6.0.2 --json`: exit 0; nodes asset, logging, permutations dirty; radius adapters, alignment, asset, core, geom, graph, io_xyz, logging, mapping, permutations, ring_scan, runners, transforms, validators, zmatrix; `lore_stale_candidates` empty; unmapped only `missions/**` progress files and untracked `spec/archive/**`.

## Deviations for the auditor
1. Spec item 4 says "a before-validator sets the derived value when the field is absent". I used the after-validator (`_invariants`): absent (`record_schema` not in `model_fields_set`) takes the derived value, stated must equal it. A before-validator on `CalculationRecord` breaks `model_validate_json` (the parsed dict is re-validated in strict Python mode, so JSON arrays are refused for tuple fields; 20+ existing tests failed). Behaviour matches R4 for every input; it is recorded in the mission NOTES.
2. Edge: `record.model_copy(update={"input_asset": <asset with charges>})` on a stated-`/1` record raises ValueError, because `model_copy` re-validates with the stated schema. No test or runner does this.
3. `read_jsonl`'s validation-failure message now reads `not a valid CalculationRecord (<schema>): ...` (R4: every message for a string schema names it).
4. The spec's "fake-engine CalculationRecord" test builds the record directly; no engine fake is involved because the record type is the unit.
5. The v0.5.0 asset/record literals were captured from the code at 0b0a231 (core/asset, logging and runners are unchanged since 7d4b863 except errors.py) using a hand-made water asset with bonds, maps and provenance, so every serialised field is exercised; the test module does not read `tests/fixtures/`.
6. Licence read order caveat above.
