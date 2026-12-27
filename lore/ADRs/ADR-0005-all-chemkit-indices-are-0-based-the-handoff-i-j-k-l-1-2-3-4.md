**Decision (resolve, release-0.1.0, D-6 / R18; red team RT-21).** All ChemKit indices are 0-based: bonds, permutations, `offending_atom_indices`, atom maps' positions. The handoff's "`i,j,k,l -> 1,2,3,4`" for scans is read as the first four positions, which are `0,1,2,3` in the API (`IndexPermutation.from_front_focus`).

**Trade-off.** Chosen: one convention across the SDK, matching Python and numpy. Rejected: 1-based permutations only (two conventions in one SDK). This interprets TJ's handoff, so it waits for TJ's approval before v0.3.0 relies on it.
