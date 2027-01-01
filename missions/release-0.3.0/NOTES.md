---
mission: OPR.0.3.0
name: release-0.3.0
created: "2026-12-30"
---

# Notes - release-0.3.0

Context and observations that help the mission but do not change its `SPEC.md` contract or its
`PROGRESS.md` acceptance checklist belong here. `hyper_lore.py note --mission <dir>` appends them.

## Notes

- 2026-12-30 - mission scaffolded.
- 2026-12-31 [field-note] (agent:hyper-execute, slice OPR.0.3.0.1) Host lane starved chemkit jobs (exit 75 x5 over ~7h behind tier-0 rxncat); the suite ran on the 6th submit (chemkit-01-full6). A retry-on-75 loop around hacf-host.py job run is safe: it only resubmits. anchors: none
- 2026-12-31 [field-note] (agent:hyper-execute, slice OPR.0.3.0.2) infer_bonds joins two carbons within 1.824 A, so a fifth atom bonded to the middle of a linear chain at a tetrahedral angle sits 1.77 A from the far neighbour and is read as bonded; the near_linear fixtures attach it to the chain end instead. anchors: none
- 2026-12-31 [field-note] (agent:hyper-execute, slice OPR.0.3.0.2) kabsch_align flags a fully collinear pair set degenerate but still returns the minimum rmsd and max_deviation over proper rotations when every atom is paired, so the round trip on acetylene, co2 and the linear fixtures can be judged from those two numbers. anchors: none
- 2026-12-31 [field-note] (agent:hyper-execute, slice OPR.0.3.0.3) The R3 loop is greedy: a dihedral whose pivot lies in decalin ring B cuts the fusion bond (0,5) first (the only bond touching no scan atom), then also opens ring A at (2,3), so 2 cuts where 1 would do; the minimality pass only drops redundant cuts. select_ring_cut_bond with a pivot returns the loop's first cut, which for fused rings may not separate the pivot atoms alone (fused 0-5 example pinned in tests). Slice 04 should know both. anchors: none
- 2026-12-31 [lead] (agent:orch-lead, slice OPR.0.3.0.3) Builder self-reported about six direct pytest runs outside the host lane while iterating (each under 1 s). All cited results came from lane jobs chemkit-03-targeted1/full1 (heavy-job.log 06:20:53Z, 06:20:57Z, exit 0). The same breach happened in release-0.2.0 slice 03; builder briefs now state the lane command up front. anchors: none
- 2026-12-31 [lead] (agent:orch-lead, slice OPR.0.3.0.4) Audit 04 found that the R19 fewest-cut path is about 500x slower on one 5000-atom ring block (ring_polygon(5000): scan_sides 10.3 s, select_ring_cut_bond 10.1 s; slice 03 had 0.018 s and 0.052 s). It is likely quadratic in the size of a single ring block. Lead ruling: not a v0.3.0 blocker. Real ring blocks are small, chain(5000) is unchanged, and R10 sets no time budget. The scribe states it as a known limitation in the docs and CHANGELOG. A faster cut search is a candidate for a later release. anchors: none
- 2026-12-31 [field-note] (agent:hyper-execute, slice OPR.0.3.0.5) The generator drops pyscf_sn2_ts because eta-tsopt SOURCES.yml has no entry covering tests/fixtures/pyscf_sn2/ts.xyz (tests/data/** only); protected_bonds is null for every kept candidate because naming them needs a sibling record outside the four-path allow-list. anchors: none
- 2026-12-31 [lead] (agent:orch-lead, slice unknown) Replan 1 (e85dc6a, before slice 04): R19 fewest-cut selector after audit 03 found extra cuts on fused rings; R20 unjittered large-n ring after audit 02 found a near-collinear bend. Mission-close lint needs the bare '- replans: <int>' line, so the reason lives here. anchors: none
- 2026-12-31 [resolve] (agent:hyper-resolve, slice OPR.0.3.0.6) Replan 2 (after slice 05, before the v0.3.0 push): R21 and slice 06 after the report-only audit of the shipped code (findings H1, M1). The double-ended builder passed (j,k,i,l) to forest_cut against R2, and non-bonded focus atoms left unreported openings, so a builder's cut_bonds could name a bond the rows hold and hide a protected one left open. Mission close now owes a second STORY for this replan (stories must reach replans: 2). anchors: none
- 2026-12-31 [resolve] (agent:hyper-resolve, slice OPR.0.3.0.6) Follow-ups from the same audit, out of scope for v0.3.0 and left for the next feature: M2 top-level covalent_radius export against the 0.2.0 spec (with L5, the README name list); M3 ChemKitError accepts a non-ErrorPayload positional; M4 licence gate main() exit codes and the --wheel pathspec check untested; M5 licence gate passes a package when any one classifier is allowed (needs TJ's OR/AND call); M6 Kabsch reflection-degenerate clause untested; M7 the scrambled 18-ring numbering test checks too little; M9 no test of __version__ against importlib.metadata; M10 the root SPEC.md is the unfilled template; L1 a test accepts either exception type; L2 two INVALID_ELEMENT_DATA faults name no line; L3 mixed bool/number lists pass the input checks; L4 zmatrix docstring swaps R4 and R15; L6 exact equality of two independently computed deviations (BLAS-dependent). M8 (builders' protected-bond test only on cyclohexane) is covered by slice 06 item 0e. anchors: none
- 2027-01-01 [lead] (agent:orch-lead, slice 06-builder-cut-bonds) Lead ruling 01-01 (row qitem-20270101011953-e1f05f27): the pre-existing pin test_forest_cut_pinned_results for dimethylbutane_22 with roots (0,1,2,3) moves from () to (((0, 3), 0), ((1, 3), 0)). Its roots are non-bonded chain pairs, a case item 0f's 'bonded consecutive roots' wording did not cover; the new value is R21 applied (root rows hold (0,1),(1,2),(2,3), so the graph's unheld bonds are exactly (0,3),(1,3)), checked by hand by builder and lead. Item 6's movers list is widened by this one pin only; any other moving pin is still a halt. anchors: none
- 2027-01-01 [follow-up] (agent:scribe, slice OPR.0.3.0.6) slice 06 audit finding: test 0e gives ts_like_diels_alder only its own protected set; add the unprotected round-trip case for it literally (holds today per the audit's extra check). anchors: none
- 2027-01-01 [resolve] (agent:hyper-resolve, slice OPR.0.3.1) Follow-ups M2 and L5 (top-level covalent_radius kept as public API; README name list), L2 (element-data faults name their line), M9 (__version__ vs importlib.metadata) and the lore anchor refresh are folded into mission release-0.3.1 (R10, R16; slices 02 and 05). The rest (M3-M8, M10, L1, L3, L4, L6, test 0e's unprotected case) stay here. anchors: none

## Lore capture

- replans: 2
- stories: STORY-0001, STORY-0002
