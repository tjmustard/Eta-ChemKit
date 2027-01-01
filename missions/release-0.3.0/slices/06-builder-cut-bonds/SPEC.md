---
id: OPR.0.3.0.6
slice: 06-builder-cut-bonds
mission: release-0.3.0
status: active
stage: wip
verified: "2026-12-31 against scaffold (hyper_scope slice create)"
created: "2026-12-31"
intent: "Make build_focused_zmatrix and build_double_ended_zmatrix report as cut_bonds exactly the graph bonds that no Z-matrix row holds, and never leave a protected bond open, by building the spanning forest on G plus the pairs the root rows already hold (mission R21)."
depends_on: [OPR.0.3.0.4, OPR.0.3.0.5]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: ring_scan
parent: geom
hacf_touches: [src/eta_chemkit/geom/ring_scan.py, src/eta_chemkit/geom/_graph.py, tests/test_zmatrix_ring_scan.py, tests/test_geom_graph.py, CHANGELOG.md]
hacf_oracle: [[uv, run, pytest, tests/test_zmatrix_ring_scan.py, tests/test_geom_graph.py, "-q"]]
lore_refs: [ADR-0013, ADR-0018]
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Builders report exactly the bonds no row holds (cut_bonds conforms to R2)

## Intent

Make `build_focused_zmatrix` and `build_double_ended_zmatrix` report as `cut_bonds` exactly the graph bonds that no Z-matrix row holds, and never leave a protected bond open, by building the spanning forest on G plus the pairs the root rows already hold (mission R21, amending R2 and R8).

## Covers

US4, US5, US6

## 1. The Confidence Mandate

**Score: 9/10.** The defect is worked through by hand twice (audit findings H1 and M1, report kept outside the repository and named in mission R21) and the fix is one rule in one function plus one argument in one builder. The new pins below are computed by hand from R12's key: every candidate in them touches a target atom at tier 0 and hop 0, so the `(i, j)` tie-break decides. The point short of 10: which existing double-ended pins move is known only by running the suite, so item 6 says what to do when one does.

## Mini-requirements

Terms. A row **holds** the pair `(atom_idx, bond_ref)` (both mapped back to original numbering). The **chain pairs** of a root tuple `r` are `(r[m-1], r[m])` for `m >= 1`, each sorted, which is what `_graph._adjacent_pairs(r)` returns. The **unheld set** of a builder result is the edges of `G` (R17's graph, protected bonds included) minus the pairs its rows hold.

0. **Failing tests first.** Before touching `src/`, add the tests of items 0a-0e, run them through the host lane on the unchanged code and record in the proof which fail and how (0a, 0b and 0d must fail; 0c and 0e may pass). Add a test helper `_unheld(res, graph)` in `tests/test_zmatrix_ring_scan.py` that returns the unheld set as sorted `(i, j)` tuples.
   - **0a (H1).** `cyclohexane`, `bonds=fx.bonds`, `protected_bonds=[(4, 5)]`: `build_double_ended_zmatrix(asset, (0, 1, 2, 3))` gives `cut_bonds == ((0, 5),)` (as `(i, j)` tuples), equal to `_unheld`, and some row holds `(4, 5)`. `build_focused_zmatrix(asset, (0, 1, 2, 3))` on the same input gives the same.
   - **0b (M1).** `cyclohexane`, `bonds=fx.bonds`, `build_focused_zmatrix(asset, (0, 2, 4))`: `cut_bonds == ((0, 1), (0, 5), (2, 3))`, equal to `_unheld`; the round trip after `kabsch_align` is within `1e-6` Å.
   - **0c (non-bonded centre).** `cyclohexane`, `build_double_ended_zmatrix(asset, (0, 2, 3, 5))` (chain pairs `(0, 2)` and `(3, 5)` are not bonds): `cut_bonds == _unheld`, `len(cut_bonds) == 3` (the cycle count of G plus the two virtual pairs), round trip within `1e-6` Å.
   - **0d (a protected bond the chain would leave open).** Three carbons, bonds `(0, 1), (1, 2)`, both protected, bent at atom 1: `build_focused_zmatrix(asset, (0, 2), ...)` raises `NO_CUTTABLE_BOND`, and the `suggested_fix` names `(0, 1), (1, 2)` as protected and `(0, 2)` among the excluded pairs, in `forest_cut`'s existing wording.
   - **0e (the property over the ring fixtures).** For every ring fixture of `tests/_geometry_builders.py` (as `RING_FIXTURES` in `tests/test_geom_graph.py`), with roots = the first four ring atoms, for both builders, with each ring bond protected in turn, and on `ts_like_diels_alder` with its own protected set: either the builder raises `NO_CUTTABLE_BOND`, or `cut_bonds == _unheld(res, graph)` and every protected bond is held. Assert that at least one case per fixture succeeds. A fixture whose first four ring atoms make the double-ended builder raise `DEGENERATE_GEOMETRY` is skipped for that builder only, and the proof names it. On the unprotected input of each fixture, also assert the round trip within `1e-6` Å.
   - **0f (graph level).** In `tests/test_geom_graph.py`: `g.forest_cut(cyclohexane graph, (0, 2, 4)) == (((0, 1), 0), ((0, 5), 0), ((2, 3), 0))` (cutting order), and `forest_cut` with bonded consecutive roots is unchanged (the existing pins of `test_forest_cut_pinned_results` and `test_forest_cut_roots_exclusion_names_adjacent_roots` stand as they are).
1. **`_graph.forest_cut(graph, roots)`** (mission R21): the working set starts as `graph.edges` plus every chain pair of `roots` that is not an edge of `graph` (a virtual edge). The loop is otherwise unchanged: while the working set has a non-bridge edge, the candidates are those not protected and not a chain pair; the best by the ranking key (targets = the roots, distances measured in `graph` alone, virtual edges ignored) is cut; none raises `NO_CUTTABLE_BOND` with the existing message and `suggested_fix` wording, its excluded list holding the chain pairs on the cycle, virtual ones included. A virtual edge is never cut and never returned. Iterative only. The docstring states the rule and why (the root rows already hold the chain pairs).
2. **Double-ended roots** (mission R21, correcting slice 04 item 3): `build_double_ended_zmatrix` calls `forest_cut(graph, (i, j, k, l))`, whose chain pairs `(i, j)`, `(j, k)`, `(k, l)` are exactly the pairs its root rows hold. `(j, k, i, l)` stays the row order and the fill order (`place.fill`). Row values, the permutation, `kind` and `focus` are unchanged.
3. **Focused builder**: keeps `forest_cut(graph, focus)`; with item 1 its non-bonded focus pairs are virtual edges. Nothing else changes.
4. **`cut_bonds` from the rows**: both builders set `ScanZMatrix.cut_bonds` to the unheld set (original numbering, `Bond`s sorted by `(i, j)`), computed from the placed rows and `G`. By items 1-2 it equals the forest cuts; a test asserts that equality on every case of 0e (`{(b.i, b.j) for b in res.cut_bonds} == {e for e, _ in forest_cut(graph, roots)}`, roots as in items 2-3).
5. **Docstrings**: `ring_scan`'s module docstring, `ScanZMatrix`, both builders and `forest_cut` say that a builder's `cut_bonds` are the bonds of `G` that no row holds, that non-bonded focus or centre atoms count as joined (so they can open more bonds than `G`'s cycles), and that no protected bond is ever among them. The scans' meaning of `cut_bonds` (R3, R19) is unchanged.
6. **Pins that move.** A double-ended builder pin, or a focused pin whose focus holds a non-bonded consecutive pair, may move: update it to the new value only after checking that the new value equals the unheld set, and list every such test with its old and new value in the proof. If any other existing pin or test changes (`select_ring_cut_bond`, `scan_sides`, any scan, `forest_cut` with bonded roots, any round trip), stop and report it to the lead instead of re-pinning.
7. **CHANGELOG** (`[0.3.0]`, still unreleased): in the `eta_chemkit.geom.ring_scan` bullet under "Added", replace "build Z-matrices that open the fewest ring bonds" with wording that says the builders' `cut_bonds` list every ring bond no row holds, never a protected bond, and that non-bonded focus or centre atoms count as joined. Add no "Fixed" entry: the defect never shipped. No other CHANGELOG or README change.
8. **Ledger**: if the `graph` or `ring_scan` node description states the old forest rule, update it through `hyper_ledger.py`; run `hypergraph_updater.py` on the changed files.

## 3. Implementation Plan (Task List)

- [x] Write tests 0a-0f; run them through the host lane on the unchanged code; record the failures in the proof.
- [x] Amend `_graph.forest_cut` (item 1) and its docstring.
- [x] Pass `(i, j, k, l)` to `forest_cut` in `build_double_ended_zmatrix` (item 2).
- [x] Compute `cut_bonds` from the rows in both builders (item 4); add the equality test.
- [x] Update the docstrings (item 5) and the CHANGELOG bullet (item 7).
- [x] Run the oracle, then the whole suite, through the host lane; handle moved pins per item 6.
- [x] Ledger check and `hypergraph_updater.py` (item 8); write the proof.

## 4. The Negative Space (Constraints)

- **DO NOT** change `scan_sides`, `select_ring_cut_bond`, the ranking key, the scans or any `ScanFrame` field.
- **DO NOT** put a protected bond in any `cut_bonds`, or leave one unheld by the rows.
- **DO NOT** change any slice 01-05 file under `missions/`, or anything a closed slice's proof pins.
- **DO NOT** fix any other finding of the audit report (M2-M10, L1-L6); they are follow-ups in mission NOTES.
- **DO NOT** change README.md, `pyproject.toml`, `uv.lock` or `__version__`, edit `docs/handoff/`, write `tests/fixtures/` or `tests/candidate_outputs/`, or push.
- **DO NOT** use recursion in graph code.
- **DO NOT** run tests outside the host heavy-job lane.

## Proof contract

- [x] Tests 0a, 0b and 0d fail on the unchanged code through the host lane (job name and the failing assertions recorded).
- [x] After the fix, `uv run pytest tests/test_zmatrix_ring_scan.py tests/test_geom_graph.py -q` and `uv run pytest -q` exit 0 through the host lane; counts recorded.
- [x] The H1 case gives `((0, 5),)` with `(4, 5)` held; the M1 case gives `((0, 1), (0, 5), (2, 3))`; `forest_cut` on cyclohexane with roots `(0, 2, 4)` gives the pinned cutting order.
- [x] Over every ring fixture, both builders, each ring bond protected in turn and the TS-like fixture: `cut_bonds` equals the unheld set and the forest cuts, no protected bond is unheld, and the number of successful cases per fixture is recorded.
- [x] Every moved pin is listed with its old and new value; no pin outside item 6 moved.
- [x] The CHANGELOG `[0.3.0]` `ring_scan` bullet states the builders' `cut_bonds` rule; `git diff` shows no other CHANGELOG or README change.

## Source material

- `missions/release-0.3.0/SPEC.md` §5.1 R2, R8, R12, R17 and R21; US4-US6; §6 ("do not hide a ring opening").
- `slices/04-ring-scan/SPEC.md` item 3 (the roots it prescribed; context only, the slice is closed).
- `src/eta_chemkit/geom/_graph.py` (`forest_cut`, `_adjacent_pairs`), `src/eta_chemkit/geom/ring_scan.py` (both builders, `_Placement.fill`, `_finish_builder`).
- `tests/test_zmatrix_ring_scan.py` (the builder tests near `test_builders_never_cut_a_protected_bond_in_turn_and_on_the_ts`), `tests/test_geom_graph.py` (the `forest_cut` section).

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- OPR.0.3.0.4 (the builders and `forest_cut` as shipped); OPR.0.3.0.5 (the release state this slice amends).
