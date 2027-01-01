---
slice: OPR.0.4.0.7
candidate_sha: ffe689567266944a52fe09ee56e7d4b553e6aac4
artifact_type: guard
verdict: CLEAR
money_evidence: 40 targeted pass; lane p1 604 pass 30.5s, p2 996 pass 31.6s;
  1001-atom relabel 0.16s with stereo on; licence gate exit 0
---

# OPR.0.4.0.7 guard proof

Start 4d1c6cc. Candidate = the slice commit (auto). No new dependency, data or licence check.

- Red: `tests/test_topology_stereo.py` (11 tests) on the slice 06 `topology_diff.py` (stashed back): 7 failed, 4 passed, exit 1, 0.30 s. Failing: the volume helper is missing; enantiomers, pure reorder against the mirror image, meso mirror relabel, the (R,R) diastereomer, the flattened centre (`stereo_unjudged` empty) and the sigma-search budget raise. The code was restored unchanged.
- Targeted (`tests/test_topology_stereo.py tests/test_topology_diff.py`): 40 passed, exit 0, 2.56 s wall, 63.8 MB RSS.
- Lane part 1 (`tests/test_geom_transforms.py tests/test_geom_graph.py tests/test_zmatrix_ring_scan.py`): 604 passed, 1 skipped, exit 0, 30.51 s wall, 74.8 MB RSS.
- Lane part 2 (every other `tests/test_*.py` by explicit path, incl. `tests/test_topology_stereo.py`, + `tests/rdkit_check`): 996 passed, 6 skipped, exit 0, 31.63 s wall, 168.3 MB RSS. Under the 50 s line.
- `uv run python -I tools/licence_gate.py`: exit 0.
- Ledger: `ensure-node --from-spec` added `tests/test_topology_stereo.py`; description replaced through `--description-file` (1,796 chars). `hypergraph_updater.py --from-diff 4d1c6cc --apply --slice OPR.0.4.0.7 --json`: node `validators`, `unmapped` = pipeline files and the untracked `spec/archive/`.
- Slice 06's tests pass unchanged (40 targeted, both lane parts).

**Outcomes asserted (US13).** (R)- vs (S)-CHFClBr (S by reflection through x = 0): CHEMICALLY_CHANGED/ERROR, one STEREO_INVERTED on atom 0, `permutation_map` None. Unchanged chiral molecule: IDENTICAL_INDEXED. Pure reorder (relabelling formula k = 0..3): EQUIVALENT_RELABELED, no stereo finding; a reorder of the mirror image against the original: CHEMICALLY_CHANGED with STEREO_INVERTED. Meso FClHC-CHClF (inversion centre, centres of opposite V): its mirror-automorphism relabel at equal order is IDENTICAL_INDEXED with no issue; mirror plus an element-order-changing reorder is EQUIVALENT_RELABELED (at least two such reorders); reflecting one carbon's substituents (the (R,R) diastereomer) is CHEMICALLY_CHANGED with STEREO_INVERTED on atom 1. Flattened CHFClBr: `stereo_unjudged == (0,)`, IDENTICAL_INDEXED, also against its mirror image. `V` of the ideal tetrahedron = 4/(3 sqrt 3) = 0.7698. `search_budget=1` on the meso mirror relabel raises TOPOLOGY_SEARCH_LIMIT (the sigma search shares the budget).

**Timing (item 6, with stereo on).** 1,001-atom relabel (C333H668, k = 1, `bonds="asset"`): 0.158 s in the new test, 0.148 s in slice 06's test (target < 1 s met). C60 identity through `diff_topology`: 0.000 s, IDENTICAL_INDEXED. C60 has no stereocentre (1-WL finds none in a 3-coordinate graph), so the sigma search never runs on it; no fixture here exercises sigma on a large symmetric graph.

**Deviations for the auditor to rule on.**
1. *No second bond inference.* The hook keeps slice 06's signature. `before`'s bond graph is `g_after` pulled back through `pi` (an isomorphism), so `stereocentres()` sees exactly the graph the tier compared.
2. *Flat sigma image.* A judged centre whose image under sigma(pi) has |V| < 0.2 is treated as not inverted (R3 defines inversion only between judged signs).
3. *Empty map.* `_stereo_findings` returns `((), ())` for an empty `pi` before reading any asset, which keeps slice 06's hook test (`_stereo_findings(None, None, None, {}, ...)`) passing unchanged.
4. *Twin limit named.* The one-line twin-assignment comment is in the hook docstring (lead's note for slice 09's README).
5. *Flat fixture.* Flattened CHFClBr against the tetrahedral one changes bonds (Cl-Br forms at 90 degrees), so that pair is not a stereo test; the flat cases use the same flat geometry and its mirror image.
