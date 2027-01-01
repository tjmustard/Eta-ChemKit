---
id: OPR.0.4.0.5
slice: 05-graph-engine
mission: release-0.4.0
status: active
stage: wip
verified: "2027-01-01 against scaffold (hyper_scope slice create)"
created: "2027-01-01"
intent: "Build the private _isomorphism.py engine from McKay and Piperno 2014 alone (refinement after every individualisation, twin reduction, orbit pruning, a joint identity-first budgeted search with an admissibility predicate) and graph_key on it with R9's serialisation, gated on neopentane, C20, the 1,000-atom alkane, C60 and decalin vs bicyclopentyl in the default budget."
depends_on: [OPR.0.4.0.2]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: compiled
node_id: validators
parent: eta_chemkit
hacf_touches: [src/eta_chemkit/validators/_isomorphism.py, src/eta_chemkit/validators/graph_key.py, src/eta_chemkit/validators/__init__.py, tests/test_graph_key.py, tests/test_isomorphism.py, tests/_validator_fixtures.py]
hacf_oracle: [[uv, run, pytest, tests/test_graph_key.py, tests/test_isomorphism.py, "-q"], [uv, run, python, "-I", tools/licence_gate.py]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Graph engine and graph_key

## Intent

Build the private `_isomorphism.py` engine from McKay & Piperno 2014 alone, and `graph_key` on it with mission R9's serialisation and `with_state`. The engine uses equitable refinement after every individualisation, twin reduction and automorphism orbit pruning, and it provides a joint, identity-first, budgeted isomorphism search with an admissibility predicate. The proof gates it on neopentane, a C20 alkane, the 1,000-atom alkane and C60, and on decalin vs bicyclopentyl, in the default budget (mission R1).

## Covers

US11, US12

## 1. The Confidence Mandate

**Score: 9/10.** R1 fixes the algorithm's parts, the step definition, the budget and the gates, and R9 fixes the key string. The point short of 10 is the gates themselves. Whether twin reduction plus orbit pruning keeps the 1,000-atom alkane and C60 inside 10⁶ steps and the lane's 60 s is known only by running them. R1's stop rule makes a failure a replan, not a widened budget.

## Mini-requirements

1. **Licence and source.** Confirm the DOI of McKay B. D., Piperno A., *J. Symb. Comput.* 60 (2014) 94-112 from its landing page or Crossref header, and record it in the proof. Read the paper only, never an implementation (nauty, Traces, bliss, saucy, networkx, RDKit, or a page reproducing them). The module docstring cites the paper and says "no code read".
2. **Engine** (`src/eta_chemkit/validators/_isomorphism.py`), per R1:
   - Input: n, Z per atom, edges with float orders, and optional pinned atoms.
   - Initial colour: `(Z, sorted incident orders)`.
   - Equitable refinement, counting neighbours per cell with the order in the key, run after every individualisation.
   - Twin classes: same cell, same open or closed neighbourhood, same incident orders. The search branches on one representative per class.
   - Target cell: the first smallest non-singleton cell.
   - The step counter is shared and checked before each individualisation. Exhaustion raises `ChemKitError(TOPOLOGY_SEARCH_LIMIT)` with `measured_value` set to the steps used.
3. **Canonical labelling**: the leaf with the lexicographically smallest R9 serialisation, with automorphism pruning (stored automorphisms, one branch per orbit of the path stabiliser) and twins ordered by R1's fixed rule.
4. **Isomorphism search** (for slice 06): `find_isomorphism(g1, g2, *, pinned, admissible, budget)` runs joint refinement, returns `None` at once on a histogram mismatch, and is identity-first. It returns the first complete, consistent map with `admissible(map)` true, or `None` when the space is exhausted. `pinned` atoms must map to themselves (R4). The default `admissible` is always true.
5. **`graph_key`** (`src/eta_chemkit/validators/graph_key.py`), per §5.4 and R9: argument checks raise `INVALID_VALIDATION_INPUT` (a non-asset; `bonds`, `rule` or `scale` faults; `search_budget` not an int `>= 1` or a bool; `with_state` not a bool). R8 applies. The graph comes from slice 02's helper. The key is `"ck1:" + sha256(s)` with R9's exact `s`. `validators.__all__` gains `graph_key`.
6. **Relabelling formula** (no RNG): permutation `k` of n atoms sorts the indices by `frac((i + 1) * 0.6180339887498949 * (k + 1))`, with ties broken by index. It lives in `tests/_validator_fixtures.py`.
7. **Tests** (`tests/test_graph_key.py`, `tests/test_isomorphism.py`, new):
   - 100 formula relabellings of each fixture (the slice 02-03 fixtures plus cyclopentane, ethane, glycine, neopentane and C60) give one key per molecule.
   - Each single-edge edit changes the key.
   - Charge or multiplicity changes the key with `with_state=True` and not with `False`.
   - The `bonds="asset"` orders 1.0 and 2.0 give different keys.
   - Decalin and bicyclopentyl give different keys, and `find_isomorphism` returns `None` for them.
   - Found maps are validated (the edge sets are equal after mapping).
   - `pinned` is respected, `admissible` is respected, and a budget of 1 on C60 raises `TOPOLOGY_SEARCH_LIMIT`.
   - A pinned-key test: the literal `ck1:` key of ethane, benzene, neopentane and glycine, recorded once the implementation is settled and changed only with a prefix bump.
8. **Gates** (R1; each through the lane, under 60 s and 300 MB): `graph_key` on neopentane, the C20 n-alkane, the 1,000-atom n-alkane (C333H668) and C60 returns within the default budget. Record steps used, wall time and `tracemalloc` peak for each. Also record `find_isomorphism` time on a 1,000-atom relabel (informational; slice 06's < 1 s target).

## 3. Implementation Plan (Task List)

- [ ] Read the paper (item 1); record the DOI and the algorithm sections used.
- [ ] Fixtures, the relabelling formula and the failing tests (items 6-7) through the lane; record which fail.
- [ ] Refinement and twins, then the search with its budget, then canonical labelling with orbit pruning (items 2-4).
- [ ] `graph_key` (item 5), then pin the literal keys.
- [ ] Gates (item 8) through the lane. If a gate fails, stop and report to the lead (R1's stop rule).
- [ ] The whole suite and the licence gate through the lane; ledger update (`validators`) and `hypergraph_updater.py --from-diff`; write the proof with `hyper_spec.py proof`.

**Operating notes.** Run every test and gate through the host heavy-job lane (`hacf-host.py job run`; the standing grant covers measured runs under 60 s and 300 MB). Write each proof item with `python3 .agents/scripts/hyper_spec.py proof`, never by hand: v0.3.1's close lint failed on hand-written proofs. Stage explicit paths only.

## 4. The Negative Space (Constraints)

- **DO NOT** read any graph-isomorphism or canonicalisation implementation, or any page reproducing one. Work from the paper only (R1).
- **DO NOT** import networkx, RDKit or any new dependency.
- **DO NOT** raise the default budget, skip a gate, or mark a gate informational to pass (R1's stop rule).
- **DO NOT** implement `diff_topology` or tiers (slice 06), or stereo (slice 07).
- **DO NOT** run anything outside the lane, or push.

## Proof contract

- [ ] The new tests fail before the engine exists (recorded); then `uv run pytest tests/test_graph_key.py tests/test_isomorphism.py -q`, the whole suite and the licence gate exit 0 through the lane.
- [ ] The R1 gates pass: neopentane, C20, the 1,000-atom alkane and C60 each return a key within the default budget, under 60 s and 300 MB, with steps, time and peak recorded.
- [ ] Decalin and bicyclopentyl give different keys, and `find_isomorphism` returns `None` for them. 100 relabellings give one key per fixture, and every single-edge edit changes it.
- [ ] R9's string is asserted (the state part, order formatting with `.6g`, the `ck1:` prefix), and the pinned literal keys pass.
- [ ] The paper's DOI and the "no implementation read" statement are recorded.

## Source material

- `missions/release-0.4.0/SPEC.md` §5.1 R1, R4, R8, R9; §5.4; US11, US12.
- McKay B. D., Piperno A., "Practical graph isomorphism, II", *J. Symb. Comput.* 60 (2014) 94-112 (the paper only).
- `src/eta_chemkit/geom/_graph.py` (`stereocentres`' refinement style), `src/eta_chemkit/validators/preflight.py` (slice 02's graph helper).

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- OPR.0.4.0.2 (the shared graph helper with R8; slice 01's codes and package come with it).
