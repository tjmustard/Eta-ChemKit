Planned: release-0.3.0 slices 01-05 were audited and closed. The two Z-matrix builders (double-ended and focused) were to report `cut_bonds` under the slice 04 rule.

What forced the replan (replans: 2):
- A report-only audit of the shipped v0.3.0 code (findings H1 and M1) found that the double-ended builder passed `(j,k,i,l)` to `forest_cut` against R2. That excluded `j-k`, `k-i` and `i-l` and let the forest cut `i-j` or `k-l`, bonds the rows still hold. A different bond, possibly a protected one, was left open and unreported.
- Non-bonded focus or centre atoms left unreported openings.

What changed (commit 442893d, "Builders report exactly the bonds no row holds (OPR.0.3.0.6)", audit close 039f857):
- R21: a builder's `cut_bonds` are exactly the graph bonds that no row holds. `forest_cut` works on G plus each chain pair of the roots that is not an edge of G (a virtual edge, never cut and never reported).
- A protected bond is never left open. A cycle made only of chain pairs and protected bonds raises `NO_CUTTABLE_BOND`.

Consequence carried into v0.3.0: non-bonded focus or centre atoms count as joined and can open more bonds than G's cycle count (cyclohexane focus `(0,2,4)` reports `(0,1),(0,5),(2,3)`).

Resolver-derived from R2's text and the report-only audit of the shipped code, not asked. ADR-0018 (PROPOSED).
