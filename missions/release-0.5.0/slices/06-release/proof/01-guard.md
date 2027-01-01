---
slice: OPR.0.5.0.6
candidate_sha: 4daee078ebaf3e7dfe194aab87ec8043ffd87faa
artifact_type: guard
verdict: CLEAR
money_evidence: parts 1,2,3 and handoff cmd exit 0 (604/999/249/76 passed),
  licence gate 0, no dependency change, lazy exports proven
---

# OPR.0.5.0.6 guard proof

Start ccb493b543fe9d1832e0cf88261f2944a433f728. Runs were by hand under the standing lane grant (row qitem-20270101015541-0f8b92925896c595, split row qitem-20270101041221-cdc806f6f04e85c1): one after the other, each under `timeout -s KILL 120 /usr/bin/time -v`. No real engine ran. Nothing was killed; no part passed 50 s.

## Red first (recorded)
`uv run pytest -q tests/test_lazy_exports.py` with the new test and no code: exit 1, `1 failed, 2 passed`, `AssertionError: 0.4.0` (the version check runs first); 0.65 s, 42,372 kB.

## Green
| run | command | exit | result | wall | peak RSS |
|---|---|---|---|---|---|
| lazy tests | `uv run pytest -q tests/test_lazy_exports.py` | 0 | 3 passed | 0.49 s | 43,708 kB |
| part 1 | `uv run pytest -q tests/test_geom_transforms.py tests/test_geom_graph.py tests/test_zmatrix_ring_scan.py` | 0 | 604 passed, 1 skipped | 29.78 s | 76,156 kB |
| part 2 | the command line of slice 01's proof (15 paths, unchanged) | 0 | 999 passed, 6 skipped (998 + the new lazy-export test `test_v050_names_are_lazy_and_resolve_to_their_module` in tests/test_lazy_exports.py) | 30.88 s | 169,668 kB |
| part 3 | `uv run pytest -q tests/test_records.py tests/test_runner_contract.py tests/test_runners.py` | 0 | 249 passed | 17.97 s (under 30 s) | 62,792 kB (under 300 MB) |
| handoff command | `uv run pytest tests/test_runners.py -q` | 0 | 76 passed | 2.75 s | 55,824 kB |
| licence gate | `uv run python -I tools/licence_gate.py` | 0 | pass | 0.08 s | 28,640 kB |

Part 1's first run of this slice ran before the edit to tests/test_core_asset.py; the source under test in part 1 (geom) is unchanged by this slice.

## Lead-ruled edit to a v0.4.0 test (stop, row qitem-20270101074944-ccb62f0dfb8c6624, approved 01-01 07:49Z)
`tests/test_core_asset.py::test_public_exports_match_on_both_levels` only: a `v050_names` set (`CalculationRecord`, `append_jsonl`, `read_jsonl`, `XtbRunner`, `PyscfRunner`), `__all__` equality widened to `names | validators_names | v050_names`, and the version pin `"0.4.0"` -> `"0.5.0"`. Nothing else in the file changed. Part 2 first ran with two failures here; the other one (`test_version_equals_the_installed_metadata_version`) was a stale editable-install metadata (0.4.0), fixed by `uv sync --offline --reinstall-package eta-chemkit` (exit 0; uv.lock and pyproject.toml untouched), a setup fault, not a product defect.

## Proof contract
- US12: `__version__ == "0.5.0"`, `import eta_chemkit` loads none of runners, logging, validators, geom, the five new names resolve to their module's object, `"logging"`/`"runners"` not in `__all__`, `eta_chemkit.logging is not logging`, MaceRunner and UmaRunner not exported: all in the new lazy-export test (green).
- US12 documents: README and CHANGELOG `[0.5.0]` state each runner's shipped tasks (xtb opt only; pyscf energy only), the refusals and their reasons, MACE and UMA deferred pending TJ's ASE Q-1, location precedence, CPU only, no downloads, the fail-closed rule and "documented, not measured", every path-carrying record field, the unbounded stdout/stderr files, the diff outside the timeout with inferred bonds, `ck-record/1` and the strict reader, POSIX only, the 16 kB tail limit (slice 03 N1), pyscf's gto.M keyword inference (slice 04), `PREFLIGHT_FAILED`, the Popen/process-group deviation, and the v0.4.0 FrozenMap JSON fix under Fixed. Each claim was checked against the code (`__init__`, `xtb_runner.py`, `pyscf_runner.py`, `contract.py`, `records.py`).
- US11: no test needs an engine; the licence gate exits 0; `git diff -- pyproject.toml uv.lock` is empty (no dependency change). v0.5.0 adds no package, so no new bundled SBOM exists to read; follow-up (a) stays with v0.9.0.
- Also in this slice: the slice 04 nit, `test_wheel_carries_the_template` now passes `--offline` to `uv build` (it passed in part 3).

## Ledger
`hyper_ledger.py ensure-node --from-spec` exit 0 (added `missions/release-0.5.0/NOTES.md` to `eta_chemkit`'s files). `hypergraph_updater.py --from-diff ccb493b --apply --slice OPR.0.5.0.6 --json` exit 0: nodes core, eta_chemkit, runners; radius adds logging, validators. Note: the `eta_chemkit` node's description still says `__version__ = "0.4.0"`; I did not hand-edit the ledger.

## Living Master Plan open items (listed in docs/Living_Master_Plan.md)
Q-1 ASE, geomeTRIC licence, Q-3 B real-engine check, RT-05 override, ruff letter, v0.4.0 Q-1 vdW.
