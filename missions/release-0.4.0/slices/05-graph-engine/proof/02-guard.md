---
slice: OPR.0.4.0.5
candidate_sha: 95bbd0fc500c7a3047ae79033716d287b50510ef
artifact_type: guard
verdict: CLEAR
money_evidence: U1 iterative (1100 waters find 4.9s, old engine RecursionError);
  N1 1000 waters key 0.04s; p1 604 pass 35.9s, p2 956 pass 35.5s; licence gate
  exit 0
---

# OPR.0.4.0.5 guard proof, iteration 2 (audit FAIL 1/5: U1, N1)

Start 48d9468 (iteration 1). Candidate = the work tree, then the iteration commit.

- **U1.** `find_isomorphism` and `canonical_form` now keep an explicit stack (no recursion). Tests: 1,100 identical waters (`z [8,1,1]*1100`) `find_isomorphism(g, g)` returns the identity map in 1,099 steps with no RecursionError (alone under the 120 s kill: 4.9 s wall, 142 MB RSS; 43 s and 312 MB under tracemalloc, which is why the test does not use it); a hub with 30 identical two-atom arms runs both searches under `sys.setrecursionlimit(current + 15)`. The same hub test against the iteration-1 engine (copied from `git show HEAD:`) raises RecursionError, so the test catches the fault; and a budget of 5 on it raises `TOPOLOGY_SEARCH_LIMIT`, not RecursionError.
- **N1.** `canonical_form` is now the sorted sequence of the connected components' forms (components found by union-find over edges; each component by the existing search; ordered by serialised form, ties by smallest atom; identical labelled components searched once and reused). Single-component keys unchanged: the four PINNED literals still pass, with no edit to them. Elementary graph theory, no implementation read.
  - graph_key (`bonds="asset"`, alone, 1 run): 1,000 waters (3,000 atoms) 0.041 s, tracemalloc peak 1.2 MB; 1,100 waters 0.044 s, 1.4 MB; a mixed box of 330 fragments (300 waters, 20 ethanes, 5 neopentanes, 3 benzenes, 2 H2; 1,185 atoms) 0.018 s, 0.4 MB; 40 ethanes 0.003 s (the lead measured 16.9 s before). 0 search steps for all boxes. Whole script 0.34 s, 60 MB RSS, exit 0.
  - Tests: keys equal under relabelling and under a mirror order and an interleaved order of whole fragments (mixed box), a small swap case, the by-hand serial of H2 + water (`ck1|n=5|z=1,1,1,1,8|e=0-1:1;2-4:1;3-4:1`), and unequal keys for differing fragment multisets (C4H14 as ethane+2 methane vs propane+methane+H2; 5 vs 6 waters; 3 waters+2 ethanes vs 2+3).
- Lane, one after the other, each under `timeout -s KILL 120 /usr/bin/time -v`: targeted `tests/test_graph_key.py tests/test_isomorphism.py` 127 passed (first run) then 45 in test_isomorphism after the docstring edit, exit 0; part 1 604 passed, 1 skipped, exit 0, 35.94 s, 75.5 MB (slower than iteration 1's 26.9 s with no change to those files: host load); part 2 (11 files + tests/rdkit_check) 956 passed, 6 skipped, exit 0, 35.50 s, 168.4 MB. Neither part is over 50 s; part 2 grew about 14 s from the new tests (the 1,100-water search 4.9 s, the hub test 1.8 s, the 1,000-water key). `uv run python -I tools/licence_gate.py`: exit 0, 13 packages, 0 failures.
- Ledger: node files unchanged, description updated (1,689 chars); updater `--from-diff 48d9468 --apply` exit 0, unmapped: pipeline files, NOTES, architecture.yml, untracked spec/archive/. The auditor's audit_failed marks in PROGRESS/SPEC and the lead's NOTES ruling are in this commit.
- Not done, by scope: find_isomorphism on many identical fragments is slow (N2, slice 06's); the twin-assignment limit goes in slice 07's README.
