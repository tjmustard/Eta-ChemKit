---
id: OPR.0.4.0
mission: release-0.4.0
stage: wip
verified: "2027-01-01 against scaffold (hyper_scope mission create)"
created: "2027-01-01"
intent: "Pre-flight validation (Tier 1 physical invariants, Tier 2 organic / organometallic / ts_guess profiles) before an engine run, and a three-tier post-optimisation topology diff (IDENTICAL_INDEXED / EQUIVALENT_RELABELED / CHEMICALLY_CHANGED) with exact, RDKit-free graph matching and graph keys, so ChemKit can later replace the topology checks in Eta-TSOpt and Eta-RxnCat."
depends_on: []
hacf_schema: 1
hacf_type: SuperPRD
hacf_status: compiled
node_id: null
lore_refs: [ADR-0002, ADR-0005, ADR-0008, ADR-0009, ADR-0010, ADR-0011, ADR-0016, ADR-0019, ADR-0020, ADR-0022]
hacf_source: {draft: spec/active/Draft_PRD.md}
---

# SuperPRD: v0.4.0 Pre-flight validation and three-tier topology diff

## Intent

ChemKit gets an `eta_chemkit.validators` package with three public jobs, all pure Python and numpy, with no RDKit:

- `preflight(...)` checks a structure before it goes to an external engine. It returns a `ValidationReport` of structured payloads. It raises only for caller faults, never for a chemistry fault.
- `diff_topology(before, after)` tells a harmless relabelling apart from a real change. A harmless relabelling is equivalent terminal atoms trading places, or an engine reordering the atoms. A real change is a bond broken or formed, a proton moved to a non-equivalent atom, a lost fragment, or an inverted centre. When the structures are equivalent, it returns the old-to-new permutation.
- `graph_key(...)` gives each bond graph (with its charge and multiplicity) an exact, stable key.

Later minor releases of Eta-TSOpt and Eta-RxnCat can then retire their own topology checks.

## 1. Introduction & Goals

**Problem.**
1. **Preflight.** A geometry sent to PySCF, xTB, MACE or UMA (v0.5.0) can be physically impossible: nuclei on top of each other, or an electron count that cannot match the multiplicity. It can also be chemically implausible: an over-bonded atom, a metal with too many coordination sites, or a van der Waals clash. Nothing in ChemKit checks this today.
2. **Topology diff.** After an optimisation, callers need to know whether the structure is still the same molecule. The naive test ("same indexed bond graph") raises a false alarm when equivalent hydrogens trade places, and it cannot say which atoms moved.
3. **Two callers with their own code.** Eta-TSOpt's `matcher.diff_reactant_product` diffs covalent graphs on one atom order. Eta-RxnCat's `topology_audit.same_chemistry` requires the same heavy-atom bonds by index and lets H labels permute; its species graphs use RDKit. Under the takeover plan of record (item 3; untracked, held by the lead), ChemKit owns this layer without RDKit.

**What exists to build on** (v0.3.1, `c42d96b`):
- `ChemicalAsset` / `Bond` (`core/asset.py`). Construction rejects an empty asset, non-finite coordinates and the other data faults with `ChemKitError`, in a fixed order. `charge: int = 0`, `multiplicity: int = 1`. Bond `order` is a float.
- `infer_bonds(asset, scale=None, *, rule="cordero_scaled")` and the closed `BOND_RULES` registry (ADR-0019). Inferred bonds have order 1.0.
- `geom/_graph.py`: `METAL_Z`, `BondGraph`, `hop_distance`, and `stereocentres()` (1-WL; four distinct neighbour colours).
- `IndexPermutation` (`core/permutations.py`, with `from_mapping`), `FrozenMap`, `FrozenModel`.
- `ErrorCode` (28 members, pinned by `tests/test_core_asset.py::test_error_code_list_is_pinned_and_value_equals_name`), `ErrorPayload`, `ChemKitError`.
- `core/data/element_data.csv`, a long-format table keyed by `(z, quantity, source, variant)` (ADR-0010, ADR-0022). It holds covalent radii only. `_parse_table` applies the covalent value range `(0.2, 2.7)` to every row and checks completeness for `covalent_radius` only.

**Solution overview.** A new `validators` package: `preflight.py`, `topology_diff.py`, `graph_key.py`, and the private `_isomorphism.py` and `_valence.py`. The element-data loader checks range, unit and completeness per `(quantity, source)`. `vdw_radius` and its cited rows land only after TJ names a source (Q-1). New `ErrorCode` members are registered once, in slice 01.

**Audience.** v0.5.0's runners (preflight before submission, the diff after optimisation). Eta-TSOpt and Eta-RxnCat when they adopt ChemKit. TJ, reading reports.

## 2. Confidence Mandate

**Score: 9/10.** The handoff (`docs/handoff/v0.4.0.md`) fixes the API shape and the acceptance tests. Each of the red team's 17 findings (RT-01 to RT-17) has a resolution in §5.1. The lead ruled Q-2 to Q-5 and RT-04 under TJ's standing rule. The point short of 10 is the exact engine (R1). It is specified from the paper's algorithm and gated on timing fixtures. If the 1,000-atom alkane cannot meet the budget, that is a replan (R1's stop rule), not a silently wider budget. Q-1 is open with TJ, and only the droppable slice 08 waits on it.

**Settled (quoted; do not re-ask).** The lead's rulings, from row `qitem-20270101034832-4854c439a93edbfa`, under TJ's standing rule "don't ask me if something should be building". TJ can override any of them.
- **Q-2 A:** "the project's own textbook valence table (neutral and charged maxima, WARNING between them, ERROR above the charged maximum). TJ's standing rule stands in for the draft's 'answer before typing values' gate; the table's provenance is 'ChemKit's own table, textbook valences, no dataset copied'. Fix RT-05 and RT-12 with it."
- **Q-3 A:** "stereo inversion in its own droppable slice, with RT-03 fixed (stereo comparison defined under the relabelling; meso/C2 relabels must not come out CHEMICALLY_CHANGED)."
- **Q-4 A / RT-06:** "graph-only tiers; the handoff's 'methyl H-swap' acceptance fixture is realised as an H exchanged between ethane's two methyls; a plain methyl rotation is IDENTICAL_INDEXED and tested as such. Record the reinterpretation plainly in the mission and the CHANGELOG."
- **Q-5 A with RT-01 as a must:** "exact canonical key with twin reduction, refinement after each individualisation and orbit pruning, derived from the papers only (no code from nauty/bliss/Traces or any non-safe-licence implementation; licence-first); the 1,000-atom alkane in the draft's §8 must run within budget."
- **RT-04 A:** "at equal element order, only H and other degree-1 atoms may move in EQUIVALENT_RELABELED; a heavy-atom permutation (a degenerate rearrangement) is CHEMICALLY_CHANGED, matching the handoff's 'bond broken/formed' rule."
- **RT-02:** "key element-data range and completeness by (quantity, source) before any vdW row lands."
- **Q-1 (vdW source) is with TJ** (advisor row `qitem-20270101034302-dcb18f6d9e9a3257`): "the vdW slice depends on it and must be droppable; no other slice may depend on it. Nothing vdW-valued is typed before TJ's letter."

**Open for TJ** (through the lead; each has a default the build uses):
- **T-1 (RT-06), the methyl fixture.** Confirm that the handoff's "methyl H-swap → EQUIVALENT_RELABELED" is realised as an H exchanged between ethane's two methyls, and that a pure methyl rotation is `IDENTICAL_INDEXED`. **A (default, built):** yes, as ruled. **B:** add a geometric rotor-relabel check (a replan of slice 06).
- **T-2 (RT-04), degenerate rearrangements.** **A (default, built):** at equal element order only H and degree-1 atoms may move; a heavy-atom automorphism is `CHEMICALLY_CHANGED`. **B:** allow any isomorphism and add a `HEAVY_ATOMS_RELABELED` WARNING.
- **Q-1** is already with TJ (above). It is not asked again.

**Determinism.** Every output is deterministic, and no RNG is used. The relabelling property tests use a project-owned permutation formula (the golden-ratio sequence of release-0.3.1 R5). All fixtures are the project's own constructions (R16), so nothing routes to `tests/candidate_outputs/`.

## 3. Scope

### In scope
1. `eta_chemkit.validators`: `preflight`, `ValidationReport`, `PROFILES`, `diff_topology`, `TopologyDiffResult`, `TIERS`, `graph_key`. All are re-exported from `eta_chemkit` (slice 09).
2. Tier 1: construction faults reported (R7), `NUCLEAR_CLASH` (`d < 0.50 Å`), and electron-count / multiplicity parity.
3. Tier 2, under the `organic`, `organometallic` and `ts_guess` profiles: metal sanity in haptic sites, the `ts_guess` active-bond window, the valence check (Q-2 A), and the vdW clash warning (Q-1; droppable slice 08).
4. The private graph engine: individualisation-refinement with twin reduction and orbit pruning (R1), used by the diff search and by `graph_key`.
5. The three-tier diff with the RT-04 rule, short-circuits (R10), the stereo hook, and stereo inversion (droppable slice 07).
6. The element-data loader keyed by `(quantity, source)` (R2), which also closes the 0.3.1 `_parse_table` default-count nit. `vdw_radius(z, *, source, variant)` and its rows come only with Q-1 (slice 08).
7. Folded-in follow-ups: M3 (`ChemKitError` with a non-payload positional argument raises `TypeError`; R7), the `_parse_table` nit (R2), and `ruff` as a dev dependency with its licence record (R17).
8. Release v0.4.0: `__version__`, exports, CHANGELOG, README, and the Living Master Plan working copy.

### Out of scope (v0.4.0)
- Any change in Eta-TSOpt or Eta-RxnCat. Adoption is their own later release (§5.6).
- Reaction-template windows, `ignored_pairs` and allowed H moves. `ts_guess`'s `active_bonds` is the only TS input.
- E/Z stereo, CIP labels, pseudo-asymmetry, axial and planar chirality. Bond-order perception, aromaticity, tautomers, per-atom formal charges, and masses.
- A geometric rotor-relabel check (T-1 B).
- `SystemState`, the runners (v0.5.0), and the RDKit/OIN adapters (v0.6.0).
- The other 0.3.0 follow-ups (M4-M8, M10, L1, L3, L4, L6, test 0e's unprotected case). They stay in `missions/release-0.3.0/NOTES.md`.

## 4. User Stories (Atomic)

- **US1 (P0).** As a runner author, I want `preflight(asset)` to return a report, not raise, for any chemistry fault. *Acceptance:* a clashing or parity-invalid asset returns `passed=False` with the payload in `errors`. Only the caller faults of R7 raise, always as a `ChemKitError` (`INVALID_VALIDATION_INPUT` or `INVALID_ATOM_INDEX`); no `pydantic.ValidationError` escapes.
- **US2 (P0).** As a runner author, I want Tier 1 checked even on raw input. *Acceptance:* `preflight` accepts a `ChemicalAsset` or a mapping of its fields. Any `ChemKitError` from construction becomes the report's only error (R7's list of codes). Tier 2 does not run, `tiers_run == (1,)`, and `bond_source is None`.
- **US3 (P0).** As a user, I want a `0.35 Å` pair to fail with a fixed code. *Acceptance:* each pair with `d < 0.50` is one `NUCLEAR_CLASH` ERROR with indices `(i, j)`, `measured_value=d` and `expected_range=">= 0.50 A"`, sorted by `(i, j)`, subject to the 50-per-code cap and `REPORT_TRUNCATED` (R11). A collapsed 10⁴-atom geometry completes within the lane limits.
- **US4 (P0).** As a user, I want an impossible `(charge, multiplicity)` to fail with a fixed code. *Acceptance:* with `n_e = sum(Z) - charge`, one `CHARGE_MULTIPLICITY_MISMATCH` ERROR is emitted when `n_e < 0`, when `(n_e - (mult - 1))` is odd, or when `mult - 1 > n_e`. H2O with mult 2 fails; CH3 with mult 2 passes; O2 with mult 3 passes. Tier 2 still runs when this is the only Tier 1 error (R7).
- **US5 (P0).** As an organic chemist, I want over-bonded atoms and metals flagged under `organic`. *Acceptance:* `VALENCE_EXCEEDED` follows R5: a WARNING between the neutral and charged maxima, and an ERROR above the charged maximum for heavy atoms. An H above its maximum under `bonds="infer"` is a WARNING only. B2H6 gives no ERROR. A metal in the asset gives one `METAL_IN_ORGANIC_PROFILE` WARNING.
- **US6 (P0).** As an organometallic chemist, I want ferrocene and (η6-C6H6)Cr(CO)3 to pass `organometallic`. *Acceptance:* metal contacts are left out of the ligand atoms' valence, and metals get no valence check. Coordination is counted in haptic sites (R13). `COORDINATION_IMPLAUSIBLE` is a WARNING only above 12 sites. Both fixtures give no errors and no warnings.
- **US7 (P0).** As a TS modeller, I want declared partial bonds allowed under `ts_guess`. *Acceptance:* `active_bonds` is required and non-empty under `ts_guess`, and refused under the other profiles (R7). Each active pair with `d` outside `active_bond_range` (default `(1.40, 2.60)`, inclusive) gives an `ACTIVE_BOND_OUT_OF_RANGE` ERROR. Active pairs are excluded from the valence counts and the clash check, and valence and clash findings are WARNINGs only. An SN2-like TS, a Diels-Alder-like TS and an H-transfer TS (with the caller range `(1.10, 2.60)`; R12) pass.
- **US8 (P0).** As a caller, I want `diff_topology` to say `IDENTICAL_INDEXED` when nothing changed. *Acceptance:* R15: the same element sequence, the same edge set and (under `bonds="asset"`) orders equal as floats, with the same charge and multiplicity, give `tier="IDENTICAL_INDEXED"`, severity INFO and `permutation_map=None`. A pure methyl rotation of ethane is `IDENTICAL_INDEXED` (T-1 A).
- **US9 (P0).** As a caller, I want equivalent swaps classified `EQUIVALENT_RELABELED`, with the map. *Acceptance:* the cyclopentane H swap (an H of C1 and an H of C2 trade carbons) and the ethane methyl exchange (an H of C1 and an H of C2 trade carbons; T-1 A) give `EQUIVALENT_RELABELED` with severity WARNING and a full `permutation_map`. Applying it to `before`'s graph gives exactly `after`'s graph, and every moved atom is H or degree-1 (R4). The result also carries `permutation` (an `IndexPermutation`; R16), `moved_atoms`, one `ATOMS_RELABELED` payload and a moiety note. An engine reorder of a whole molecule (element sequences differ by index) is also `EQUIVALENT_RELABELED`, and there heavy atoms may move.
- **US10 (P0).** As a caller, I want real chemistry flagged. *Acceptance:* glycine's proton transfer (H from O to N) is `CHEMICALLY_CHANGED`, ERROR, with the O–H pair in `broken_bonds`, the N–H pair in `formed_bonds`, and `offending_atom_indices` holding both pairs' atoms. A degenerate heavy-atom rearrangement at equal element order (semibullvalene-like Cope) is `CHEMICALLY_CHANGED` with its index-level bonds (R4). A lost fragment adds `FRAGMENT_COUNT_CHANGED`. A changed composition, and a changed charge or multiplicity, each have their own code and the short-circuits of R10.
- **US11 (P0).** As a caller, I want the diff and the key to be deterministic and bounded. *Acceptance:* the same inputs always give the same result, `permutation_map` included. One step is one candidate individualisation tried (R1). The search stops at `search_budget` (default 1,000,000) with `ChemKitError(TOPOLOGY_SEARCH_LIMIT)`, never a guessed tier or key.
- **US12 (P1).** As a RxnCat or TSOpt maintainer, I want an exact graph key. *Acceptance:* `graph_key(asset)` is `"ck1:" + 64 hex`. It is equal for isomorphic graphs (same elements and orders, same charge and multiplicity when `with_state=True`) under any atom order, and it differs otherwise (R1, R9). It returns within the default budget for neopentane, a C20 alkane, the 1,000-atom alkane and C60. Decalin and bicyclopentyl (1-WL-equivalent, not isomorphic) get different keys. A pinned-key test guards `ck1`.
- **US13 (P1).** As a TS modeller, I want an inverted centre caught. *Acceptance:* R3: a judged tetrahedral centre whose signed volume flips under every admissible `π` gives `CHEMICALLY_CHANGED` with `STEREO_INVERTED`. An enantiomer pair is `CHEMICALLY_CHANGED`. A meso compound relabelled through its mirror automorphism is not `CHEMICALLY_CHANGED`. A near-planar centre is listed in `stereo_unjudged`.
- **US14 (P0).** As a caller, I want to choose which bonds the checks use. *Acceptance:* `preflight`, `diff_topology` and `graph_key` take `bonds="infer"` (the default) or `"asset"`, plus `rule` and `scale` for `infer_bonds`. The report and the diff result name the bond source (`"asset"` or the rule name). `bonds="asset"` on an asset with more than one atom and no bonds raises `INVALID_VALIDATION_INPUT` (R8).
- **US15 (P1).** As an organic chemist, I want close non-bonded contacts flagged (Q-1). *Acceptance:* `VDW_CLASH` is a WARNING for pairs three or more bonds apart with `d < 0.70 (vdw_i + vdw_j)`, with R13's exclusions. An element with no vdW row gives one `MISSING_ELEMENT_DATA` WARNING and is skipped. Droppable: if TJ answers Q-1 C, or the lead drops slice 08, the README records the handoff's vdW clause as unmet.
- **US16 (P0).** As a maintainer, I want element data checked per `(quantity, source)` so that a new quantity cannot break covalent radii. *Acceptance:* R2: range, unit and completeness are looked up per `(quantity, source)`. Every quantity gets the exactly-one-default check. A synthetic vdW-like row at 3.4 Å loads under a test-registered rule, and a covalent row at 3.4 Å still fails with `INVALID_ELEMENT_DATA`. Every existing `covalent_radius` and `infer_bonds` result is unchanged.

## 5. Technical Specifications

### 5.1 Resolutions (one per red-team finding, and the lead's rulings)

| R | Finding | Status | Resolution |
|---|---|---|---|
| R1 | RT-01 (critical), Q-5 | resolved (lead: Q-5 A, RT-01 a must) | **One engine, individualisation-refinement, from the paper only.** Algorithm reference: McKay B. D., Piperno A., "Practical graph isomorphism, II", *J. Symb. Comput.* 60 (2014) 94-112 (doi 10.1016/j.jsc.2013.09.003). Only the paper is read, never code from nauty, Traces, bliss, saucy, networkx or RDKit, or a page that reproduces it. **Vertex labels:** the initial colour is `(Z, sorted tuple of incident orders)`. **Refinement:** equitable-partition refinement (1-WL on the partition, counting neighbours per colour cell with the bond order as part of the count key), run after the initial colouring and after **every** individualisation. **Twin reduction:** vertices in the same cell with the same closed or open neighbourhood, and the same incident orders (the H of one CH3/CH2, or the two O of a nitro drawn symmetric), are interchangeable. The search branches on one representative per twin class, and the canonical form orders twins by a fixed rule (ascending input index within the class after the rest is fixed). **Target cell:** the first smallest non-singleton cell in cell order. **Canonical labelling (`graph_key`):** the leaf whose serialisation (R9) is lexicographically smallest. **Automorphism pruning:** when two leaves give the same serialisation, the automorphism between them is recorded, and at each node the branches in one orbit of the stored automorphisms that fix the current path are explored once. **Diff search:** joint refinement of `before` and `after` together (the colours are comparable, and a histogram mismatch ends the search at once). It is identity-first: for each target cell, candidates are tried with `π(v) = v` first, then in increasing index, with refinement after each individualisation. It uses the same twin reduction and accepts the first complete, consistent `π` that satisfies the admissibility predicate (R3, R4). **Step:** one candidate individualisation tried, on either side. `graph_key` and `diff_topology` count the same way. **Budget:** `search_budget` (default 1,000,000, `>= 1`, an `int` and not a bool) is checked before each step. On exhaustion, `ChemKitError(TOPOLOGY_SEARCH_LIMIT)` with the steps used in `measured_value`. **Gates (slice 05 proof, through the lane, under 60 s and 300 MB each):** `graph_key` returns, without raising, within the default budget for neopentane, a C20 n-alkane, the 1,000-atom n-alkane (C333H668, 1,001 atoms) and C60. The steps used and the wall time are recorded. Decalin vs bicyclopentyl gives different keys, and `diff_topology` (slice 06) gives `CHEMICALLY_CHANGED` for them. **Stop rule:** if any gate fails, the builder stops and reports to the lead (a replan under R14 of the framework). The budget default is not raised, and the claim is not narrowed silently. |
| R2 | RT-02 (high) | resolved (lead) | **Element data keyed by `(quantity, source)`; slice 04, before any vdW row.** `_parse_table` checks each row's value against a rule looked up by `(quantity, source)`: value range, unit and completeness range (`last_z`, gap-free from Z 1). Covalent rows keep `(0.2, 2.7)` Å, `angstrom`, `cordero2008` 1-96 and `pyykko2009` 1-118, so their behaviour is bit-for-bit unchanged. A row whose `(quantity, source)` has no rule is `INVALID_ELEMENT_DATA` naming the line. The exactly-one-default check applies to every quantity (this closes the 0.3.1 nit). Completeness is checked per registered `(quantity, source)`. The registry of sources gains a quantity per source, so a vdW source registered later never needs a covalent range. The loader stays lazy and cached (ADR-0008), and every fault names its line or its `(quantity, source, z)`. The public `ELEMENT_DATA_SOURCES` keeps its keys and values. **Tests:** every existing `tests/test_core_elements.py` and `tests/test_bond_rules*.py` test passes unchanged. `_parse_table` on synthetic CSV text, with a test-registered `(vdw_radius, test_src)` rule `(1.0, 4.0)`, loads a 3.4 Å row, while a `covalent_radius` row at 3.4 Å fails with `INVALID_ELEMENT_DATA`. A second default row for a non-covalent quantity fails, and so does a gap in a registered non-covalent range. **Slice 08** adds the real vdW rule (range bracketing the named source's own minimum and maximum, stated in its proof) and its rows. `vdw_radius(element, *, source=<Q-1 id>, variant=None)` mirrors `covalent_radius`'s lookup matrix (release-0.3.1 R10). A private non-raising lookup serves preflight. |
| R3 | RT-03 (high), Q-3 | resolved (lead: Q-3 A, droppable slice 07) | **Chirality is compared under `π`.** The judged centres are `stereocentres()` of `before`'s graph (slice 07 builds a `BondGraph` with no protected edges). For a centre `c` with neighbours `n1<n2<n3<n4` in `before`: `V_before = det[u1, u2, u3]`, where `u_k` is the unit vector from `c` to `n_k` in `before`. `V_after(π) = det[u'1, u'2, u'3]`, where `u'_k` is the unit vector from `π(c)` to `π(n_k)` in `after`. A centre is judged only when `|V_before| >= 0.2` and `|V_after(π)| >= 0.2` (an ideal tetrahedron gives about 0.77); otherwise it goes to `stereo_unjudged` (sorted `before` indices). `π` **inverts** `c` when the signs differ. **Stereo is judged up to graph symmetry, after the tier's `π` is fixed** (resolver fix of an R3/R4 collision found at batch 2: R4 pins the heavy atoms at equal element order, so a meso mirror relabel could never find a non-inverting `π`, against the lead's Q-3 ruling that meso/C2 relabels must not come out CHEMICALLY_CHANGED). (a) The tier's `π` comes from R4's pinned search (identity for `IDENTICAL_INDEXED`), and stereo plays no part in it. (b) Slice 06's hook then asks whether some automorphism `σ` of `after`'s graph, **unpinned** (R4 governs bond changes, not stereo), makes `σ∘π` invert none of the centres judged under `π`. The search is `find_isomorphism(g_after, g_after, pinned=(), admissible=<no judged centre inverted>, budget=<the call's remaining budget>)`, with the identity tried first. (c) If such a `σ` exists, there is no stereo finding, and the tier and `permutation_map` stay those of `π`: the meso relabel at equal order stays `IDENTICAL_INDEXED`, and `σ` is not reported. (d) If none exists, the result is `CHEMICALLY_CHANGED`/ERROR with one `STEREO_INVERTED` payload per centre that `π` inverts. `offending_atom_indices` holds those centres, and `permutation_map` is `None`. An automorphism-equivalent configuration is the same stereoisomer, so (c) hides no real inversion, within `stereocentres()`' 1-WL limits. **Tests:** (R)- vs (S)-CHFClBr built by reflection is `CHEMICALLY_CHANGED`. A meso 1,2-dichloro-1,2-difluoroethane-like construction relabelled through its mirror automorphism is not `CHEMICALLY_CHANGED`. A pure atom reorder of a chiral molecule keeps its tier. A flattened centre (`|V| < 0.2`) goes to `stereo_unjudged`. **If slice 07 is dropped:** `stereo_unjudged == ()`, no stereo code is emitted, and the README says inversion is not detected. |
| R4 | RT-04 (high) | resolved (lead: RT-04 A; T-2 to TJ) | **At equal element order, only terminal atoms may move.** When `before` and `after` have equal element sequences by index, an admissible `π` moves only atoms that are H or have degree 1 in `before`'s graph. Every other atom is pinned (`π(v) = v`), and the search pins them before it starts. When the element sequences differ by index (an engine reorder), any isomorphism is admissible. If no admissible `π` exists and the element sequences are equal, the result is `CHEMICALLY_CHANGED` with the index-level `broken_bonds`, `formed_bonds` and `changed_orders`, which are reported even when the graphs happen to be isomorphic through a heavy-atom automorphism (the semibullvalene case). §5.6 is updated to match. |
| R5 | RT-05 (high), Q-2 | resolved (lead: Q-2 A) | **The project's own valence table, two limits, H never an ERROR under inference.** `_valence.py` holds one table: (neutral maximum, charged maximum) for H 1/1, B 3/4, C 4/4, N 3/4, O 2/3, F 1/1, Si 4/4, P 5/6, S 6/6, Cl 1/4, Br 1/5, I 1/7. Provenance string in the module docstring and the README: "ChemKit's own table, textbook valences, no dataset copied". Other elements are not checked, and no warning is given for them (they are out of the table by design, not missing data). **Count:** the sum of bond orders over counted bonds. With `bonds="infer"` this is the neighbour count. Bonds to `METAL_Z` atoms are not counted for non-metal atoms under `organometallic` and `ts_guess`, and active pairs are not counted under `ts_guess`. Metals get no valence check. **Severity:** count above the neutral maximum and no higher than the charged maximum: WARNING. Above the charged maximum: ERROR for heavy atoms under `organic` and `organometallic`. For H under `bonds="infer"` it is always a WARNING (a bridging H or an inference-made contact proves no fault; B2H6 passes). Under `ts_guess` every valence finding is a WARNING. Under `bonds="asset"`, a nitro group drawn as N(=O)=O (count 5 > 4) is an ERROR by design, and the README says to draw it charge-separated. **Fixtures:** B2H6, glycine neutral and zwitterion, a congested molecule with a 1.77 Å C···C contact (the v0.3.0 field note), a pentavalent-carbon construction (ERROR), and NH4+ (count 4: above the neutral maximum 3 and within the charged maximum 4, so one WARNING and no ERROR). The tests pin these outcomes. |
| R6 | RT-06 (medium), Q-4 | resolved (lead: Q-4 A; T-1 to TJ) | **Graph-only tiers.** The handoff's "methyl H-swap" fixture is an H exchanged between ethane's two methyls (`EQUIVALENT_RELABELED`). A pure 120° methyl rotation is `IDENTICAL_INDEXED`, and it is tested as such. The reinterpretation is written plainly in this SPEC, in the README's diff section and in the CHANGELOG `[0.4.0]` entry, with T-1 named as TJ's to confirm. |
| R7 | RT-07 (medium), M3 | resolved | **What raises and what is reported.** `preflight` works in this order. (1) Argument checks that need no atom count **raise** `INVALID_VALIDATION_INPUT`: `profile` not in `PROFILES`; `bonds` not `"infer"`/`"asset"`; `rule` not a `BOND_RULES` key (checked here, so `infer_bonds`' own `INVALID_GEOMETRY_INPUT` never surfaces); `scale` not `None` and not a positive finite real; `active_bond_range` not two finite reals with `0 < lo <= hi`; `active_bonds` not a sequence of integer pairs, with `i == j`, or with duplicates (in either order); `active_bonds` empty under `ts_guess` or non-empty elsewhere; `asset` neither a `ChemicalAsset` nor a `Mapping`. (2) For a mapping, `ChemicalAsset.model_validate(mapping)`. A `ChemKitError` from construction is **reported** as the only error: `EMPTY_ASSET`, `NON_FINITE_COORDINATE`, `LENGTH_MISMATCH`, `SYMBOL_NUMBER_MISMATCH`, `INVALID_ELEMENT`, `INVALID_CHARGE`, `INVALID_MULTIPLICITY` and `INVALID_BOND` (the structure the caller asks about is bad, whatever the code). The report then has `tiers_run == (1,)` and `bond_source is None`, and stops. A `pydantic.ValidationError` (a type fault) **raises** `ChemKitError(INVALID_VALIDATION_INPUT)`, chained, with pydantic's first error in the message. (3) After construction, an `active_bonds` index outside `0..n-1` **raises** `INVALID_ATOM_INDEX` with the offending indices. When construction failed, step (3) is skipped (n is unknown), and the report carries the construction fault. (4) Tier 1 on the asset: `NUCLEAR_CLASH`, then `CHARGE_MULTIPLICITY_MISMATCH`. (5) **RT-17:** Tier 2 runs unless there was a construction fault or at least one `NUCLEAR_CLASH`. A parity-only failure still gets Tier 2. **`diff_topology` and `graph_key`** accept `ChemicalAsset` only (anything else raises `INVALID_VALIDATION_INPUT`), with the same `bonds`/`rule`/`scale`/`search_budget` checks. **M3:** `ChemKitError(x)` with a positional `x` that is not an `ErrorPayload` raises `TypeError` (the same class as the payload-plus-keywords branch). `ChemKitError()` with neither keeps raising pydantic's `ValidationError` from `ErrorPayload(**{})`, as today. |
| R8 | RT-08 (medium) | resolved | `bonds="asset"` on an asset with more than one atom and an empty `bonds` tuple raises `INVALID_VALIDATION_INPUT` ("asset carries no bonds; use bonds='infer'"), in `preflight` (after construction, as a step-3 check), in `diff_topology` (for either side) and in `graph_key`. A one-atom asset with no bonds is valid. |
| R9 | RT-09 (medium) | resolved | **What `graph_key` hashes.** `graph_key(asset, *, bonds="infer", rule="cordero_scaled", scale=None, with_state=True, search_budget=1_000_000)`. The key is `"ck1:" + sha256(s).hexdigest()`, where `s` is the UTF-8 string `ck1|n=<n>|z=<Z of canonical vertex 0>,<...>|e=<ci>-<cj>:<format(order, ".6g")>;...|state=<charge>,<multiplicity>`. Edges are listed with `ci < cj` in canonical indices, sorted. The `state` part is present only when `with_state=True`, and otherwise reads `state=-`. The bond source is **not** in the key. The key is of the graph that the chosen source gives, so the same molecule keyed from inferred bonds and from supplied orders may differ, and the README says so. Any change to `s` bumps the prefix. A pinned-key test over the fixture set (slice 05) guards `ck1`. |
| R10 | RT-10 (medium) | resolved | **The diff's order and short-circuits.** (1) Composition: a different atom count or element multiset gives `COMPOSITION_CHANGED` and **returns at once**: `CHEMICALLY_CHANGED`/ERROR, every bond and atom list empty, `graph_compared=False`, and the charge-state payload added if that differs too. (2) Charge state: a different `charge` or `multiplicity` adds `CHARGE_STATE_CHANGED`, and the diff **continues**. The tier is forced to `CHEMICALLY_CHANGED`/ERROR, and the graph findings are still reported, so a multiplicity-only change on an identical graph is `CHEMICALLY_CHANGED` with `CHARGE_STATE_CHANGED` as its only issue. (3) Graphs from one bond source (R8 checks). (4) The identical-indexed test (R15). (5) Stereo on identity, then the search with the admissibility predicate (R3, R4). (6) Index-level change lists when the element sequences are equal and no admissible `π` exists. With element sequences unequal and no isomorphism: `TOPOLOGY_CHANGED`, empty bond lists, and a message that says why. (7) `FRAGMENT_COUNT_CHANGED` (ERROR) is added whenever the connected-component counts differ, in addition to the bond codes. `TopologyDiffResult` gains `graph_compared: bool` (False only after step 1). `permutation_map` is non-`None` only for `EQUIVALENT_RELABELED`. |
| R11 | RT-11 (medium) | resolved | **The cap bounds the work as well as the report.** Pair checks (`NUCLEAR_CLASH`, and `VDW_CLASH` in slice 08) run in row blocks over numpy arrays, as `infer_bonds` does. Per block they count the hits and keep only the candidates that can still be among the first 50 in `(i, j)` order. Payloads are built only for those 50. If the total exceeds 50, one `REPORT_TRUNCATED` INFO payload gives the omitted count in `measured_value` and names the code in its message. **Test:** 10⁴ atoms at one point (about 5·10⁷ clashing pairs) returns `passed=False` with 50 `NUCLEAR_CLASH` payloads and a `REPORT_TRUNCATED` of 49,994,950, and the proof records the run's time and `tracemalloc` peak (under the lane's 60 s and 300 MB). |
| R12 | RT-12 (medium), RT-13 (low) | resolved | **RT-12:** §6's valence-typing rule now reads "before TJ answers Q-2 or the lead rules its default". The lead ruled Q-2 A on 01-01, so slice 03 types R5's table. **RT-13:** the handoff's default `active_bond_range=(1.40, 2.60)` stays. The README says that H-transfer TS guesses need a caller range such as `(1.10, 2.60)`, and slice 02 adds an H-transfer fixture (X···H about 1.25 Å) run with that range. |
| R13 | draft §5.1 items 12-13, RT-17 | resolved | **Haptic sites** (slice 02): a metal's sites are the connected components of its contact atoms in the graph with every `METAL_Z` atom removed. A metal–metal bond counts as 1 site per partner metal. An η5-Cp is 1 site, and a chelate's two unbonded donors are 2. Above 12 sites: `COORDINATION_IMPLAUSIBLE` WARNING. **vdW exclusions** (slice 08): pairs at hop distance 1 or 2 are skipped (via `hop_distance`), and so are active pairs and, under `organometallic` and `ts_guess`, any pair that contains a metal. **RT-17 (flicker):** the README's limits list the inferred M–L edge flicker (a slipped Cp drops one Fe–C edge and the diff reports `BOND_BROKEN`) next to the 1.77 Å C···C note, and point organometallic callers to `bonds="asset"`. |
| R14 | RT-14 (low) | resolved | No home path in any tracked file. The plan of record is cited as "the takeover plan of record (untracked, held by the lead)". The host lane is named `hacf-host.py job run`, and the sibling repositories as `$ETA_TSOPT_REPO`/`$ETA_RXNCAT_REPO`. |
| R15 | RT-15 (low) | resolved | `IDENTICAL_INDEXED` means equal element sequences, equal `(i, j)` edge sets, equal charge and multiplicity, and, under `bonds="asset"`, equal orders by exact float equality (`==`). Under `bonds="infer"` every order is 1.0, so the edge set decides. `changed_orders` is populated only under `"asset"`. |
| R16 | RT-16 (low), fixture provenance | resolved | **RT-16:** `TopologyDiffResult.permutation_map` stays a `FrozenMap[int, int]` (old → new), the handoff's name. A read-only property `permutation` returns `IndexPermutation.from_mapping(permutation_map)` (or `None`), and the README shows reordering `after` with it. **Fixtures:** every geometry is built in code (`tests/_geometry_builders.py` and a new `tests/_validator_fixtures.py`) from construction parameters the project chooses: round bond lengths inside the inference window, idealised angles. They are not experimental values, no source is cited for them, and nothing is copied from Eta-TSOpt, Eta-RxnCat or any SI. |
| R17 | draft §5.5, §3 ruff note | resolved | **ruff** (slice 09) goes in the `dev` dependency group. Licence first: read its `License-Expression`/`License` field and its LICENSE file, **including the bundled third-party notice** for the crates in its wheel, before anything else. Record package, version, licence and how it was read in the slice proof. Any entry in the bundled notice outside the safe list stops the slice, and the lead asks TJ by letter. The licence gate's allow-list does not widen. Then run `ruff check` on the files this mission touched and fix what it reports. Reports in other files go to NOTES. |
| R18 | draft §5.2, red-team couplings | resolved | **Test couplings that move, and only these:** `tests/test_core_asset.py::test_error_code_list_is_pinned_and_value_equals_name` (28 → 28 + the new codes, with `_EXPECTED_CODES` extended; slice 01). `tests/test_core_asset.py::test_public_exports_match_on_both_levels` (the top-level `__all__` gains the seven validators names and `__version__ == "0.4.0"`; slice 09). **The top level gains names; `eta_chemkit.core.__all__` does not**: the test is amended to compare `core.__all__` with the old set and `eta_chemkit.__all__` with the old set plus the validators names. `import eta_chemkit` already imports `core` only. Importing `validators` pulls in `geom`, so the v0.3.0 invariant "`import eta_chemkit` does not import `eta_chemkit.geom`" (`test_geom_transforms.py::test_geom_package_exports_and_is_not_imported_by_the_top_level`) would break with a top-level re-export. Therefore slice 09 re-exports lazily: a module `__getattr__` in `eta_chemkit/__init__.py` resolves the seven names on first access. The invariant test stays unchanged, and a new test asserts that the names resolve. Any other v0.3.1 test that changes is a stop, reported to the lead with the reason. |

**New `ErrorCode` members** (all registered in slice 01; each value equals its name): `INVALID_VALIDATION_INPUT`, `NUCLEAR_CLASH`, `CHARGE_MULTIPLICITY_MISMATCH`, `REPORT_TRUNCATED`, `VALENCE_EXCEEDED`, `VDW_CLASH`, `METAL_IN_ORGANIC_PROFILE`, `COORDINATION_IMPLAUSIBLE`, `ACTIVE_BOND_OUT_OF_RANGE`, `ATOMS_RELABELED`, `BOND_BROKEN`, `BOND_FORMED`, `BOND_ORDER_CHANGED`, `TOPOLOGY_CHANGED`, `COMPOSITION_CHANGED`, `CHARGE_STATE_CHANGED`, `FRAGMENT_COUNT_CHANGED`, `STEREO_INVERTED` and `TOPOLOGY_SEARCH_LIMIT`. That is 19 new codes, 47 in all. `VDW_CLASH` and `STEREO_INVERTED` are registered even if slices 08 and 07 are dropped, and the README says when each is emitted. `MISSING_ELEMENT_DATA` is reused as a preflight WARNING (once per element) only by slice 08.

### 5.2 Blast radius

`python3 .agents/scripts/hyper_ledger.py impact --files src/eta_chemkit/core/errors.py,src/eta_chemkit/core/elements.py,src/eta_chemkit/__init__.py,src/eta_chemkit/geom/_graph.py,src/eta_chemkit/geom/mapping.py`:
- nodes `core`, `elements`, `errors`, `eta_chemkit`, `geom`, `graph`, `mapping`;
- blast radius `alignment`, `asset`, `core`, `elements`, `errors`, `eta_chemkit`, `geom`, `graph`, `io_xyz`, `mapping`, `permutations`, `ring_scan`, `transforms`, `zmatrix`; unmapped none.

**Changed:** `errors` (codes, M3), `elements` (R2 loader; slice 08 `vdw_radius`), `eta_chemkit` (slice 09 lazy exports, version).
**Read only:** `mapping` (`infer_bonds`, `BOND_RULES`), `graph` (`METAL_Z`, `hop_distance`, `stereocentres`, `BondGraph`), `asset`, `permutations`.
**New:** a `validators` node (`src/eta_chemkit/validators/*.py` and its tests), parent `eta_chemkit`, added through `hyper_ledger.py ensure-node` by slice 01's builder.
**Direction:** `validators -> geom -> core`. `geom` and `core` never import `validators`.
**Couplings:** R18; `tests/test_core_elements.py` and `tests/test_bond_rules*.py` (R2, unchanged); the licence gate (`uv.lock`, ruff).

### 5.3 Execution checklist (slice order)

1. **01-validation-core.** The 19 codes and M3. The `validators` package with `ValidationReport`, `PROFILES`, the R7 input contract, Tier 1 (R7 construction capture, `NUCLEAR_CLASH` with R11's blocked counting, parity), the per-code cap and `REPORT_TRUNCATED`, `tiers_run`, and the RT-17 gate. Tier 2 is an empty hook.
2. **02-profiles-structure.** `bonds`/`rule`/`scale` (US14, R8), `METAL_IN_ORGANIC_PROFILE`, haptic sites and `COORDINATION_IMPLAUSIBLE` (R13), and the `ts_guess` contract with `ACTIVE_BOND_OUT_OF_RANGE` (R7, R12). Fixtures: ferrocene, (η6-C6H6)Cr(CO)3, SN2-like, Diels-Alder-like and H-transfer TS.
3. **03-valence.** `_valence.py` and `VALENCE_EXCEEDED` per R5.
4. **04-element-data-quantities.** R2's loader by `(quantity, source)`, with no vdW value.
5. **05-graph-engine.** `_isomorphism.py` per R1 and `graph_key` per R9, with R1's gates.
6. **06-topology-diff.** `diff_topology`, `TopologyDiffResult`, `TIERS` per R4, R6, R10, R15, R16, with the stereo admissibility hook. Depends on 05.
7. **07-stereo** (droppable). R3 on 06's hook.
8. **08-vdw-clash** (droppable, waits on Q-1). It starts only with TJ's Q-1 letter relayed by the lead, and the PDF at the exact path he names. Adds the vdW rule and rows, `SOURCES.yml`, `vdw_radius`, and `VDW_CLASH` per R13 and R11. No other slice depends on it.
9. **09-release.** Lazy top-level exports (R18), `__version__ = "0.4.0"`, README, CHANGELOG `[0.4.0]` (R6's reinterpretation, R4's rule, the limits of R13 and R12), the Living Master Plan working copy, and ruff (R17). It runs after 01-07 are audited. Slice 08 is in or out by the lead's call, and the README records whichever it is. It has no `depends_on` on 08.

### 5.4 Contracts

```python
# eta_chemkit.validators
PROFILES: tuple[str, ...] = ("organic", "organometallic", "ts_guess")
TIERS: tuple[str, ...] = ("IDENTICAL_INDEXED", "EQUIVALENT_RELABELED", "CHEMICALLY_CHANGED")

class ValidationReport(FrozenModel):
    passed: bool                              # == (len(errors) == 0)
    profile: str                              # one of PROFILES
    errors: tuple[ErrorPayload, ...]          # severity "ERROR" only, in the fixed check order, each code sorted by indices
    warnings: tuple[ErrorPayload, ...]        # severity "WARNING" or "INFO", same ordering
    tiers_run: tuple[int, ...]                # (1,) or (1, 2)
    bond_source: str | None                   # "asset", a BOND_RULES key, or None if Tier 2 did not run

def preflight(
    asset: ChemicalAsset | Mapping[str, Any],
    profile: str = "organic",
    *,
    active_bonds: Sequence[tuple[int, int]] = (),
    active_bond_range: tuple[float, float] = (1.40, 2.60),
    bonds: Literal["infer", "asset"] = "infer",
    rule: str = "cordero_scaled",
    scale: float | None = None,
) -> ValidationReport: ...

class TopologyDiffResult(FrozenModel):
    tier: str                                 # one of TIERS
    severity: Literal["INFO", "WARNING", "ERROR"]   # INFO / WARNING / ERROR by tier
    permutation_map: FrozenMap[int, int] | None     # full old -> new; EQUIVALENT_RELABELED only
    moved_atoms: tuple[int, ...]              # old indices with pi(i) != i, sorted
    moiety_note: str | None                   # e.g. "H 6 (on C 1) <-> H 9 (on C 2): equivalent sites"
    broken_bonds: tuple[tuple[int, int], ...] # sorted, index-level (R4, R10)
    formed_bonds: tuple[tuple[int, int], ...]
    changed_orders: tuple[tuple[int, int, float, float], ...]   # (i, j, before, after); "asset" only
    offending_atom_indices: tuple[int, ...]   # sorted union of atoms in the above and stereo findings
    issues: tuple[ErrorPayload, ...]          # coded reasons, sorted by (code, indices)
    stereo_unjudged: tuple[int, ...]          # R3; () when slice 07 is absent
    graph_compared: bool                      # False only after COMPOSITION_CHANGED (R10)
    bond_source: str
    @property
    def permutation(self) -> IndexPermutation | None: ...   # R16

def diff_topology(
    before: ChemicalAsset, after: ChemicalAsset, *,
    bonds: Literal["infer", "asset"] = "infer",
    rule: str = "cordero_scaled", scale: float | None = None,
    search_budget: int = 1_000_000,
) -> TopologyDiffResult: ...

def graph_key(
    asset: ChemicalAsset, *,
    bonds: Literal["infer", "asset"] = "infer",
    rule: str = "cordero_scaled", scale: float | None = None,
    with_state: bool = True,
    search_budget: int = 1_000_000,
) -> str: ...                                  # "ck1:" + 64 lowercase hex (R9)

# eta_chemkit.core.elements (slice 08 only)
def vdw_radius(element: str | int, *, source: str = "<Q-1 source id>", variant: str | None = None) -> float: ...
```

`errors` and `warnings` are tuples, not the handoff's `list[ErrorPayload]`, because ChemKit models are values (ADR-0002). The README states this deviation.

**Fixed check order in preflight:** arguments (raise) → construction (report) → index checks (raise) → `NUCLEAR_CLASH` → `CHARGE_MULTIPLICITY_MISMATCH` → (R7 step 5 gate) graph → `METAL_IN_ORGANIC_PROFILE` → `ACTIVE_BOND_OUT_OF_RANGE` → `VALENCE_EXCEEDED` → `COORDINATION_IMPLAUSIBLE` → `VDW_CLASH` → `MISSING_ELEMENT_DATA` → `REPORT_TRUNCATED`.

**Fixed order in the diff:** R10.

### 5.5 Dependencies and licence checks

- **Runtime:** none new (pydantic, numpy). No RDKit or networkx under `src/`. A test asserts that no module under `src/eta_chemkit/validators/` imports either (AST scan).
- **Dev:** `ruff` (R17).
- **Papers:** McKay & Piperno 2014 (R1), the algorithm only. The DOI is confirmed from the article's landing page or Crossref header. The builder reads the paper; no implementation is read.
- **Data:** the R5 valence table (project's own, in code). vdW rows only with Q-1 (slice 08), registered in `SOURCES.yml` with the DOI, a per-row table locator and TJ's ruling row. No other element data.
- **Inputs (read-only, for §5.6 only):** Eta-TSOpt `850498b` `library/matcher.py` (signature and docstring of `diff_reactant_product`) and Eta-RxnCat `cb3c6ea` `orchestrator/topology_audit.py` (module docstring and signatures). Both MIT (TJ). No slice needs to read them again.

| Item | Version / ref | Licence | How read |
|---|---|---|---|
| Eta-TSOpt | `850498b` | MIT (TJ) | `git show HEAD:LICENSE` (architect) |
| Eta-RxnCat | `cb3c6ea` | MIT (TJ) | `git show HEAD:LICENSE` (architect) |
| ruff | as resolved by slice 09 | **to be recorded by slice 09** (expected MIT; the bundled notice included) | R17 |
| McKay & Piperno 2014 | J. Symb. Comput. 60, 94-112 | paper (algorithm, no code) | landing page / header by slice 05 |
| vdW source | per TJ's Q-1 letter | facts with citation | slice 08, at TJ's exact path |

### 5.6 Adoption note for Eta-TSOpt and Eta-RxnCat (record only; no change there)

- RxnCat's `same_chemistry` accepts any H permutation that keeps the heavy-atom bonds by index and the H count on every heavy atom. ChemKit's `EQUIVALENT_RELABELED` at equal element order (R4) lets only H and degree-1 atoms move, and the whole `π` must be a graph isomorphism. That is close to `same_chemistry`, and stricter where an H swap is not an isomorphism (an H moved between non-equivalent sites with the same heavy-atom H counts). Only for an engine reorder (element sequences differ by index) may heavy atoms permute. Adoption must choose one rule per call site.
- TSOpt's `diff_reactant_product` diffs on one atom order and derives coupled angle and dihedral keys. ChemKit's `broken_bonds`/`formed_bonds` give the bond part. The descriptor keys stay in TSOpt.

## 6. Negative Constraints

- **DO NOT** import RDKit, networkx or any new runtime dependency under `src/`.
- **DO NOT** read nauty, Traces, bliss, saucy, networkx or RDKit canonicalisation or isomorphism source, or any page that reproduces it. The algorithm comes from McKay & Piperno 2014 (R1).
- **DO NOT** type a vdW radius before TJ's Q-1 letter, or from any source but the one he names, read at his exact path. **DO NOT** type a valence value before TJ answers Q-2 or the lead rules its default. The lead ruled Q-2 A on 01-01, so R5's table is the only one.
- **DO NOT** let `preflight` raise for a chemistry fault, let a `pydantic.ValidationError` escape it, or fall back silently to another bond rule.
- **DO NOT** return a tier or a key after the budget is exhausted, or raise the default budget to make a gate pass (R1's stop rule).
- **DO NOT** compare a supplied graph with an inferred one inside one call.
- **DO NOT** make any slice other than 08 depend on vdW data or on Q-1.
- **DO NOT** import `eta_chemkit.geom` or `validators` at `import eta_chemkit` time (R18).
- **DO NOT** inspect an `Eta_Scripts` folder, OIN-SMILES or any `oin-*` path, Eta-TSOpt's held-out data, `benchmarks/sets/**` or Transition1x-derived data. Change nothing in Eta-TSOpt or Eta-RxnCat.
- **DO NOT** read `spec/archive/` or `tests/candidate_outputs/`. Write no novel output anywhere but `tests/candidate_outputs/` through the project's generator, and never promote one.
- **DO NOT** run tests or timings outside the host heavy-job lane (`hacf-host.py job run`; the standing grant covers measured runs under 60 s and 300 MB), use a GPU, or put home paths or hostnames in tracked files.
- **DO NOT** hand-write a slice proof. Proofs are written through `python3 .agents/scripts/hyper_spec.py proof` (v0.3.1's close lint failed on hand-written proofs).
- **DO NOT** edit `docs/handoff/`, or amend a v0.3.1 test beyond R18's list.

## 7. Risks & Mitigation

| Risk | Mitigation |
|---|---|
| The engine is exponential on real molecules (RT-01) | R1: twin reduction, refinement after every individualisation, orbit pruning; gates on neopentane, C20, the 1,000-atom alkane and C60; stop rule instead of a wider budget |
| Bond inference noise reported as chemistry | One source per call (R8), the source named in the result, `rule`/`scale` exposed; README limits: the 1.77 Å C···C note and the M–L flicker (R13) |
| Valence false positives (zwitterions, bridging H, metal-bound ligands) | R5's two limits; H is a WARNING under inference; metal contacts excluded under `organometallic` |
| A degenerate rearrangement passes as a relabel | R4 (RT-04 A); T-2 to TJ |
| Meso/C2 relabels reported as inversion | R3: comparison under `π`, judged up to an unpinned automorphism of `after`'s graph, so R4's pinning cannot force a false inversion |
| A collapsed geometry exhausts memory | R11: count-first blocked pass, 50 payloads built |
| A new element-data quantity breaks covalent radii | R2 before any vdW row; unchanged covalent tests |
| The top-level re-export imports `geom` | R18: lazy `__getattr__`; the v0.3.0 invariant test unchanged |
| `graph_key` changes across releases | The `ck1:` prefix and a pinned-key test (R9) |
| Slices 07 and 08 stall on TJ | Both droppable; release notes handle either outcome |
| ruff's wheel bundles a non-safe crate | R17's stop rule on the bundled notice |

## 8. Success Metrics

- `uv run pytest -q` passes through the lane, with every v0.3.1 test passing except the R18 amendments, each listed with its reason in its slice proof.
- Handoff acceptance: a 0.35 Å clash fails with `NUCLEAR_CLASH`, and an invalid parity with `CHARGE_MULTIPLICITY_MISMATCH`. The organometallic and TS fixtures pass their profiles. The cyclopentane and ethane methyl-exchange fixtures are `EQUIVALENT_RELABELED` with a valid `permutation_map`. Glycine's proton transfer is `CHEMICALLY_CHANGED`.
- `graph_key` (R1 gates): it returns within the default budget, under 60 s and 300 MB each, for neopentane, C20, the 1,000-atom alkane and C60. 100 formula-driven relabellings of each fixture give one key per molecule. Each single-edge edit changes the key. Decalin and bicyclopentyl differ.
- `preflight` on the collapsed 10⁴-atom geometry stays within the lane limits (R11). `preflight` on a 10⁴-atom sound geometry takes at most 2x `infer_bonds`' time (informational). `diff_topology` on a 1,000-atom relabel takes under 1 s (informational). The decalin/bicyclopentyl pair completes as `CHEMICALLY_CHANGED`.
- The licence gate passes with ruff added and an unchanged allow-list, and ruff's licence record is in slice 09's proof.

## Slices

<!-- BEGIN HACF GENERATED: slices -->
| id | slice | intent |
|---|---|---|
| OPR.0.4.0.1 | slices/01-validation-core | Register the 19 new error codes, fix M3, and create eta_chemkit.validators with ValidationReport, PROFILES and preflight running mission R7's input contract and Tier 1 (construction faults reported, NUCLEAR_CLASH with count-first blocked pairs and the 50-per-code cap, CHARGE_MULTIPLICITY_MISMATCH), with Tier 2 an empty hook gated as R7 step 5 says. |
| OPR.0.4.0.2 | slices/02-profiles-structure | Give preflight's Tier 2 its graph (bonds, rule, scale, with R8's empty-bonds raise) and add METAL_IN_ORGANIC_PROFILE, haptic-site counting with COORDINATION_IMPLAUSIBLE, and the ts_guess active-bond window with ACTIVE_BOND_OUT_OF_RANGE, proven on the project's own organometallic and TS fixtures. |
| OPR.0.4.0.3 | slices/03-valence | Add _valence.py with the project's own textbook valence table (lead-ruled Q-2 A) and the VALENCE_EXCEEDED check with mission R5's two limits, per-profile counting and never-an-ERROR rule for inferred H, pinned on B2H6, glycine, NH4+, a congested contact and a pentavalent carbon. |
| OPR.0.4.0.4 | slices/04-element-data-quantities | Make the element-data loader check each row's range, unit and completeness by (quantity, source) and apply the one-default check to every quantity, keeping the covalent radii, covalent_radius and infer_bonds bit-for-bit unchanged and typing no vdW value. |
| OPR.0.4.0.5 | slices/05-graph-engine | Build the private _isomorphism.py engine from McKay and Piperno 2014 alone (refinement after every individualisation, twin reduction, orbit pruning, a joint identity-first budgeted search with an admissibility predicate) and graph_key on it with R9's serialisation, gated on neopentane, C20, the 1,000-atom alkane, C60 and decalin vs bicyclopentyl in the default budget. |
| OPR.0.4.0.6 | slices/06-topology-diff | Build diff_topology, TopologyDiffResult and TIERS on slice 05's find_isomorphism, following mission R10's order and short-circuits, R15's identical-indexed test and R4's terminal-only rule at equal element order, returning permutation_map and the IndexPermutation property (R16), with an empty stereo admissibility hook for slice 07, proven on the handoff's acceptance fixtures, R6's methyl reinterpretation and decalin vs bicyclopentyl. |
| OPR.0.4.0.7 | slices/07-stereo | Fill slice 06's stereo hook with mission R3 exactly (normalised signed volume of unit vectors, the 0.2 threshold in both structures, comparison under the tier's permutation judged up to an unpinned automorphism of after's graph so meso/C2 relabels never come out CHEMICALLY_CHANGED, STEREO_INVERTED payloads and stereo_unjudged), droppable by the lead. |
| OPR.0.4.0.8 | slices/08-vdw-clash | After TJ's Q-1 letter names the source, add its cited vdw_radius rows under mission R2's (quantity, source) rule, vdw_radius mirroring covalent_radius, and preflight's VDW_CLASH warning with R13's exclusions, R11's count-first cap and a once-per-element MISSING_ELEMENT_DATA warning; droppable, and nothing vdW-valued is typed before the letter. |
| OPR.0.4.0.9 | slices/09-release | Release v0.4.0: lazy top-level re-export of the seven validators names through a module __getattr__ with __version__ 0.4.0 (mission R18), the README with every limit, the CHANGELOG [0.4.0] entry stating R6's reinterpretation and R4's rule with T-1 and T-2 named, the Living Master Plan working-copy line, and ruff as a licence-checked dev dependency (R17). |
<!-- END HACF GENERATED: slices -->

## Status

- compiled
