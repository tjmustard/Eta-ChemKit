# RedTeam_Report: v0.4.0 Pre-flight validation and three-tier topology diff

**What this is for.** The red-team stage (`/hyper-redteam`) on `spec/active/Draft_PRD.md` at `c047165`
(branch `feature/v0.4.0-preflight-topology`). The next stage is `/hyper-resolve`, which triages these findings.

**Inputs read:** `spec/active/Draft_PRD.md`; `docs/handoff/v0.4.0.md`; `spec/compiled/architecture.yml` (read
only); `python3 .agents/scripts/hyper_lore.py list --json`; the shipped code at `c42d96b`
(`core/errors.py`, `core/asset.py`, `core/elements.py`, `core/permutations.py`, `geom/_graph.py`,
`geom/mapping.py`, `SOURCES.yml`). `hyper_codegraph.py search` returned `status: stale_index`, so code was
read from the nodes' `files:` globs. Not read: `spec/archive/`, `tests/candidate_outputs/`, Eta-TSOpt,
Eta-RxnCat, any paper.

**Lore.** Every lore node (ADR-0001 to ADR-0023, STORY-0001/0002) is `PROPOSED` with `origin: agent`. None
is CANON or `user-decision`, so none binds under R23; they are cited as the record of earlier decisions. No
REJECTED, SUPERSEDED or RETIRED node exists, so the draft repeats nothing from the graveyard.

## Findings index

| Id | Severity | Section | Finding | Needs TJ |
|---|---|---|---|---|
| RT-01 | Critical | §5.1 item 10, Q-5, US12 | The exact canonical labelling has no twin or automorphism pruning, so it is exponential on ordinary molecules (every CH3/CH2). `graph_key` of the §8 1,000-atom alkane cannot finish in the budget. | no |
| RT-02 | High | Q-1, slice 04, §3 item 6 | The element-data parser applies the covalent range 0.2–2.7 Å and the per-source completeness rule to every row. vdW radii above 2.7 Å (the heavy alkali metals in both candidate sources, to be confirmed at typing) would make the whole data file `INVALID_ELEMENT_DATA`, breaking `infer_bonds` too. | no |
| RT-03 | High | Q-3, US13, §5.4 diff order | "Signed volume of its neighbours in index order" is undefined under a relabelling; and an inversion on identity does not fall through to the search, so a meso/C2 relabel is wrongly `CHEMICALLY_CHANGED`. | no |
| RT-04 | High | §5.1 item 7, US9, §5.6 | `EQUIVALENT_RELABELED` admits heavy-atom permutations, so a degenerate rearrangement (bonds really broken and formed) at the same atom order is a WARNING. The handoff lists "bond broken/formed" as `CHEMICALLY_CHANGED`. | **yes** |
| RT-05 | High | §5.1 item 14, US5, Q-2 | Valence ERRORs from one inference artefact or a bridging H (B2H6) fail `organic` preflight and skip a sound job. | no (lead) |
| RT-06 | Medium | Q-4 (lead default A) | Q-4 A redefines one of TJ's handoff acceptance fixtures. The lead may build on it, but the redefinition is TJ's to confirm. | **yes** |
| RT-07 | Medium | US1, US2, §5.1 item 1 | What raises and what is reported is contradictory (Pydantic faults; `INVALID_BOND`, `INVALID_ELEMENT`; `active_bonds` against an asset that failed to build). | no |
| RT-08 | Medium | §5.1 item 5, US14 | `bonds="asset"` with an empty bond list (any XYZ) makes every bond "broken" in the diff, and in preflight every bonded pair a vdW clash. | no |
| RT-09 | Medium | Q-5, US12 | `graph_key`'s inputs are unstated: charge and multiplicity are left out (a cation and a neutral collide), the bond source and the float-order serialisation are unspecified. | no (lead) |
| RT-10 | Medium | §5.4 diff order, US10 | The diff's fixed order does not say what short-circuits. "Lost fragment … its own code" has no code. | no |
| RT-11 | Medium | §5.1 item 4, §8 | The per-code cap bounds the report, not the work: a collapsed 10⁴-atom geometry has 5·10⁷ clash pairs, which must not be materialised under the lane's 300 MB. | no |
| RT-12 | Medium | §6 vs lead decision | §6 forbids typing a valence value before TJ answers Q-2; the lead takes Q-2 A as the default. Slice 03 cannot satisfy both. | no (lead) |
| RT-13 | Low | US7 | The default `active_bond_range` (1.40–2.60) fails every H-transfer TS (X···H ≈ 1.2–1.35 Å) with an ERROR. | no |
| RT-14 | Low | Inputs read | A tracked, soon-public file carries a home path (`~/.hacf/eta-chemkit-hacf/drafts/…`). | no |
| RT-15 | Low | US8, §5.1 item 6 | "The same orders when both are supplied" contradicts item 6; float order equality is exact but not stated. | no |
| RT-16 | Low | §5.4 contract | `permutation_map` is a bare `FrozenMap` while `core/permutations.IndexPermutation` already models old→new maps with `apply`. | no |
| RT-17 | Low | §5.1 items 3, 12, §7 | Tier 2 is skipped when only parity failed; inferred M–L edges flicker in the diff (slipped Cp → `BOND_BROKEN`). | no |

Counts: **Critical 1, High 4, Medium 7, Low 5** (17). Two need TJ: RT-04 and RT-06.

---

## Lead's standing decisions, challenged

- **Q-3 A (stereo, own slice): agree**, on condition of RT-03. Without it the slice mislabels meso and
  C2-symmetric relabels.
- **Q-4 A (graph-only tiers): agree on the engineering**, the tiers are defined on the bond graph and a pure
  rotation cannot change it. **But** it reinterprets TJ's acceptance fixture ("methyl H-swap"), so it is
  RT-06: build on A, and put the reinterpretation to TJ rather than treat it as settled.
- **Q-5 A (exact key with a budget): agree**, but only with RT-01's pruning. As written, A raises
  `TOPOLOGY_SEARCH_LIMIT` on common organics, which is worse than B for every caller.
- **Q-2 A (own valence table): agree on the source**; the values need RT-05's rule on H, and RT-12 must be
  reconciled with §6.
- **Q-1 → TJ: agree.** RT-02 must be fixed in slice 04 whichever source TJ picks; under Q-1 B the parser's
  gap-free completeness rule fails outright on Bondi/Mantina's gaps.

---

## Intent & §1 Introduction & Goals Analysis

* **Clarifying Questions:**
  - "Distinguishes a harmless relabelling from a real change": is a degenerate rearrangement (semibullvalene
    Cope, a proton exchanged between the two N of a symmetric amidinium) harmless? The graph says yes, the
    handoff's "bond broken/formed" says no (RT-04).
  - Is `graph_key` (absent from the handoff) meant to be a species identity for RxnCat? If so, charge and
    multiplicity belong in it (RT-09).
* **What-If Scenarios:**
  - A v0.5.0 runner trusts a WARNING-tier `EQUIVALENT_RELABELED` after a TS optimisation that actually ran
    a degenerate shift; the downstream IRC is built on the wrong bonding assumptions.
  - The draft is published with the repository (origin is public) and carries a home path (RT-14).
* **Points for Improvement:**
  - RT-14: replace `~/.hacf/eta-chemkit-hacf/drafts/takeover-plan-of-record.md` with "the takeover plan of
    record (untracked, held by the lead)". The pre-push privacy gate will also catch it, but a tracked home
    path breaks the portability rule now.

## §2 Confidence Mandate (Q-1 to Q-5) Analysis

* **Clarifying Questions:**
  - Q-1 A claims "no coverage-gap rule to design". Is Alvarez 2013 gap-free from Z 1 to its last element?
    `_SOURCE_LAST_Z` (elements.py:95) demands it (R10). Confirm at typing, from the table, not from memory.
  - Q-3 A: what is the "normalised volume"? `det[u1,u2,u3]` of unit bond vectors from the centre to its
    first three neighbours, or of the four neighbours' difference vectors? The 0.2 threshold means
    different things for each (ideal tetrahedron: ≈0.77 with unit vectors from the centre).
  - Q-5 A: what exactly is hashed (RT-09)?
* **What-If Scenarios:**
  - Q-5 A on neopentane: |Aut| = 4!·(3!)⁴ = 31,104 leaves; on a C20 alkane ≈ 2·2¹⁸·(3!)² ≈ 1.9·10⁷ leaves,
    past the 10⁶ budget. A plain individualise-and-pick-smallest search visits every leaf (RT-01).
  - Q-1 A typed as is: any radius above 2.7 Å (expected for the heavy alkali metals; confirm from the table) and the parser rejects the file (RT-02).
* **Points for Improvement:** see "Lead's standing decisions" above.

## §3 Scope Analysis

* **Clarifying Questions:**
  - Item 6, "the parser's default-count check is extended to every quantity": does that include the value
    range and the completeness range, which are covalent-specific today (RT-02)?
  - Item 7, the M3 fix: `ChemKitError(payload)` with a non-payload positional today stores it as is
    (errors.py:79-84). Does the fix raise `TypeError` (consistent with the keyword-plus-payload branch) or
    coerce?
* **What-If Scenarios:**
  - `ruff`'s wheel carries a Rust binary with bundled third-party crates; the gate (ADR-0004) covers
    `uv.lock` packages, not the crates inside one wheel. The draft's stop rule (§5.5) covers this only if
    the builder reads the wheel's bundled licence notice, not just the package's licence field.
* **Points for Improvement:**
  - Say in §5.5 that "its LICENSE file" for `ruff` includes the bundled third-party notice, and that any
    non-safe-list entry there stops the slice.

## §4 User Stories Analysis

* **Clarifying Questions:**
  - US1 vs US2 (RT-07): US1 says only `INVALID_VALIDATION_INPUT` or `INVALID_ATOM_INDEX` raise; US2 says a
    Pydantic type fault raises (a `pydantic.ValidationError`, not a `ChemKitError`). Which is the contract?
  - US2 "and the rest": `INVALID_BOND` (a bond index past n), `INVALID_ELEMENT`, `LENGTH_MISMATCH`,
    `SYMBOL_NUMBER_MISMATCH`, `INVALID_CHARGE`, `INVALID_MULTIPLICITY` are caller/data faults, not
    chemistry. Are they reported (as US2 says) or raised (as US1's principle says)? Pick one and list the codes.
  - US2 + US7: a mapping that fails construction and also carries an out-of-range `active_bonds` pair. `n`
    is unknown, so `INVALID_ATOM_INDEX` cannot be judged. Raise first, or report first?
  - US3: "each pair gives one `NUCLEAR_CLASH`" vs the 50-per-code cap (§5.1 item 4). State the cap in US3.
  - US7: which code for a bad `active_bonds` pair (i == j, duplicate, out of range):
    `INVALID_ATOM_INDEX` or `INVALID_VALIDATION_INPUT`? The §5.4 table lists only the latter.
  - US8: "the same orders when both are supplied" — under `bonds="asset"` both are always "supplied"
    (possibly empty); under `"infer"` orders are all 1.0 (RT-15).
  - US10: "a lost fragment … each with its own code" — there is no fragment code in §5.4 (RT-10).
* **What-If Scenarios:**
  - US5/US6: B2H6 under `organic`: each bridging H has 2 neighbours > H's charged maximum 1 →
    `VALENCE_EXCEEDED` ERROR → `passed=False` for a textbook neutral molecule (RT-05).
  - US7: a 1,2-H-shift or proton-transfer TS with the forming X···H at 1.25 Å fails
    `ACTIVE_BOND_OUT_OF_RANGE` under the default range (RT-13).
  - US12: two protonation states with identical heavy-atom/H graphs but different charge — impossible (H
    count differs) — but a radical cation vs its neutral parent (same graph, charge +1, mult 2) gets the same
    key (RT-09).
* **Points for Improvement:**
  - Add a US or acceptance line for the meso/C2 stereo case (RT-03) and for a 1-WL-equivalent,
    non-isomorphic pair (decalin vs bicyclopentyl) under `diff_topology` and `graph_key` (RT-01).

## §5.1 Architecture and trade-offs Analysis

* **Clarifying Questions:**
  - Item 10: does the backtracking refine after each individualisation, or only check adjacency against
    the initial stable colouring? The text says "adjacency-consistency checks" only. Without re-refinement,
    proving non-isomorphism of a 1-WL-equal pair is exhaustive.
  - Item 10 / US11: what is one "backtracking step"? A candidate tried, a node entered, or a refinement
    run? The budget and the §8 timings depend on it, and `graph_key` and the diff share it.
  - Item 7: may `π` move a heavy atom when the element sequences are equal by index (RT-04)?
  - Item 11: with equal element sequences and non-isomorphic graphs, broken/formed are reported; with
    equal sequences and an isomorphism that moves heavy atoms, are the index-level broken/formed bonds also
    reported (they exist), or suppressed?
  - Item 14: under `bonds="infer"` a spurious contact adds one to the count. Is an ERROR still right when
    the graph is a guess (RT-05)?
* **What-If Scenarios:**
  - **RT-01 (Critical).** `graph_key` on the §8 1,000-atom alkane: each CH2 contributes an H-twin swap;
    the leaf count is ≥ 2³³¹ (331 CH2 twin pairs). Individualisation-refinement without pruning visits them all to prove the
    lexicographic minimum, so the call raises `TOPOLOGY_SEARCH_LIMIT`. The same holds for any molecule with
    about ten or more CH3/CH2/NH2 groups: most of the target chemistry. The 100-relabelling property test
    (§8) on the fixture set is fine only because the fixtures are small, so the tests would pass while
    real inputs fail.
  - RT-03: a meso compound (cis-1,2-dichlorocyclopentane-like, R,S) whose optimiser output is the same
    indexed graph with both centres' local sign flipped is the same meso molecule up to the mirror
    automorphism that swaps the centres. "Stereo on identity" fails, and if that is terminal the result is
    `CHEMICALLY_CHANGED` for an equivalent structure.
  - RT-03: a pure relabelling of a chiral molecule (engine reorders atoms): if each side's signed volume is
    computed over its *own* neighbours sorted by index, the sign can flip with no chemistry at all,
    depending on how the reorder permuted neighbour indices.
  - RT-04: semibullvalene's degenerate Cope at one atom order: two C–C bonds break and two form, the graph
    is isomorphic via a heavy-atom automorphism, the result is `EQUIVALENT_RELABELED` WARNING with
    `broken_bonds` empty. A caller reading only `tier` misses a real reaction.
  - Item 13: `bonds="asset"` with no bonds → hop distances are all infinite → every bonded pair counts as
    "three or more bonds apart" → a `VDW_CLASH` per bond (RT-08).
* **Points for Improvement:**
  - **RT-01.** Specify the engine to what exactness needs, from papers only (McKay & Piperno 2014,
    "Practical graph isomorphism, II", J. Symb. Comput. 60, 94–112, is the usual algorithm reference; read
    only the paper, no nauty/Traces source): (a) **twin reduction** — vertices with the same colour and the
    same neighbourhood (the H of one CH3/CH2) are interchangeable by a transposition, so only one branch per
    twin class is explored, and the canonical form orders twins by a fixed rule; (b) **refine after each
    individualisation** (equitable partition), for both the diff search and the key; (c) **automorphism
    (orbit) pruning** for `graph_key`: when two leaves give the same serialisation, record the automorphism
    and skip branches in its orbits. (a) alone removes the H blow-up; (b)+(c) bound C60 and cages. Slice 05's
    proof must time `graph_key` on neopentane, a C20 alkane, the 1,000-atom alkane and C60, and run the
    decalin/bicyclopentyl pair through both functions.
  - Define "step" in the contract (e.g., one candidate assignment tried) so `search_budget` is comparable
    across the diff and the key.
  - **RT-03.** Define chirality under `π`: for a judged centre `c` with neighbours `n1<n2<n3<n4` in
    `before`, compare `sign V_before(n1,n2,n3,n4)` with `sign V_after(π(n1),π(n2),π(n3),π(n4))`, in that
    order. On `IDENTICAL_INDEXED`, π is the identity; if it inverts a judged centre, **continue to the
    search** for a non-inverting automorphism before concluding `STEREO_INVERTED`. Give the normalised-volume
    formula.
  - **RT-04 (needs TJ).** Options for TJ, with a recommended default:
    **A (recommended):** when the element sequences are equal by index, `EQUIVALENT_RELABELED` requires a
    `π` that fixes every heavy atom (only H and other degree-1 atoms may move); otherwise it is
    `CHEMICALLY_CHANGED` with the index-level bonds. When the element sequences differ by index (engine
    reorder), any isomorphism is allowed. This matches the handoff's "equivalent hydrogen swap" examples
    and RxnCat's rule for the common case. **B:** keep the draft (any isomorphism), add a WARNING payload
    `HEAVY_ATOMS_RELABELED` and a `heavy_atoms_moved` field so callers can decide. **C:** keep the draft,
    document it.
  - **RT-05.** Under `bonds="infer"`, make `VALENCE_EXCEEDED` for H a WARNING (a bridging or
    inference-made second H contact is common and never proves a fault), and keep ERROR for heavy atoms
    above the charged maximum. Add B2H6 and a congested molecule at the 1.77 Å field-note distance to
    slice 03's fixtures. Under `bonds="asset"`, state that pentavalent-N nitro drawings (N(=O)=O) are an
    ERROR by design, or count them.
  - **RT-17.** Consider running Tier 2 when the only Tier 1 error is `CHARGE_MULTIPLICITY_MISMATCH`: the
    geometry is sound and the caller gets every fault in one call. Item 3's rationale (noise from nuclei
    0.3 Å apart) applies only to `NUCLEAR_CLASH` and construction faults.

## §5.2 Blast radius Analysis

* **Clarifying Questions:**
  - `elements` is listed as "changed" for a new column and the default-count check. Does the builder know
    that `_parse_table` runs lazily on first use (ADR-0008), so any bad vdW row breaks *every* element
    lookup, `covalent_radius` and `infer_bonds` included?
* **What-If Scenarios:**
  - **RT-02.** `elements.py:146-149` rejects any row with `value` outside `_RADIUS_RANGE = (0.2, 2.7)`,
    before it looks at `quantity` (line 158). vdW radii for the heavy alkali metals are expected above
    2.7 Å in either candidate source (confirm from the table at typing). The load raises `INVALID_ELEMENT_DATA`, `infer_bonds` stops working, and every v0.3.x
    test fails. `_SOURCE_LAST_Z` is keyed by source and enforces a gap-free range for the covalent quantity
    only; a vdW source needs its own range and its own completeness rule (and under Q-1 B, a gap rule).
  - `vdw_radius(z, *, source=...)` has no `variant`, while `covalent_radius` takes `source` and `variant`
    (ADR-0022) and the CSV is variant-keyed (ADR-0010). A later variant row would have no accessor.
* **Points for Improvement:**
  - Slice 04 makes the value range, unit and completeness range per `(quantity, source)`, with a test that
    a vdW row at 3.4 Å loads and a covalent row at 3.4 Å still fails. Keep `vdw_radius`'s signature
    parallel to `covalent_radius` (`source`, `variant`).
  - Add `core/elements.py`'s lazy loader and `tests/test_bond_rules*.py` to the known test couplings.

## §5.3 Execution checklist Analysis

* **Clarifying Questions:**
  - Slice 03 "waits on Q-2 (builds on A if the lead rules so)" vs §6 "DO NOT type a … valence value before
    TJ answers Q-2" (RT-12). Which rule does the builder follow?
  - Slice 06 depends on slice 05's engine and on 07's stereo constraint being pluggable. Does 06 leave a
    hook for 07, or does 07 reopen 06's search?
* **What-If Scenarios:**
  - 05 lands with the draft's engine (RT-01), 06 builds on it, and the budget failure appears only in v0.5.0
    runners on real molecules.
* **Points for Improvement:**
  - RT-12: either amend §6 to "before TJ answers Q-2 or the lead rules the Q-2 A default", or hold slice 03.
  - Put RT-01's timing fixtures in slice 05's proof contract as gates (with the lane's limits), not as
    informational numbers.

## §5.4 Contracts Analysis

* **Clarifying Questions:**
  - Diff order (RT-10): after `COMPOSITION_CHANGED`, does the function return at once (tier, empty lists)?
    After `CHARGE_STATE_CHANGED`, does it still classify the graph and report broken/formed? A caller needs
    to know whether `broken_bonds == ()` means "none" or "not computed".
  - `severity` for a multiplicity-only change (identical graph): `CHEMICALLY_CHANGED`/ERROR? That is a
    defensible choice but should be said, since the graph is `IDENTICAL_INDEXED`.
  - `graph_key` (RT-09): is the hashed string the canonical adjacency with `(Z, order)` labels only? How are
    float orders serialised (`repr`, fixed decimals)? Are charge, multiplicity and the bond source in it?
  - `MISSING_ELEMENT_DATA` as a preflight WARNING: `vdw_radius` raises it; does preflight catch the raise
    per element (so the check is skipped) and emit once? Say so, or add a non-raising lookup.
* **What-If Scenarios:**
  - RT-09: RxnCat dedupes species by `graph_key`; a triplet carbene and its singlet, or a radical cation
    and its neutral, collapse into one species.
  - RT-09: the same molecule keyed once from inferred bonds (orders 1.0) and once from an SDF with order 2.0
    gets two keys; a cache keyed on it silently misses.
  - RT-16: callers must rebuild an `IndexPermutation` from `permutation_map` by hand to reorder `after`.
* **Points for Improvement:**
  - RT-09: hash `(charge, multiplicity)` with the canonical graph by default (or add a `with_state: bool`
    flag, default True), fix order serialisation (e.g., `format(order, ".6g")`), and document that the key
    is of the graph the chosen bond source gives.
  - RT-10: define short-circuits explicitly, and either add a fragment-count payload (e.g.,
    `FRAGMENT_COUNT_CHANGED`) or drop "its own code" from US10.
  - RT-16: also expose the map as `IndexPermutation` (a property, or document
    `IndexPermutation.from_mapping(result.permutation_map)` in the README).
  - RT-15: state that order equality is exact float equality.

## §5.5 Dependencies and licence checks Analysis

* **Clarifying Questions:**
  - Q-1: the DOI is "to be confirmed from Crossref header metadata": who does it, and is it recorded in
    `SOURCES.yml`'s `checked.how` like the Cordero entry?
  - The fixtures are own builds. Ferrocene and (η6-C6H6)Cr(CO)3 need M–C and C–C distances: from which
    citable bond-length source, or chosen as round construction values? The latter is fine if stated.
* **What-If Scenarios:**
  - A fixture's "typical" Fe–C distance is typed from a remembered crystal structure: that is data derived
    from a publication without a licence check.
* **Points for Improvement:**
  - Say the fixtures' distances are construction parameters chosen by the project (round numbers within the
    inference window), not experimental values, and cite none.

## §5.6 Adoption note Analysis

* **Clarifying Questions:**
  - If RT-04 A is taken, the note's "wider in one way: heavy atoms may permute" changes: it holds only for
    a reordered atom sequence.
* **What-If Scenarios:**
  - Adoption in RxnCat swaps `same_chemistry` for `diff_topology` and a degenerate rearrangement that
    `same_chemistry` rejected now passes (RT-04).
* **Points for Improvement:**
  - Keep the note in sync with the RT-04 ruling; it is the only record adoption will read.

## §6 Negative Constraints Analysis

* **Clarifying Questions:**
  - RT-12 as above.
* **What-If Scenarios:**
  - The builder, told to avoid networkx VF2 source, reads a blog post that reproduces it; the rule should
    name papers, not "anything online".
* **Points for Improvement:**
  - Add: "DO NOT read nauty/Traces, bliss, saucy, networkx or RDKit canonicalisation source; the
    algorithms come from the papers" with the paper(s) named (RT-01).

## §7 Risks & Mitigation Analysis

* **Clarifying Questions:**
  - The isomorphism risk row relies on "the step budget" as mitigation. Is a `TOPOLOGY_SEARCH_LIMIT` on a
    common molecule an accepted outcome? RT-01 says it would be the common outcome without pruning.
* **What-If Scenarios:**
  - RT-11: a garbage geometry with 10⁴ atoms at one point: 5·10⁷ clashing pairs. If the code collects
    payloads before capping, it builds 5·10⁷ Pydantic objects and exceeds the lane's 300 MB.
  - RT-17: a ferrocene whose Cp slips slightly during optimisation loses one inferred Fe–C edge and the diff
    reports `BOND_BROKEN` ERROR.
* **Points for Improvement:**
  - RT-11: count per code in the blocked numpy pass and build payloads only for the first 50 sorted pairs;
    add a test that the collapsed 10⁴-atom case stays within the lane limits.
  - RT-17: add the inferred M–L edge flicker to the README's limits next to the 1.77 Å C···C note, and
    point organometallic callers to `bonds="asset"`.
  - RT-08: raise `INVALID_VALIDATION_INPUT` when `bonds="asset"` and an asset with more than one atom has
    no bonds (in `preflight`, and in `diff_topology` for either side), rather than reporting every bond as
    broken or every bonded pair as a clash.
  - RT-13: keep the handoff's default range, but state in the README that H-transfer TS guesses need a
    caller range (e.g., `(1.10, 2.60)`), and add one H-transfer fixture with a caller range to slice 02.

## §8 Success Metrics Analysis

* **Clarifying Questions:**
  - "`diff_topology` on 1,000 atoms under 1 s": for an isomorphic relabel, or for a worst-case
    non-isomorphic, same-histogram pair? Only the second exercises the search.
* **What-If Scenarios:**
  - All metrics pass on small fixtures while `graph_key` of any real 60-atom organic exceeds the budget
    (RT-01).
* **Points for Improvement:**
  - Add: `graph_key` of the 1,000-atom alkane and of C60 returns (not raises) within the default budget;
    a 1-WL-equivalent non-isomorphic pair gives different keys and `CHEMICALLY_CHANGED`.
  - Add: the collapsed 10⁴-atom preflight runs within the lane limits (RT-11).

---

## Next step

Run `/hyper-resolve` (the `spec-resolve` seat, fresh context) to triage these findings. RT-04 and RT-06
need TJ's word through the lead; the others the lead and resolver can rule.
