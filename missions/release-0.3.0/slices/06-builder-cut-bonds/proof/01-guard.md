---
slice: OPR.0.3.0.6
candidate_sha: 1d02338b9d93b7ba8b6435bd19e8711da1f1551e
artifact_type: guard
verdict: CLEAR
money_evidence: red 6 failed on d883819 src; green 1186 passed/2 skipped exit 0;
  one lead-ruled pin moved
---

## Evidence (builder, OPR.0.3.0.6, Start d883819)

- **Red on the old source** (d883819 extracted by `git archive`, new tests copied in, `eta_chemkit.__file__` checked to be the old tree): `6 failed, 400 deselected in 0.36s`. 0a/0b (`test_h1_*`, `test_m1_*`), 0c, 0d (`DID NOT RAISE ChemKitError`), 0e (`cyclopentane double_ended: [(0, 1)] != [(3, 4)]`) and 0f all fail. Ran by hand once under operator row qitem-20270101011831-8203a906793ca5b8 (TJ lane decision B): wall 0:30.18, max RSS 123,332 KB, exit 0, not killed. Earlier lane attempts opr6-red and opr6-red-2 exited 75 (host busy, no verdict); opr6-red-3 cancelled by the builder.
- **Green, full suite, after the fix and the one re-pin**: `uv run pytest -q --no-header -p no:cacheprovider -s` -> `1186 passed, 2 skipped in 28.47s`, exit 0; wall 0:28.61, max RSS 123,192 KB, by hand under the same grant (lead ruling 01-01 01:20Z). The first green run (same script) had 1185 passed, 1 failed: the pin below.
- **Proof items**: H1 gives `[(0, 5)]` with (4, 5) held; M1 gives `[(0, 1), (0, 5), (2, 3)]`; `forest_cut` cyclohexane roots (0, 2, 4) gives `(((0, 1), 0), ((0, 5), 0), ((2, 3), 0))`; 0e property test passed, successes per fixture: cyclopentane 12, cyclohexane 14, crown_12_4 26, cyclooctadecane 38, cyclooctadecane_scrambled 38, norbornane 18, trans_decalin 24, dimethylcyclohexane_cis12 14, fluoro_methyl_cyclohexane 14, nickelacyclopentane 12, ts_like_diels_alder 2; none skipped for DEGENERATE_GEOMETRY.
- **Moved pins** (item 6): exactly one. `tests/test_geom_graph.py::test_forest_cut_pinned_results`, `forest_cut(dimethylbutane_22, (0, 1, 2, 3))`: old `()` -> new `(((0, 3), 0), ((1, 3), 0))` (roots' chain pairs (0,1), (1,2) are non-bonded, so they are virtual edges; root rows hold (0,1), (1,2), (2,3); unheld bonds are (0,3), (1,3)). Lead ruling 01-01 (row qitem-20270101011953-e1f05f27, recorded in missions/release-0.3.0/NOTES.md). No builder, scan, `select_ring_cut_bond`, `scan_sides` or round-trip pin moved.
- **Licence checks**: no dependency added or changed; n/a.
- **CHANGELOG**: only the `eta_chemkit.geom.ring_scan` bullet under [0.3.0] "Added" changed; README untouched.
- **Ledger/updater**: `graph` and `ring_scan` descriptions updated via `hyper_ledger.py ensure-node` (exit 0); `hypergraph_updater.py --from-diff d883819 --apply --slice OPR.0.3.0.6` exit 0: dirty/needs_review eta_chemkit, geom, graph, ring_scan, zmatrix; lore stale: ADR-0018.
