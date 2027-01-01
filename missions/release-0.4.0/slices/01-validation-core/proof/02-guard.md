---
slice: OPR.0.4.0.1
candidate_sha: a19526a628b0944015336d3bc381996bd42d7e85
artifact_type: guard
verdict: CLEAR
money_evidence: split suite parts 1+2 exit 0 (25.3 s, 16.4 s), licence gate exit
  0; INVALID_ATOM_MAP now reported
---

# Guard proof: OPR.0.4.0.1 iteration 2 (fix of audit FAIL 1/5)

Start aadf77ad6c0befb49aab56452caf0820024d1ce2; iteration 1 commit dccab40305e56069def995d6220df82c1d05b56f. Fix: preflight reports every construction ChemKitError as the only error (the allow-list gate and `_REPORTED_CONSTRUCTION` are gone). `INVALID_ATOM_MAP` is the only construction code outside R7's eight (asset.py raises nine codes in all). Tests added: repeated and negative `atom_map_ids` in `test_construction_faults_are_the_only_error`.

Runs by hand under the standing grant, one at a time, `timeout -s KILL 120 /usr/bin/time -v`, none killed:

| # | Command | Exit | Wall | Peak RSS | Result |
|---|---|---|---|---|---|
| 1 | `uv run pytest tests/test_preflight_validator.py tests/test_core_asset.py -q` | 0 | 3.13 s | 121 MB | 458 passed |
| 2 | suite part 1: `uv run pytest -q tests/test_geom_transforms.py tests/test_geom_graph.py tests/test_zmatrix_ring_scan.py` | 0 | 25.30 s | 75 MB | 604 passed, 1 skipped |
| 3 | suite part 2: `uv run pytest -q` on test_bond_rules, test_bond_rules_tsopt, test_core_asset, test_core_elements, test_licence_gate, test_preflight_validator, test_scan_fixtures, and tests/rdkit_check | 0 | 16.42 s | 123 MB | 782 passed, 6 skipped |
| 4 | `uv run python -I tools/licence_gate.py` | 0 | 0.06 s | 28 MB | 13 packages, 0 failures |

Parts 1 and 2 together cover all ten tests/test_*.py files and tests/rdkit_check: 1386 passed, 7 skipped (iteration 1: 1384 + the 2 new cases). Both parts are under 50 s and 300 MB.
No new dependency. Updater `--from-diff aadf77a --apply --slice OPR.0.4.0.1`: exit 0, same four nodes, no change in marks. `git diff aadf77a -- tests/` is unchanged apart from the two added cases.
Not run: ruff (absent).
