## Decision

A Z-matrix builder's `cut_bonds` are exactly the bonds of the graph G that no row holds, where a row holds the pair `(atom_idx, bond_ref)`. To make that true and keep every protected bond held, `forest_cut(G, roots)` builds the spanning forest on G plus the chain pairs of `roots` (`(roots[m-1], roots[m])`) that are not bonds, as virtual edges that are never cut or reported. Chain pairs are never candidates, as before. The double-ended builder passes `(i, j, k, l)` as `roots`, so its exclusions are the dihedral's own bonds; `(j, k, i, l)` is only the row and fill order. Non-bonded focus or centre atoms therefore count as joined and can open more bonds than G's cycle count, and a cycle of chain pairs and protected bonds raises `NO_CUTTABLE_BOND`.

## Why

Mission release-0.3.0 R2 excludes bonds "adjacent in focus/center_atoms" and §6 forbids hiding a ring opening. Slice 04 passed `(j, k, i, l)` to `forest_cut`, so it protected `j-k`, `k-i` and `i-l` and could cut `i-j` or `k-l`, which the rows still hold; the bond the rows really left open went unreported, and could be a protected one (cyclohexane, `(4, 5)` protected, centre `(0, 1, 2, 3)`: reported `((0, 1),)`, `(4, 5)` held by no row). With non-bonded focus atoms, the breadth-first fill from several roots met itself and left unreported openings (cyclohexane focus `(0, 2, 4)`: reported `((0, 1),)`, three bonds open). Source: the report-only audit of the shipped v0.3.0 code, findings H1 and M1.

## Alternatives

- Derive `cut_bonds` from the rows after the fact without changing the forest: reports honestly but can still leave a protected bond open, which R2 forbids.
- Reject non-bonded focus atoms: contradicts R8, which allows them.

## Consequences

Scans, `scan_sides` and `select_ring_cut_bond` are unchanged. Double-ended pins can move; the focused builder changes only for a non-bonded consecutive focus pair. Built by slice OPR.0.3.0.6.
