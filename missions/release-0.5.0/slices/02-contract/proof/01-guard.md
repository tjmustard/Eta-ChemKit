---
slice: OPR.0.5.0.2
candidate_sha: 938ba1f6b19d56fed6237cf075f02d78ea9e675c
artifact_type: guard
verdict: CLEAR
money_evidence: 91 new contract tests pass; part 1 604, part 2 998, part 3 162
  passed, licence gate exit 0, all through the lane
---

# Guard proof: OPR.0.5.0.2 runner contract (Start 15310eeb92861346426cce312995bd0ce1c5325d)

Runs were by hand under the standing lane grant (row qitem-20270101015541-0f8b92925896c595, split approved by row qitem-20270101041221-cdc806f6f04e85c1): each under `timeout -s KILL 120 /usr/bin/time -v`, one after the other, never the whole suite at once. No real engine ran. No dependency was added; `pyproject.toml` and `uv.lock` are unchanged.

## Red first (recorded)
`uv run pytest -q tests/test_runner_contract.py` with the tests written and `src/eta_chemkit/runners/contract.py` moved aside: exit 2, `ModuleNotFoundError: No module named 'eta_chemkit.runners.contract'` (collection error); 0.34 s, 64,424 kB. Disclosure: the contract code had been drafted before this run, so the red is "no module", not a per-test failure list.

## Green
| run | command (exact) | exit | result | wall | peak RSS |
|---|---|---|---|---|---|
| part 1 | `uv run pytest -q tests/test_geom_transforms.py tests/test_geom_graph.py tests/test_zmatrix_ring_scan.py` | 0 | 604 passed, 1 skipped | 24.46 s | 76,156 kB |
| part 2 | the R18 line from slice 01's proof (15 explicit files plus `tests/rdkit_check`) | 0 | 998 passed, 6 skipped (v0.4.0 count unchanged) | 29.66 s | 168,408 kB |
| part 3 | `uv run pytest -q tests/test_records.py tests/test_runner_contract.py` | 0 | 162 passed (71 + 91) | 14.52 s | 58,232 kB |
| licence gate | `uv run python -I tools/licence_gate.py` | 0 | every package pass | 0.06 s | 28,996 kB |

Part 3 is under 30 s and 300 MB. No part passed 50 s. Nothing was killed.

## Proof contract, item by item
- US3, R6, R7: `test_an_absent_engine_is_a_record_and_starts_no_process` (PATH holds a marker-writing `xtb`; marker absent), `test_r6_precedence_argument_then_env_then_path` (three fakes print distinct versions; each `location_source`), `test_r7_a_relative_executable_runs_from_another_cwd`, `test_r7_an_empty_or_dot_path_entry_never_finds_the_cwd`, empty argument and env raise, a Python-style location never searches PATH.
- US4, R4: `test_timeout_leaves_the_grandchild_dead_and_scratch_per_keep_scratch` (keep False and True), `test_a_group_that_ignores_sigterm_is_killed_after_the_grace`, `test_a_keyboard_interrupt_propagates_after_cleanup` (`_thread.interrupt_main` from a timer), `test_an_exception_raised_while_waiting_propagates_after_cleanup`, `test_a_normal_exit_still_kills_a_daemonised_grandchild`, `test_a_probe_leaves_no_grandchild_either`; each asserts pipe EOF on a FIFO the grandchild holds (after a marker proves it ran) and the scratch root empty or holding the one kept directory. Unremovable scratch: a WARNING IO_ERROR with status unchanged; a group that will not die keeps scratch with a WARNING.
- US5, R3: rows 4-10 each have a test (`test_row_5_*` to `test_row_10_*`, `test_a_timeout_is_a_record_with_a_timeout_payload`); `test_no_fake_without_a_success_signal_is_converged` over all four tasks; a transient failure line followed by final success is CONVERGED; an exit 0 without success, a non-finite or malformed value and an unparseable outcome file are ENGINE_OUTPUT_UNPARSEABLE.
- US6, US7, US13: the opt diff equals `diff_topology(input, output, search_budget=...)`; the caught TOPOLOGY_SEARCH_LIMIT is a WARNING with `topology_diff=None` (driven by patching `diff_topology`: see deviations); MAX_STEPS carries geometry and diff; R19 provenance keys; a 0.3 A H-H pair gives PREFLIGHT_FAILED with no process (not even the probe); warnings copied; `preflight=None`; unknown profile raises; `ts_guess` with active bonds; the scratch path (as given and realpath), the cwd and argv printed to stderr and a sentinel environment value are absent from the serialised record; `command` holds no scratch path; R14: a 5 MB stdout gives a 4,000-character tail with every read at most 16,000 bytes.
- Every record from `_run` round-trips through `append_jsonl` and `read_jsonl`, relabelled diffs included (after the FrozenMap fix).

## Changes outside the slice's touches (for the auditor)
- `src/eta_chemkit/core/frozen.py` (lead-authorised scope addition, row text 01-01 06:50Z): on JSON input, a `FrozenMap[int, V]` key accepts a canonical decimal string only (`0`, `7`, `-3`); `01`, `+1`, ` 1`, `1.0`, `-0` and the empty string raise; python input and serialisation unchanged. Found because a `TopologyDiffResult` with a `permutation_map` did not survive `model_validate_json`. New tests only, in `tests/test_runner_contract.py`: FrozenMap keys, every tier of `TopologyDiffResult`, and a record with a relabelled diff. No v0.4.0 test changed. Ledger: `frozen` and `validators` descriptions updated. The CHANGELOG line is slice 06's. Noted in `missions/release-0.5.0/NOTES.md`.

## Licence and dependency record
No dependency, package, data file or third-party code was added or read. Standard library only (`subprocess`, `os`, `signal`, `tempfile`, `shutil`, `time`, `re`, `math`, `uuid`). No engine source, documentation or weights were read.
