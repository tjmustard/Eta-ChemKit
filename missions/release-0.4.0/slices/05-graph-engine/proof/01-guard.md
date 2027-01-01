---
slice: OPR.0.4.0.5
candidate_sha: 46ce5a96ddc7626d7cad0ea35e56dbc013c89c19
artifact_type: guard
verdict: CLEAR
money_evidence: 116 targeted pass; lane p1 604 pass 26.9s, p2 945 pass 20.9s;
  gates C60 9 steps, C333 2 steps 0.8s; licence gate exit 0
---

# OPR.0.4.0.5 guard proof

Start f188ec0. Candidate = the slice commit (auto).

**Source (item 1).** McKay B. D., Piperno A., "Practical graph isomorphism, II", J. Symb. Comput. 60 (2014) 94-112. DOI 10.1016/j.jsc.2013.09.003 confirmed from the Crossref record (title, journal, volume 60, pages 94-112, authors McKay and Piperno, issued 2014-01; metadata only, `curl api.crossref.org/works/<doi>`). Method parts used: refinement after every individualisation, the target cell, automorphism pruning from two equal leaves, joint refinement of two graphs. I read no implementation (nauty, Traces, bliss, saucy, networkx, RDKit, or a page reproducing one) and no code of any other project; the engine is written from the method's description. The module docstring cites the paper and says "no code read"; a test asserts both.

- Red before the engine: `uv run pytest -q tests/test_graph_key.py tests/test_isomorphism.py`: 2 collection errors (`cannot import name 'graph_key'`, `No module named ...validators._isomorphism`), exit 2, 0.3 s.
- Targeted with the code: `uv run pytest -q tests/test_graph_key.py tests/test_isomorphism.py`: 116 passed, exit 0, ~4.4 s wall, 62 MB RSS.
- Lane part 1 (`tests/test_geom_transforms.py tests/test_geom_graph.py tests/test_zmatrix_ring_scan.py`): 604 passed, 1 skipped, exit 0, wall 26.87 s, RSS 75.8 MB.
- Lane part 2 (the other 11 test files incl. tests/test_graph_key.py and tests/test_isomorphism.py, + tests/rdkit_check): 945 passed, 6 skipped, exit 0, wall 20.92 s, RSS 125.4 MB. (A first attempt exited 4 on a zsh word-splitting mistake of mine, 0.11 s, nothing ran; rerun with the paths spelled out.)
- `uv run python -I tools/licence_gate.py`: exit 0, 13 packages, 0 failures. No new dependency, data or licence check needed.

**R1 gates** (`graph_key`'s engine through `canonical_form`, default budget 1,000,000, `bonds="asset"` graphs; one run under `timeout -s KILL 120 /usr/bin/time -v`, total wall 1.24 s, RSS 47.6 MB, exit 0). Wall is the engine alone without tracemalloc; the peak is `tracemalloc`'s:

| Gate | Atoms | Steps | Engine wall | tracemalloc peak |
|---|---|---|---|---|
| neopentane | 17 | 13 | 0.002 s | < 0.1 MB |
| C20 n-alkane | 62 | 2 | 0.003 s | < 0.1 MB |
| C333H668 n-alkane | 1001 | 2 | 0.80 s (0.11 s through graph_key without tracemalloc) | 1.0 MB |
| C60 | 60 | 9 | 0.011 s | 0.1 MB |
| decalin | 28 | 5 | 0.002 s | < 0.1 MB |
| bicyclopentyl | 28 | 9 | 0.003 s | < 0.1 MB |

All four gate molecules also key through `bonds="infer"` from real geometry (`_chain_with_hydrogens` for C20 and C333, the C60 vertex coordinates): the same key as the graph-level asset (test `test_gates_through_inferred_bonds_match_the_graph_level_keys`). Every gate passed; no budget was raised, no gate skipped or narrowed.

- Informational: `find_isomorphism` on a 1,000-atom relabel (relabelling 4 of C333H668): 0.112 s, 1 step, a valid map (slice 06's target is < 1 s).
- Decalin and bicyclopentyl (1-WL-equivalent): different keys, and `find_isomorphism` returns `None` after 2 steps (both directions tested).
- Correctness beyond the fixtures: canonical-form classes equal a brute-force canonical over all 1024 graphs on 5 atoms (34 classes), over 3^6 order patterns x three element sets on 4 atoms, and over 500 sampled graphs on 6 atoms; `find_isomorphism` agrees with those classes on a grid of 5-atom pairs and every found map is validated (same elements, orders and edges after mapping).
- 100 formula relabellings of each of 23 fixtures (slice 02-03 constructions, cyclopentane, ethane, glycine, neopentane, benzene, C60) give one key each; every single-edge drop or order edit changes the key (ethane, neopentane, benzene, decalin, C60), and 25 edge additions each; charge and multiplicity change the key with `with_state=True` only; orders 1.0 and 2.0 differ.
- R9's string is asserted by hand for H2 and water (`z=1,1,8` with the H first), the state part and `state=-`, and `.6g` (`1.33333`, `2`, `1.5`); the `ck1:` + 64 hex shape; the literal keys of ethane, benzene, neopentane and glycine are pinned in `tests/test_graph_key.py` (`PINNED`).
- Budget: `Budget(1)` on C60 raises `TOPOLOGY_SEARCH_LIMIT` with `measured_value == 1.0`, through `canonical_form` and through `graph_key(search_budget=1)`; a graph that refinement makes discrete needs 0 steps.
- Ledger: `ensure-node --from-spec` kept all 8 recorded `files` entries and appended four; the description was replaced to stay under 2000 characters (`--description-file`); `hypergraph_updater.py --from-diff f188ec0 --apply --slice OPR.0.4.0.5 --json` exit 0, validators dirty, `unmapped` only pipeline files (PROGRESS/SPEC of the slice and mission, architecture.yml) and the untracked spec/archive/.
- Not done, by scope: `diff_topology`, tiers, stereo; no ruff on this host (slice 09).
