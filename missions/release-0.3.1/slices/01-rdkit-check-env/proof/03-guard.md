---
slice: OPR.0.3.1.1
candidate_sha: 73603f4
artifact_type: guard
verdict: CLEAR
money_evidence: "Builder guard evidence: RDKit facts record (rdkit-facts.md),
  the facts verdicts against mission §1 and R8"
---

# RDKit behaviour facts for `rdkit_connectivity` (OPR.0.3.1.1, requirement 4)

Facts only, in the builder's words; no RDKit code is copied here. Line numbers refer to the files at tag
`Release_2026_09_2` of github.com/rdkit/rdkit.

## Licence read first

`license.txt` at the tag, read in full at raw.githubusercontent.com (via the web-fetch helper, licence
file only): "BSD 3-Clause License", copyright "Rational Discovery LLC, Greg Landrum, and Julie Penzotti
and others". Confirmed BSD-3-Clause. The source files read afterwards are
`Code/GraphMol/DetermineBonds/DetermineBonds.{h,cpp}`, `Code/GraphMol/FileParsers/ProximityBonds.{h,cpp}`
and `Code/GraphMol/atomic_data.cpp` (comment block only, plus the `rCov` parse). No other file was read.

## (a) The mission's section 1 facts: all confirmed, with three refinements

| Mission §1 fact | Verdict | Locator |
|---|---|---|
| `determineConnectivity` removes every bond, sets `setNoImplicit(true)` on each atom, calls `ConnectTheDots(&mol, ctdQUICKREMOVE_H_H_CONTACTS)` with the defaults; nothing after it | confirmed | DetermineBonds.cpp:217-242 (defaults `useHueckel=false`, `useVdw=false`: DetermineBonds.h:43-47) |
| flags `IGNORE = 0x1`, `QUICKREMOVE = 0x2`; only IGNORE changes the pair test, so H-H pairs bond | confirmed | ProximityBonds.h:15-16; the only test of IGNORE is ProximityBonds.cpp:33 |
| `ConnectTheDots` returns early without a conformer, else always `ConnectTheDots_Large` | confirmed | ProximityBonds.cpp:277-283 ("Determine optimal algorithm" is a comment; no dispatch) |
| `EXTDIST 0.45`, `MAXDIST 5.45`, `MINDIST2 0.16`, `MAXDIST2 29.7025` | confirmed | ProximityBonds.cpp:18-24 |
| coordinates and radii stored as `float`, widened to `double` in `IsBonded` | confirmed | struct at :25-30; fill at :180-184; `IsBonded` at :32-55 |
| radius from `atomic_data.cpp`'s `rCov` column, Cordero 2008, low spin for transition metals, 1.9 Å if unknown | confirmed | atomic_data.cpp:34-35 (comment), :255-258 (the column parse) |
| 1024 buckets, cell size 5.45, atoms visited in index order, 27 probes against `j < i` atoms, head-inserted buckets | confirmed, with refinement 1 | ProximityBonds.cpp:159-210 |
| hydrogen pass in index order, for each H with degree > 1: step A, then step B | confirmed, with refinements 2 and 3 | ProximityBonds.cpp:212-275 |

**Refinement 1 (cell coordinates).** The cell index is `(int)(p.x / 5.45)` on the **double** coordinate
read from the conformer (not the float-rounded one), and C++ `(int)` truncates toward zero. So the cell
around 0 is twice as wide (-5.45 < x < 5.45 is one cell) and a negative coordinate does not use floor.
ProximityBonds.cpp:187-188. An emulation using `floor` or the float coordinate would put some atoms in a
different cell. A different cell matters only for atoms near 5.45 Å multiples, and it changes which pairs
are tested at all only when two atoms fall in cells more than one apart; because the per-pair cap is 5.45
Å, a pair that is in range is always within one cell step except across the doubled zero cell, where the
truncation can place two atoms 10.9 Å apart in the same cell (harmless: the cap rejects them).
**Unverified, for slice 04's differential test:** whether any in-range pair can end up in cells two steps
apart under truncation (I believe not, but I did not prove it).

**Refinement 2 (step A removes one bond).** Step A records the last H neighbour's bond and the last
non-H neighbour's bond in adjacency order, and removes only that one H bond, only if both exist
(:217-231). It never removes more than one bond. Step B handles the rest.

**Refinement 3 (step B uses double coordinates, float distance).** See (d).

## (b) The spatial hash

- Key of an atom: `571 * cx + 127 * cy + 3 * cz`, where `cx, cy, cz` are the truncated cell indices
  above (ProximityBonds.cpp:159-163 constants, :187-188 formula). The key is a plain `int`, not reduced.
- Bucket: `key & 1023` (HASHMASK). Two different keys can share a bucket; an entry counts as a match only
  when its stored full key equals the probe key exactly (`tmpj->hash == probe`, :197).
- Probe order: the three offset loops, outer `dx` over `-571, 0, +571`, then `dy` over `-127, 0, +127`,
  then `dz` over `-3, 0, +3`, each ascending; probe key = key + dx + dy + dz (:190-193). The 27 sums are
  all distinct, so one stored atom matches at most one probe key.
- Bucket insertion: the new atom is pushed on the **head** of its bucket's chain after all 27 probes
  (:207-210); so a chain reads newest-first, and within a chain the scan goes newest to oldest.
- Second visit: impossible through a colliding key, for the reason above (a stored atom matches one probe
  key). The duplicate guard `!mol->getBondBetweenAtoms(i, j)` (:197-199) is therefore belt and braces; a
  bond is never added twice.
- Resulting adjacency order (assuming `addBond` appends to both endpoints, which is the documented
  RDKit behaviour but not shown in these files): an atom's earlier neighbours (`j < i`) come first, in
  probe-then-chain order; its later neighbours follow in ascending index order.

## (c) `IsBonded` arithmetic (ProximityBonds.cpp:32-55)

1. If the IGNORE flag is set and both are H, false (not used on this path).
2. `dx = (double)p.x - (double)q.x` from the float fields; `dist2 = dx*dx`; if `dist2 > MAXDIST2` false.
3. `dy` the same; `dist2 += dy*dy`; if `dist2 > MAXDIST2` false.
4. `dz` the same; `dist2 += dz*dz`; false if `dist2 > MAXDIST2` **or** `dist2 < MINDIST2`.
5. `radius = (double)p.r + (double)q.r + 0.45` (EXTDIST is a `double`, so the sum is in double); bonded
   iff `dist2 <= radius*radius` (non-strict, double).

The per-axis checks are cumulative squared distances against the squared cap, not per-axis against 5.45.
They are equivalent to a single total check (a partial sum never exceeds the final sum), so an emulation
may apply the total test once, but the floor `dist2 < 0.16` applies only to the total.
The floats are `(float)` of the double positions and `(float)getRcovalent(elem)`; `p` is the new atom,
`q` the older one, and the squares make the order irrelevant.

## (d) The hydrogen pass (ProximityBonds.cpp:212-275)

- Runs for `i` in index order, over atoms with element 1 and degree > 1. It sees removals made for
  earlier `i`.
- **Step A** (QUICKREMOVE; set on this path): walk the atom's bonds in adjacency order, remember the
  **last** bond whose other end is H and the **last** whose other end is not H; if both exist, remove the
  H one, immediately (`removeBond`, :230). If the degree is now 1, continue to the next atom (:235-237).
- **Step B**: iterate the neighbours in adjacency order (`getAtomNeighbors`, :240-258). The distance is
  `(p - pn).length()`, computed on the **double** conformer positions (`Point3D`), stored into a
  `float d`; `best` starts at the float 10000. A neighbour becomes best only when `d < best`, strict,
  so the first neighbour in adjacency order wins a tie. The extra residue condition in the same `if` is
  true when either atom has no PDB info, so it is inert here. Then a second pass over the same
  neighbour list removes every bond except `best_idx` (:259-271), inside a batch edit, so the removals are
  applied at the commit, after the loop; the kept bond is also set SINGLE.
  The float rounding of `d` can make two distances that differ in double compare equal; use float32 for
  `d` to match.
- Reordering on removal: the files read here do not say whether `removeBond` keeps the remaining
  adjacency entries of the two atoms in their old order. It is Boost Graph behaviour, outside the files I
  may read. **Unknown.** It matters only when step A removes a bond from atom H and a later H-pass atom's
  adjacency (the same neighbour) was order-dependent. Slice 04 should pin this with a differential test
  on a molecule where an H bonded to two non-H atoms has a later tie, rather than assume.

## (e) eta-rxncat `perceive_bonds` at `bec7fa5`

Read with `git -C <repo> show bec7fa5:src/eta_rxncat/mapping/report.py`, lines 17-47. It imports rdkit
inside the function; makes an `RWMol`; adds one `Chem.Atom(symbol)` per symbol; builds one
`Chem.Conformer(n)` with `Point3D` positions from `state.coordinates`; adds it with `assignId=True`; calls
`rdDetermineBonds.DetermineConnectivity(mol)` with defaults; then reads `mol.GetBonds()`, takes
`(min, max)` of each bond's atom indices, and returns them sorted. Nothing is done before the call beyond
that, and nothing after it except that read (no sanitisation, no `UpdatePropertyCache`, no bond-order
step). Coordinates go in as Python floats, so they are double inside RDKit, as assumed in refinement 1.

## Contradictions with mission §1 or R8

None. Refinement 1 (truncation, double-coordinate cell index) and the unverified reorder question are
additions for slice 04; neither contradicts §1 or R8.
