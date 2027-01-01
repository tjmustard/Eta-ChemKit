---
id: OPR.0.4.0.7
slice: 07-stereo
mission: release-0.4.0
status: active
stage: wip
verified: "2027-01-01 against scaffold (hyper_scope slice create)"
created: "2027-01-01"
intent: "Fill slice 06's stereo hook with mission R3 exactly (normalised signed volume of unit vectors, the 0.2 threshold in both structures, comparison under the tier's permutation judged up to an unpinned automorphism of after's graph so meso/C2 relabels never come out CHEMICALLY_CHANGED, STEREO_INVERTED payloads and stereo_unjudged), droppable by the lead."
depends_on: [OPR.0.4.0.6]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: validators
parent: eta_chemkit
hacf_touches: [src/eta_chemkit/validators/topology_diff.py, tests/test_topology_stereo.py, tests/_validator_fixtures.py]
hacf_oracle: [[uv, run, pytest, tests/test_topology_stereo.py, tests/test_topology_diff.py, "-q"], [uv, run, python, "-I", tools/licence_gate.py]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Stereo inversion in the topology diff (droppable)

## Intent

Fill slice 06's stereo hook with mission R3, exactly as written. The judged centres are `stereocentres()` of `before`'s graph. Each centre's normalised signed volume is computed from unit vectors in both structures and compared under the tier's `π`, with the 0.2 threshold applied on both sides. Stereo is judged up to an unpinned automorphism `σ` of `after`'s graph (mission R3 (a)-(d)), so a meso/C2 relabel is never `CHEMICALLY_CHANGED`. A real inversion gives `STEREO_INVERTED` payloads and `CHEMICALLY_CHANGED`, and near-planar centres are listed in `stereo_unjudged`. The slice is droppable: the lead may drop it, and the release proceeds without it.

## Covers

US13

## 1. The Confidence Mandate

**Score: 9/10.** R3 fixes the volume formula, the threshold, the neighbour order, the σ search and the payloads, and slice 06 provides the hook and fixes `π`. The resolver settled the R3/R4 collision at compile time: R4's pinning decides the tier's `π` only, and stereo is judged up to an unpinned automorphism. The point short of 10 is the σ search's cost on highly symmetric graphs. It shares `search_budget`, and the 1,000-atom relabel timing is re-recorded with stereo on.

## Mini-requirements

1. **Judged centres** (R3): `stereocentres(BondGraph, Z)` on `before`'s graph from the call's bond source, built with no protected edges. Metals are already excluded there. For centre `c` with sorted neighbours `n1<n2<n3<n4` in `before`:
   - `V_before = det[u1, u2, u3]`, where `u_k` is the unit vector from `c` to `n_k` in `before`.
   - `V_after(π) = det[u'1, u'2, u'3]`, where `u'_k` is the unit vector from `π(c)` to `π(n_k)` in `after`.
   - `c` is judged only if `|V_before| >= 0.2` and `|V_after(π)| >= 0.2`. Otherwise it goes to `stereo_unjudged` (sorted `before` indices).
   - `π` inverts `c` when the two signs differ.
   - The module constant is `_STEREO_MIN_VOLUME = 0.2`.
2. **Hook body** (R3 (b)): `_stereo_findings(before, after, g_after, pi, budget)` computes the judged and unjudged centres under `π`. When `π` inverts none, it returns `((), unjudged)`. Otherwise it calls `find_isomorphism(g_after, g_after, pinned=(), admissible=<σ∘π inverts none of the centres judged under π>, budget=budget)`, with the identity tried first. If a `σ` is found it returns `((), unjudged)`; if none exists it returns `(centres π inverts, unjudged)`. `TOPOLOGY_SEARCH_LIMIT` propagates.
3. **Outcome** (R3 (c)-(d), slice 06 item 6): no inversion up to symmetry keeps `π`'s tier and map (the identity stays `IDENTICAL_INDEXED`). An inversion gives `CHEMICALLY_CHANGED`/ERROR, one `STEREO_INVERTED` ERROR payload per inverted centre, those centres in `offending_atom_indices`, and `permutation_map=None`. `stereo_unjudged` is the one computed under `π`.
4. **Fixtures** (R16, project-chosen idealised tetrahedra in `tests/_validator_fixtures.py`):
   - (R)- and (S)-CHFClBr, with (S) built by reflecting (R) through a plane;
   - a meso 1,2-dichloro-1,2-difluoroethane-like construction;
   - a chiral molecule under slice 05's formula reorder;
   - a flattened centre with `|V| < 0.2`.
5. **Tests** (`tests/test_topology_stereo.py`, new):
   - The enantiomer pair is `CHEMICALLY_CHANGED` with one `STEREO_INVERTED` on C.
   - The meso construction relabelled through its mirror automorphism alone, at equal element order, is `IDENTICAL_INDEXED` with no stereo finding (R3 (c)); composed with an element-order-changing reorder, it is `EQUIVALENT_RELABELED`.
   - A pure reorder of the chiral molecule keeps `EQUIVALENT_RELABELED`, and an unchanged chiral molecule stays `IDENTICAL_INDEXED`.
   - The flattened centre is in `stereo_unjudged` and is not inverted.
   - `V` of an ideal tetrahedron is about 0.77.
   - Every slice 06 test still passes.
6. **Timing**: re-record slice 06's 1,000-atom relabel with stereo on (informational, < 1 s target), plus C60 through `diff_topology` with an identity relabel (the σ search on a symmetric graph), each under the lane limits.
7. **If dropped** (R3): the hook stays `((), ())`, `stereo_unjudged == ()`, no `STEREO_INVERTED` is emitted, and slice 09's README says inversion is not detected. `STEREO_INVERTED` stays registered (slice 01).

## 3. Implementation Plan (Task List)

- [x] Fixtures and failing tests (items 4-5) through the lane; record which fail.
- [x] The volume, the threshold and the hook body (items 1-2).
- [x] The search continuation and the payloads (item 3).
- [x] The whole suite (slice 06's tests unchanged) and the licence gate through the lane; ledger update (`validators`) via `hyper_ledger.py` and `hypergraph_updater.py --from-diff`; write the proof with `hyper_spec.py proof`.

**Operating notes.** Run every test and timing through the host heavy-job lane (`hacf-host.py job run`; the standing grant covers measured runs under 60 s and 300 MB). Write each proof item with `python3 .agents/scripts/hyper_spec.py proof`, never by hand: v0.3.1's close lint failed on hand-written proofs. Stage explicit paths only.

## 4. The Negative Space (Constraints)

- **DO NOT** add E/Z, CIP labels, pseudo-asymmetry, axial or planar chirality, or 3-coordinate N/P/S centres (§3 out of scope).
- **DO NOT** let stereo influence the tier's `π` search, or pin atoms in the σ search (R3 (a)-(b)).
- **DO NOT** change the 0.2 threshold, the neighbour order or `stereocentres()` in `geom/_graph.py`.
- **DO NOT** change slice 06's result fields or its non-stereo outcomes.
- **DO NOT** run anything outside the lane, or push.

## Proof contract

- [ ] The new tests fail on the slice 06 code (recorded); then `uv run pytest tests/test_topology_stereo.py tests/test_topology_diff.py -q`, the whole suite and the licence gate exit 0 through the lane.
- [ ] US13: (R) vs (S)-CHFClBr is `CHEMICALLY_CHANGED` with `STEREO_INVERTED` on the centre. The meso construction under its mirror relabel is `IDENTICAL_INDEXED` at equal order and `EQUIVALENT_RELABELED` with a reorder, never `CHEMICALLY_CHANGED`. The flattened centre is in `stereo_unjudged`. A pure reorder of a chiral molecule keeps its tier.
- [ ] Item 6's timings (the 1,000-atom relabel and C60) are recorded under the lane limits.

## Source material

- `missions/release-0.4.0/SPEC.md` §5.1 R3, R4, R10 (step 5), R16; §5.4 (`stereo_unjudged`); US13; §3 out of scope.
- `src/eta_chemkit/geom/_graph.py` (`stereocentres`, `BondGraph`), `src/eta_chemkit/validators/topology_diff.py` (slice 06's hook).

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- OPR.0.4.0.6 (the diff and its stereo hook).
