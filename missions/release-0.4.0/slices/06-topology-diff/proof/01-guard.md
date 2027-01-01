---
slice: OPR.0.4.0.6
candidate_sha: c9e13cdd9da0bffa969e44c6f69e2bead2d0d490
artifact_type: guard
verdict: CLEAR
money_evidence: 29 targeted pass; lane p1 604 pass 36.1s, p2 985 pass 31.6s;
  1001-atom relabel 0.11s, 1000 waters 0.17s (whole-graph 3.66s); licence gate
  exit 0
---

# OPR.0.4.0.6 guard proof

Start cf6adc6. Candidate = the slice commit (auto). Spec-conflict resolution cited: lead note in `missions/release-0.4.0/NOTES.md` (row of 01-01 05:13Z: "R4 stands", C60 reorder tested as CHEMICALLY_CHANGED, the budget-1 raise on neopentane/decalin).

- Red before the module: with `validators/topology_diff.py` moved aside, `uv run pytest tests/test_topology_diff.py -q -x`: collection error `No module named 'eta_chemkit.validators.topology_diff'`, exit 2, 0.45 s. The module was put back unchanged.
- Targeted: `uv run pytest tests/test_topology_diff.py -q -s`: 29 passed, exit 0, 2.0 s wall, 62 MB RSS.
- Lane part 1 (`tests/test_geom_transforms.py tests/test_geom_graph.py tests/test_zmatrix_ring_scan.py`): 604 passed, 1 skipped, exit 0, 36.12 s wall, 75.5 MB RSS.
- Lane part 2 (every other `tests/test_*.py` by explicit path, incl. `tests/test_topology_diff.py`, + `tests/rdkit_check`): 985 passed, 6 skipped, exit 0, 31.60 s wall, 168.9 MB RSS. Under the 50 s line.
- `uv run python -I tools/licence_gate.py`: exit 0, 13 packages, 0 failures. No new dependency, data or licence check.
- Ledger: `ensure-node --from-spec` kept all 11 recorded `files` and appended `src/eta_chemkit/validators/topology_diff.py` and `tests/test_topology_diff.py` (none dropped); description replaced through `--description-file` (1,549 chars; a first, longer text was refused at 2,000). `hypergraph_updater.py --from-diff cf6adc6 --apply --slice OPR.0.4.0.6 --json`: exit 0, node `validators` dirty, no lore stale marks; `unmapped` = pipeline files (mission and slice PROGRESS/SPEC/NOTES, architecture.yml) and the untracked `spec/archive/`.
- No ruff on this host (slice 09).

**Fixtures and outcomes (each asserted).** Ethane unchanged and a pure 120 degree methyl rotation: IDENTICAL_INDEXED/INFO, no map. Cyclopentane H swap and ethane methyl exchange: EQUIVALENT_RELABELED/WARNING, moved (6, 8) and (2, 5), one ATOMS_RELABELED, notes `H 2 (on C 0) <-> H 5 (on C 1): equivalent sites`. Glycine to zwitterion: CHEMICALLY_CHANGED, broken (4, 9), formed (0, 9), offending (0, 4, 9). Methanol with C-O 3.0 A: BOND_BROKEN + FRAGMENT_COUNT_CHANGED. Removed atom: COMPOSITION_CHANGED, graph_compared False. Charge and multiplicity-only change: CHARGE_STATE_CHANGED alone. Cope-like C8H8: CHEMICALLY_CHANGED, index-level lists, isomorphic unpinned. Engine reorders of glycine, cyclopentane, neopentane, C20, decalin: EQUIVALENT_RELABELED with heavy atoms moved. Decalin vs bicyclopentyl: BOND_BROKEN/BOND_FORMED at equal order, TOPOLOGY_CHANGED reordered. `"asset"` order 1.0 to 2.0: BOND_ORDER_CHANGED. `stereo_unjudged == ()` throughout. For every EQUIVALENT_RELABELED result the map carries before's edges onto after's, moved atoms are H or degree-1 at equal order, and `permutation == IndexPermutation.from_mapping`.

**1,000-atom relabel** (C333H668, formula relabelling 1, `bonds="asset"`): 0.108 s wall in the test, tracemalloc peak 1.6 MB. Target < 1 s: met.

**N2 (lead): 1,000 identical waters (3,000 atoms), relabelled, one run under `timeout -s KILL 120 /usr/bin/time -v`, exit 0, 1.37 s total, RSS 54 MB.** `diff_topology` takes 0.212, 0.172 and 0.156 s for relabellings 0, 1, 2 (EQUIVALENT_RELABELED, 2,997, 2,889, 2,930 atoms moved), tracemalloc peak 3.4 MB; the same box against itself 0.005 s. The whole-graph `find_isomorphism` on the same pair (the call the spec names, before the component-wise match): 3.663 s, RSS 130 MB. The spec's < 1 s relabel target holds for water boxes too.

**Deviations for the auditor to rule on.**
1. *Component-wise matching.* Item 5 calls `find_isomorphism(g_before, g_after, ...)`. With one component on each side that is exactly the call. With several, `diff_topology` calls it per matched pair of fragments (`_match` in `topology_diff.py`; `_isomorphism.py` untouched): a fragment holding pinned atoms maps onto the fragment holding them, the rest are paired by `canonical_form` (equal forms are interchangeable), the same-atoms fragment first. An isomorphism exists exactly when such a matching does. Reason: N2.
2. *Budget-1 test.* "A budget of 1 on C60 vs its reorder raises" cannot hold: all-carbon keeps the element sequence, so R4 pins every atom and no step is spent. Resolved by the lead (R4 stands): the C60 reorder is tested as CHEMICALLY_CHANGED, and the budget-1 raise is on decalin and neopentane against an engine reorder.
3. *Semibullvalene-like fixture* is the tricyclo[3.3.0.0(2,8)]octa-3,6-diene graph at the graph level (`bonds="asset"`, explicit orders and one H per carbon), not a geometry.
4. *A relabel plus a charge-state change* keeps its `ATOMS_RELABELED`, `moved_atoms` and moiety note but is CHEMICALLY_CHANGED with `permutation_map=None` (the tier is forced; "graph findings are still reported").
5. *Moiety note* indices are 0-based like every index; a cycle of three or more moved atoms is written `H a (on C p) -> H b (on C q) -> H c (on C r) -> H a (on C p): equivalent sites`. An atom's `on` list is its neighbours in `before`'s graph.
6. *Invariants* check `permutation_map` set exactly for EQUIVALENT_RELABELED, and that `moiety_note` is set exactly when atoms moved.
