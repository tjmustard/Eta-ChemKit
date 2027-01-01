---
slice: OPR.0.5.0.1
candidate_sha: e3b2b41ddbf8e2cf47cbfd9cb3007eda9e8ddd2d
artifact_type: guard
verdict: CLEAR
money_evidence: 71 new tests pass; part 1 604 passed, part 2 998 passed, licence
  gate exit 0, all through the lane
---

# Guard proof: OPR.0.5.0.1 records (Start 858fb671a85398d9384e08b365ff8fd40d12d36e)

Runs were by hand under the standing lane grant (row qitem-20270101015541-0f8b92925896c595, split approved by row qitem-20270101041221-cdc806f6f04e85c1): each under `timeout -s KILL 120 /usr/bin/time -v`, one after the other, never the whole suite at once. No real engine ran. No dependency was added.

## Red first (recorded)
`uv run pytest -q tests/test_records.py tests/test_core_asset.py tests/test_core_elements.py tests/test_preflight_validator.py` with the tests and the four pin edits in place and no code: exit 2, collection error `ModuleNotFoundError: No module named 'eta_chemkit.logging'`; wall 0.57 s, peak 76,564 kB. (The count pins would also have failed, 47 != 52, once collection worked.)

## Green
| run | command (exact) | exit | result | wall | peak RSS |
|---|---|---|---|---|---|
| new tests | `uv run pytest -q tests/test_records.py` | 0 | 71 passed | 0.53 s | 57,592 kB |
| part 1 | `uv run pytest -q tests/test_geom_transforms.py tests/test_geom_graph.py tests/test_zmatrix_ring_scan.py` | 0 | 604 passed, 1 skipped | 29.78 s | 76,484 kB |
| part 2 | see below | 0 | 998 passed, 6 skipped (v0.4.0 count unchanged) | 30.99 s | 169,288 kB |
| part 3 | `uv run pytest -q tests/test_records.py` (grows slice by slice) | 0 | 71 passed | 0.46 s | 57,420 kB |
| licence gate | `uv run python -I tools/licence_gate.py` | 0 | every package pass | 0.06 s | 28,392 kB |

Part 2 command line (R18, reused by later slices; every `tests/test_*.py` except the part-1 files and the part-3 files, explicit paths, plus `tests/rdkit_check`):
`uv run pytest -q tests/test_bond_rules.py tests/test_bond_rules_tsopt.py tests/test_core_asset.py tests/test_core_elements.py tests/test_element_data_quantities.py tests/test_graph_key.py tests/test_isomorphism.py tests/test_lazy_exports.py tests/test_licence_gate.py tests/test_preflight_valence.py tests/test_preflight_validator.py tests/test_scan_fixtures.py tests/test_topology_diff.py tests/test_topology_stereo.py tests/rdkit_check`
(Later slices add `tests/test_runner_contract.py` and `tests/test_runners.py` to part 3 only; part 2's list is unchanged.)

No part passed 50 s. Nothing was killed.

## Changes to existing tests: R2's nine lines and nothing else
```
tests/test_core_asset.py:    + "MAX_STEPS", "RUNTIME_ERROR", "ENGINE_OUTPUT_UNPARSEABLE", "INVALID_RUNNER_INPUT", "INVALID_RECORD" (appended to _EXPECTED_CODES)
tests/test_core_asset.py:    - assert len(ErrorCode) == 47   + assert len(ErrorCode) == 52
tests/test_core_elements.py: - assert len(ErrorCode) == 47   + assert len(ErrorCode) == 52
tests/test_geom_transforms.py: - assert len(ErrorCode) == 47 + assert len(ErrorCode) == 52
tests/test_preflight_validator.py: - assert len(ErrorCode) == 47 + assert len(ErrorCode) == 52
```
No change to `validators` or `geom` code.

## Proof contract, item by item
- US1: `test_a_record_of_every_status_round_trips_through_json`, `test_opt_converged_round_trips_with_output_and_diff`, `test_r1_*` (every one of the 52 codes under each of the six non-CONVERGED statuses: accepted exactly when R1 allows, else `ValueError`; PREFLIGHT_FAILED with TIMEOUT rejected; RUNTIME_ERROR with only ENGINE_OUTPUT_UNPARSEABLE valid; CONVERGED with WARNING TOPOLOGY_SEARCH_LIMIT and WARNING IO_ERROR valid), and one test per other invariant (opt+CONVERGED output symbols and order, output_asset only for opt, topology_diff only with output_asset, n_imag_freqs only for hess, error ordering), per-field rules, immutability and `extra="forbid"`, settings int/float/bool/str types after a round trip.
- US2: append creates the file, one `\n`-terminated line, mode 0o644 under the umask; two records read back in order; two processes x 50 appends give 100 parseable lines, each process's own order intact; malformed JSON, validation failure, `ck-record/2`, missing schema, empty line, non-object, non-UTF-8 and a torn final line each raise `INVALID_RECORD` naming the 1-based line (torn adds a `suggested_fix` to truncate); a missing path or a directory raises `IO_ERROR` naming the basename only.
- `len(ErrorCode) == 52`: `test_five_new_codes_are_appended_in_order_and_the_count_is_52`, plus the four pins above.
- D-1: `test_eta_chemkit_logging_is_not_the_stdlib_logging`; an AST test pins absolute imports and no `runners` import in `logging`.

## Licence and dependency record
No dependency, package, data file or third-party code was added or read. Standard library only (`fcntl`, `os`, `json`, `re`, `math`, `datetime`). `uv.lock` and `pyproject.toml` are unchanged. Licence gate exit 0. Mission 5.6 names no licence read for this slice.
