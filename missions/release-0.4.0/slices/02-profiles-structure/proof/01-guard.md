---
slice: OPR.0.4.0.2
candidate_sha: b88a9dd464a7f8ae0f8418e5d6fb4f7fdbb59210
artifact_type: guard
verdict: CLEAR
money_evidence: split suite parts 1+2 exit 0 (27.5 s, 16.3 s), licence gate exit
  0; preflight tests 102 passed
---

# Guard proof: OPR.0.4.0.2

Start cbcf346d4a4e11012c1813ba0ab373bfaff85e37. Tier 2 graph (bonds/rule/scale, R8 raise, inference failure reported), METAL_IN_ORGANIC_PROFILE, haptic sites with COORDINATION_IMPLAUSIBLE, ts_guess ACTIVE_BOND_OUT_OF_RANGE and active-pair removal. Red run: the new tests against slice 01's preflight.py gave 16 failed, 86 passed (pre-edit run; one further failure in that run was a fixture parity slip fixed before green).

Runs by hand under the standing grant, one at a time, `timeout -s KILL 120 /usr/bin/time -v`, none killed:

| # | Command | Exit | Wall | Peak RSS | Result |
|---|---|---|---|---|---|
| 1 | `uv run pytest tests/test_preflight_validator.py -q` | 0 | 1.00 s | 99 MB | 102 passed |
| 2 | suite part 1: `uv run pytest -q tests/test_geom_transforms.py tests/test_geom_graph.py tests/test_zmatrix_ring_scan.py` | 0 | 27.47 s | 75 MB | 604 passed, 1 skipped |
| 3 | suite part 2: `uv run pytest -q` on test_bond_rules, test_bond_rules_tsopt, test_core_asset, test_core_elements, test_licence_gate, test_preflight_validator, test_scan_fixtures, tests/rdkit_check | 0 | 16.31 s | 123 MB | 806 passed, 6 skipped |
| 4 | `uv run python -I tools/licence_gate.py` | 0 | n/a | n/a | gate passed |

No new dependency, no licence change. Updater `--from-diff cbcf346 --apply --slice OPR.0.4.0.2`: exit 0, node validators only. Not run: ruff (absent).
