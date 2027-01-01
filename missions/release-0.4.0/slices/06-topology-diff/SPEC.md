---
id: OPR.0.4.0.6
slice: 06-topology-diff
mission: release-0.4.0
status: active
stage: wip
verified: "2027-01-01 against scaffold (hyper_scope slice create)"
created: "2027-01-01"
intent: "Build diff_topology, TopologyDiffResult and TIERS on slice 05's find_isomorphism, following mission R10's order and short-circuits, R15's identical-indexed test and R4's terminal-only rule at equal element order, returning permutation_map and the IndexPermutation property (R16), with an empty stereo hook for slice 07, proven on the handoff's acceptance fixtures, R6's methyl reinterpretation and decalin vs bicyclopentyl."
depends_on: [OPR.0.4.0.5]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: compiled
node_id: validators
parent: eta_chemkit
hacf_touches: [src/eta_chemkit/validators/topology_diff.py, src/eta_chemkit/validators/__init__.py, tests/test_topology_diff.py, tests/_validator_fixtures.py]
hacf_oracle: [[uv, run, pytest, tests/test_topology_diff.py, "-q"], [uv, run, python, "-I", tools/licence_gate.py]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Three-tier topology diff

## Intent

Build `diff_topology`, `TopologyDiffResult` and `TIERS` on slice 05's `find_isomorphism`. The diff follows mission R10's order and short-circuits, R15's identical-indexed test, and R4's rule: at equal element order only H and degree-1 atoms may move. It returns the old-to-new map as `permutation_map` and as an `IndexPermutation` (R16), and it exposes the stereo hook that slice 07 fills, with no stereo logic here. The handoff's acceptance fixtures, R6's methyl reinterpretation and the decalin/bicyclopentyl pair prove it.

## Covers

US8, US9, US10, US11, US14

## 1. The Confidence Mandate

**Score: 9/10.** Mission R4, R6, R8, R10, R15, R16 and §5.4 fix the contract field by field, and slice 05 supplies the search, the budget and the joint refinement. The point short of 10 is the 1,000-atom relabel: its < 1 s target (§8) is informational and known only by measurement through the lane. A miss is recorded and reported to the lead, not hidden.

## Mini-requirements

1. **Module** `src/eta_chemkit/validators/topology_diff.py`. `TIERS = ("IDENTICAL_INDEXED", "EQUIVALENT_RELABELED", "CHEMICALLY_CHANGED")`. `validators.__all__` gains `diff_topology`, `TopologyDiffResult` and `TIERS`.
2. **`TopologyDiffResult`** (FrozenModel), exactly §5.4's fields. Validators check these invariants:
   - `tier` is in `TIERS`, and `severity` is INFO, WARNING or ERROR for the three tiers in order.
   - `permutation_map` (`FrozenMap[int, int]`, old → new, full over `0..n-1`) is non-`None` only for `EQUIVALENT_RELABELED`.
   - `moved_atoms` is the sorted `i` with `π(i) != i`.
   - `broken_bonds` and `formed_bonds` are sorted `(i, j)` with `i < j`. `changed_orders` is sorted `(i, j, before, after)`.
   - `offending_atom_indices` is the sorted union of the atoms in those lists and in any stereo payload.
   - `issues` are sorted by `(code, indices)`.
   - `graph_compared` is False only after `COMPOSITION_CHANGED`.
   - Read-only property `permutation` returns `IndexPermutation.from_mapping(dict(permutation_map))`, or `None` (R16).
3. **Arguments** (R7 for the diff, R8): `before` and `after` must be `ChemicalAsset`, or `INVALID_VALIDATION_INPUT` is raised. The `bonds`/`rule`/`scale` checks are slice 02's, reused. `search_budget` must be an `int >= 1` and not a bool. `bonds="asset"` on either side with more than one atom and no bonds raises `INVALID_VALIDATION_INPUT`. Both graphs come from slice 02's graph helper with one source (never a supplied graph against an inferred one). `bond_source` is `"asset"` or the rule name. An `infer_bonds` failure raises its own `ChemKitError` here, because the diff is not a report.
4. **R10 order:**
   1. **Composition.** A different atom count or element multiset gives `COMPOSITION_CHANGED` (plus `CHARGE_STATE_CHANGED` if that differs too), `CHEMICALLY_CHANGED`/ERROR, every list empty, `graph_compared=False`, and the diff returns at once.
   2. **Charge state.** A different `charge` or `multiplicity` adds `CHARGE_STATE_CHANGED`, forces the tier to `CHEMICALLY_CHANGED`/ERROR, and the diff continues.
   3. **Graphs**, as in item 3.
   4. **R15.** Equal element sequences, equal edge sets and (under `"asset"`) equal orders by float `==`. With the charge state equal, this gives `IDENTICAL_INDEXED`/INFO, subject to step 5.
   5. **The pinned search** (item 5; stereo plays no part in it), then the stereo hook on the resulting `π`, the identity for `IDENTICAL_INDEXED` (item 6; mission R3 (a)-(d)).
   6. **No admissible `π`.** At equal element sequences, the index-level `broken_bonds` (`BOND_BROKEN`), `formed_bonds` (`BOND_FORMED`) and `changed_orders` (`BOND_ORDER_CHANGED`, `"asset"` only) are reported, one payload per code listing its atoms. At unequal element sequences with no isomorphism, the result is one `TOPOLOGY_CHANGED`, empty bond lists, and a message saying that no isomorphism exists under the chosen bond source.
   7. **Fragments.** `FRAGMENT_COUNT_CHANGED` (ERROR) is added whenever the connected-component counts differ.
5. **Search** (R4): at equal element sequences, `pinned` is every atom of `before` that is not H and has degree ≠ 1 in `before`'s graph. At unequal sequences nothing is pinned. `find_isomorphism(g_before, g_after, pinned=..., budget=search_budget)` is called with the default (always-true) `admissible`. A found `π` gives `EQUIVALENT_RELABELED`/WARNING with the full map, `moved_atoms`, one `ATOMS_RELABELED` WARNING payload (indices = `moved_atoms`) and the moiety note. `TOPOLOGY_SEARCH_LIMIT` propagates, and no tier is guessed (US11).
6. **Stereo hook** (for slice 07, mission R3 (a)-(d)): a private `_stereo_findings(before, after, g_after, pi, budget) -> tuple[tuple[int, ...], tuple[int, ...]]` returns `(inverted, unjudged)` for the tier's `π`. `budget` is the remaining step counter, so a σ search counts against `search_budget`. It is called once, after steps 4-5 fix `π`. A non-empty `inverted` turns the result into `CHEMICALLY_CHANGED`/ERROR with one `STEREO_INVERTED` per centre, and `permutation_map=None`. In this slice it returns `((), ())`, so `stereo_unjudged == ()` always and no `STEREO_INVERTED` is emitted.
7. **Moiety note.** At equal element order there is one clause per moved terminal atom pair or cycle, in §5.4's form (`"H 6 (on C 1) <-> H 9 (on C 2): equivalent sites"`), joined by `"; "` in ascending index order. For an engine reorder it is one sentence, `"atom order changed: <k> of <n> atoms moved"`. Otherwise it is `None`.
8. **Fixtures** (R16; project-chosen construction values in `tests/_validator_fixtures.py`, reusing `tests/_geometry_builders.py` builders where one exists, such as `_cyclopentane`):
   - the cyclopentane H swap (an H of C1 and an H of C2 trade carbons);
   - ethane's methyl exchange (an H of C1 and an H of C2 trade carbons) and a pure 120° methyl rotation (R6);
   - glycine neutral → zwitterion (O–H to N–H);
   - a lost fragment: same composition, C–O of methanol stretched to 3.0 Å;
   - a removed atom (`COMPOSITION_CHANGED`), a charge change, and a multiplicity-only change on an identical graph;
   - a semibullvalene-like degenerate Cope, with heavy atoms relabelled at equal element order and the graph isomorphic through a heavy-atom automorphism;
   - a whole-molecule engine reorder of glycine and of cyclopentane by slice 05's golden-ratio formula (asserting that the element sequences differ);
   - decalin vs bicyclopentyl at equal element order, and with one side reordered;
   - a `bonds="asset"` order change (1.0 → 2.0).
9. **Tests** (`tests/test_topology_diff.py`, new). Each fixture's tier, severity, codes and lists are asserted. For every `EQUIVALENT_RELABELED` result, applying `permutation_map` to `before`'s edge set gives exactly `after`'s, and at equal element order every moved atom is H or degree 1. `permutation` equals `IndexPermutation.from_mapping`, and reordering `after` with it restores `before`'s element sequence. Determinism: two calls give equal results, map included. A budget of 1 on C60 vs its reorder raises `TOPOLOGY_SEARCH_LIMIT`. Every argument raise and R8's raise for either side are covered, as are result immutability and pickle, and `TIERS`/`__all__`. The 1,000-atom n-alkane vs its formula reorder has its time and `tracemalloc` peak recorded (informational, < 1 s target).

## 3. Implementation Plan (Task List)

- [ ] Fixtures and failing tests (items 8-9) through the lane; record which fail.
- [ ] The result model and its invariants (items 1-2).
- [ ] Arguments and R10 steps 1-4 (items 3-4).
- [ ] The pinned search, the stereo hook and the moiety note (items 5-7), then R10 steps 6-7.
- [ ] The 1,000-atom relabel timing through the lane (record it; report a miss to the lead).
- [ ] The whole suite and the licence gate through the lane; ledger update (`validators`) via `hyper_ledger.py` and `hypergraph_updater.py --from-diff`; write the proof with `hyper_spec.py proof`.

**Operating notes.** Run every test and timing through the host heavy-job lane (`hacf-host.py job run`; the standing grant covers measured runs under 60 s and 300 MB). Write each proof item with `python3 .agents/scripts/hyper_spec.py proof`, never by hand: v0.3.1's close lint failed on hand-written proofs. Stage explicit paths only.

## 4. The Negative Space (Constraints)

- **DO NOT** implement any stereo logic (slice 07). The hook returns `((), ())`.
- **DO NOT** let a heavy atom move at equal element order (R4), or add a geometric rotor-relabel check (T-1 B is out of scope).
- **DO NOT** compare a supplied graph with an inferred one, or fall back to another rule.
- **DO NOT** return a tier after `TOPOLOGY_SEARCH_LIMIT`, or raise the default budget.
- **DO NOT** change `_isomorphism.py`'s contract. A needed change is a note to the lead.
- **DO NOT** import RDKit or networkx, read Eta-TSOpt or Eta-RxnCat, run anything outside the lane, or push.

## Proof contract

- [ ] The new tests fail before the module exists (recorded); then `uv run pytest tests/test_topology_diff.py -q`, the whole suite and the licence gate exit 0 through the lane.
- [ ] US8: an unchanged structure and ethane's pure methyl rotation are `IDENTICAL_INDEXED`/INFO with `permutation_map is None`.
- [ ] US9: the cyclopentane swap and ethane's methyl exchange are `EQUIVALENT_RELABELED`/WARNING. The map carries `before`'s edges onto `after`'s, only H moves, there is one `ATOMS_RELABELED` and a moiety note, and `permutation` is an `IndexPermutation`. Engine reorders are `EQUIVALENT_RELABELED` with heavy atoms moved.
- [ ] US10: glycine's transfer is `CHEMICALLY_CHANGED` with O–H broken, N–H formed and both pairs' atoms offending. The semibullvalene-like Cope is `CHEMICALLY_CHANGED` with index-level bonds. The lost fragment adds `FRAGMENT_COUNT_CHANGED`. Composition returns at once with `graph_compared=False`. The charge and multiplicity changes carry `CHARGE_STATE_CHANGED`. Decalin vs bicyclopentyl is `CHEMICALLY_CHANGED` at equal order (bond lists) and `TOPOLOGY_CHANGED` when reordered.
- [ ] US11: repeated calls are equal, and budget 1 raises `TOPOLOGY_SEARCH_LIMIT`. US14: `bond_source` is named, R8 raises for either side, and the `"asset"` order change is in `changed_orders`.
- [ ] `stereo_unjudged == ()` on every fixture. The 1,000-atom relabel time and peak are recorded against the < 1 s target.

## Source material

- `missions/release-0.4.0/SPEC.md` §5.1 R4, R6, R8, R10, R15, R16 (and R3 for the hook); §5.4; §5.6; US8-US11, US14.
- `docs/handoff/v0.4.0.md` (`topology_diff.py` and the acceptance criteria).
- `src/eta_chemkit/validators/_isomorphism.py` (`find_isomorphism`, slice 05), `src/eta_chemkit/validators/preflight.py` (slice 02's graph helper), `src/eta_chemkit/core/permutations.py` (`IndexPermutation.from_mapping`), `src/eta_chemkit/geom/_graph.py` (`_component`), `tests/_geometry_builders.py`.

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- OPR.0.4.0.5 (`find_isomorphism`, the budget and the relabelling formula; slices 01-02's codes, package and graph helper come with it).
