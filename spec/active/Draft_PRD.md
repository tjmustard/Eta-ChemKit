---
intent: 'Pre-flight validation (Tier 1 physical invariants, Tier 2 organic / organometallic / ts_guess profiles) before an engine run, and a three-tier post-optimisation topology diff (IDENTICAL_INDEXED / EQUIVALENT_RELABELED / CHEMICALLY_CHANGED) with exact, RDKit-free graph matching and graph keys, so ChemKit can later replace the topology checks in Eta-TSOpt and Eta-RxnCat.'
hacf_schema: 1
hacf_type: SuperPRD
hacf_status: draft
lore_refs: [ADR-0002, ADR-0005, ADR-0008, ADR-0009, ADR-0010, ADR-0011, ADR-0016, ADR-0019, ADR-0020, ADR-0022]
---

# SuperPRD: v0.4.0 Pre-flight validation and three-tier topology diff

## Intent

ChemKit gets a `validators` package with two public jobs.

- `preflight(...)` checks a structure before it goes to an external engine. It returns a `ValidationReport` of structured payloads and never raises for a chemistry fault.
- `diff_topology(before, after)` tells a harmless relabelling (equivalent hydrogens swapped) apart from a real change (a bond broken or formed, a proton moved to a non-equivalent atom, a lost fragment). When the structures are equivalent it returns the old-to-new permutation.

`graph_key(...)` gives each bond graph a stable key. All graph matching is pure Python and numpy, with no RDKit.

**Inputs read:**

- TJ's milestone spec, `docs/handoff/v0.4.0.md`.
- The Master Handoff, section 2.
- `docs/Living_Master_Plan.md`.
- The takeover plan of record, item 3 (`~/.hacf/eta-chemkit-hacf/drafts/takeover-plan-of-record.md`; that path is not tracked).
- The lead's row `qitem-20270101033548-7180715ba46f86e5`.
- The code at `main` `c42d96b`.
- For the later adoption, read-only at these shas:
  - Eta-TSOpt `850498b`: `library/matcher.py` `diff_reactant_product`, signature and docstring only.
  - Eta-RxnCat `cb3c6ea`: `orchestrator/topology_audit.py`, module docstring and signatures only.

**How this draft was made.** The architect skill's one-question-at-a-time interview needs TJ in this terminal, and TJ is not here. As the lead's row directs, every decision that is TJ's to make is written below as a lettered question (Q-n), each with a recommended default (§2). Everything derivable from the code, the handoff or an earlier ruling is decided in the text and open to the red team. Slices that do not depend on an open question can build on the defaults.

## 1. Introduction & Goals

**Problem.**
1. **Preflight.** A geometry sent to PySCF, xTB, MACE or UMA (v0.5.0) can be physically impossible: atoms on top of each other, or an electron count that cannot match the requested multiplicity. It can also be chemically implausible (a carbon with five neighbours, a van der Waals clash). A bad geometry wastes a queue slot at best and returns a confident, wrong number at worst. Nothing in ChemKit checks this today.
2. **Topology diff.** After an optimisation, callers need to know whether the structure is still the same molecule. The naive test, "same indexed bond graph", raises a false alarm when equivalent hydrogens trade places, for example an H on C1 and an H on C2 of cyclopentane swapping carbons. It also cannot say which atoms moved.
3. **Two callers with their own code.** Each sibling project does this its own way. Eta-TSOpt's `matcher.diff_reactant_product` diffs covalent graphs that share one atom order. Eta-RxnCat's `topology_audit.same_chemistry` requires the same heavy-atom bonds by index and the same H count on every heavy atom, with H labels free to permute. Its species graphs and thermo automorphisms use RDKit. The plan of record (item 3) has ChemKit own this layer without RDKit, so both can later retire their copies.

**What exists to build on** (v0.3.1, `c42d96b`):
- `ChemicalAsset` and `Bond` (`core/asset.py`). Construction already rejects an empty asset (`EMPTY_ASSET`) and non-finite coordinates (`NON_FINITE_COORDINATE`), with a fixed fault order. Bonds carry a float `order`.
- `infer_bonds(asset, scale=None, *, rule="cordero_scaled")` with the closed `BOND_RULES` registry: `cordero_scaled`, `pyykko_scaled`, `rdkit_connectivity` (ADR-0011, ADR-0019). All inferred bonds are order 1.0.
- `geom/_graph.py`:
  - `METAL_Z`, the v0.3.0 metal list.
  - `BondGraph`, blocks, bridges and hop distances.
  - `stereocentres()`: 1-WL colour refinement, with four distinct neighbour colours meaning a stereocentre candidate.
- `IndexPermutation` (`core/permutations.py`) and the `ErrorCode` / `ErrorPayload` / `ChemKitError` taxonomy (`core/errors.py`).
- Element data, variant-keyed long format (`core/data/element_data.csv`, ADR-0010). It holds covalent radii only (Cordero 2008, Pyykkö 2009). It has no van der Waals radii and no valence data.

**Solution overview.**
- A new `eta_chemkit.validators` package holds `preflight.py` and `topology_diff.py`, as in the handoff tree, plus private `_isomorphism.py` and `_valence.py`.
- `core/elements.py` gains a `vdw_radius` lookup, fed by a new cited column in `element_data.csv` (Q-1).
- New error codes are registered in `ErrorCode`.

**Audience.** v0.5.0's runners, which call `preflight` before submission and `diff_topology` after optimisation. Eta-TSOpt and Eta-RxnCat, when they adopt ChemKit at a later minor release. TJ, reading reports.

## 2. Confidence Mandate

**Score: 8/10.** The handoff fixes the API shape and the acceptance tests. The gaps are data licensing (vdW radii, valence table), one ambiguity in the handoff's own acceptance text (the methyl fixture, Q-4), and scope calls between the handoff and the Living Master Plan (stereo, graph keys).

**Questions for TJ** (each has a recommended default; slices that do not depend on it build on that default):

- **Q-1. Source of the van der Waals radii for the clash warning** (`r_ij < 0.70 (vdw_i + vdw_j)`). Licence first: only the article's header or landing page is read until you confirm a source.
  - **A (recommended):** Alvarez 2013, "A cartography of the van der Waals territories", *Dalton Trans.* 42, 8617-8636 (doi 10.1039/c3dt50599e, to be confirmed from Crossref header metadata). Typed in as the project's own data, "facts, with citation", one row per element with its table locator, the same route as your Cordero ruling (OPEN-2, Route A). It is one source covering nearly the whole periodic table, so there is no coverage-gap rule to design. **Needs from you:** a copy of the paper at an exact path you name (the Cordero PDFs are read only by their two exact paths; this would be the third).
  - **B:** Bondi 1964 (*J. Phys. Chem.* 68, 441, doi 10.1021/j100785a001), completed for the main group by Mantina et al. 2009 (*J. Phys. Chem. A* 113, 5806, doi 10.1021/jp8111556). This is the classic clash-check set, but it has two sources and gaps at most metals, so pairs without data are skipped with a warning. Also needs the PDFs at exact paths.
  - **C:** No vdW radii in v0.4.0. The organic profile ships without the clash warning, the handoff's vdW clause is recorded as unmet, and slice 04 is dropped.
- **Q-2. The valence table for the strict valence check.** Each element gets a neutral maximum and a charged maximum (details in §5.4).
  - **A (recommended):** the project's own table of standard textbook valences, no external file, cited as "standard valences (project table)". Proposed values, neutral/charged: H 1/1, B 3/4, C 4/4, N 3/4, O 2/3, F 1/1, Si 4/4, P 5/6, S 6/6, Cl 1/4, Br 1/5, I 1/7. Other elements are not checked.
  - **B:** You name a citable source and the table is typed from it.
  - **C:** No valence check in v0.4.0. This drops the handoff's "strict standard covalent valence checks" and slice 03.
- **Q-3. Stereochemical inversion.** The Living Master Plan's decided item lists "stereochemical inversion" under `CHEMICALLY_CHANGED`; v0.4.0's handoff does not.
  - **A (recommended):** Include tetrahedral inversion only. A centre is an atom `stereocentres()` already finds. Its chirality is the sign of the signed volume of its neighbours in index order, judged only when the normalised volume is at least 0.2 in both structures (otherwise the centre is listed as unjudged, not inverted). An inverted centre gives `CHEMICALLY_CHANGED` with `STEREO_INVERTED`, and `EQUIVALENT_RELABELED` must use a permutation that inverts nothing. No E/Z, no CIP labels. This is its own slice (07), so it can be dropped alone.
  - **B:** Defer. v0.4.0 documents that a centre inverted by the optimiser is reported `IDENTICAL_INDEXED`.
- **Q-4. What the "methyl H-swap" fixture means.** The three tiers are defined on the bond graph. A methyl group rotated by 120° keeps every bond (all three H stay on the same carbon), so the indexed graph is unchanged and the structure is `IDENTICAL_INDEXED`, yet the acceptance text expects `EQUIVALENT_RELABELED`.
  - **A (recommended):** The tiers stay graph-only. The methyl fixture is an H exchanged between two equivalent methyl groups: ethane, where an H of C1 and an H of C2 trade carbons, so the indexed graph changes and is isomorphic. A pure methyl rotation is documented as `IDENTICAL_INDEXED`.
  - **B:** Add a geometric relabel check. When the graph is identical, align the two structures on their heavy atoms (Kabsch). If an H now sits nearest another equivalent H's old position, report `EQUIVALENT_RELABELED` with that geometric permutation. This catches rotor swaps but adds a distance threshold and an alignment step to a tier the handoff defines by graph.
- **Q-5. How exact `graph_key` must be.** It is named in the plan of record item 3, not in the handoff.
  - **A (recommended):** Exact. It is a canonical labelling by colour refinement plus individualisation with a fixed search order, hashed to `ck1:<sha256 hex>`: equal keys mean isomorphic graphs (up to a SHA-256 collision). A search past the budget raises `TOPOLOGY_SEARCH_LIMIT` rather than returning a weak key. This is what a later RxnCat species dedupe needs.
  - **B:** A 1-WL hash. Cheaper and never over budget, but equal keys do not prove isomorphism (regular graphs collide), so it cannot replace a species identity check.

## 3. Scope

### In scope
1. `eta_chemkit.validators`:
   - `preflight`, `ValidationReport`, `PROFILES`.
   - `diff_topology`, `TopologyDiffResult`, `TIERS`.
   - `graph_key`.
   - Re-exported from `eta_chemkit` top level.
2. Tier 1:
   - Asset construction faults, caught into the report.
   - The nuclear clash floor (`< 0.50 Å`).
   - Electron-count / multiplicity parity.
3. Tier 2, with three profiles `organic`, `organometallic` and `ts_guess`:
   - The valence check (Q-2).
   - The vdW clash warning (Q-1).
   - Metal coordination sanity, counted in haptic sites.
   - The active-bond window for TS guesses.
4. The graph engine (private):
   - Element- and order-labelled graph isomorphism by colour refinement plus backtracking, identity-first and budgeted.
   - The canonical labelling for `graph_key`.
5. The three-tier diff, with `permutation_map`, moved atoms, a moiety note, broken/formed/order-changed bonds and offending indices. Stereo inversion if Q-3 = A.
6. `vdw_radius(z, *, source=...)` in `core/elements.py` and its CSV column (Q-1). The element-data parser's default-count check is extended to every quantity (0.3.1 follow-up, `_parse_table` nit).
7. Folded-in follow-ups:
   - M3: `ChemKitError` accepts a non-`ErrorPayload` positional argument. This is fixed here because v0.4.0 adds codes to the same file.
   - The `_parse_table` default-count nit.
   - `ruff` as a dev dependency (0.3.1 NOTES: "ruff not installed"), with its licence recorded.
8. Release v0.4.0: `__version__`, CHANGELOG, README public-name list and behaviour notes, and the Living Master Plan working copy.

### Out of scope (v0.4.0)
- Any change in Eta-TSOpt or Eta-RxnCat. Adoption (retiring `diff_reactant_product` pieces or `same_chemistry`) is their own later release. §5.6 records the semantic gap adoption must close.
- Forming/breaking-bond windows from a reaction template (RxnCat's `identity_check`), `ignored_pairs`, and allowed H moves. `ts_guess`'s `active_bonds` is the only TS input in v0.4.0.
- E/Z and double-bond stereo, CIP labels, pseudo-asymmetry, axial or planar chirality.
- Bond-order perception. Inferred graphs are order 1.0; orders are compared only when both assets carry supplied bonds.
- Masses, formal charges per atom, aromaticity, tautomer enumeration.
- `SystemState`, the runners (v0.5.0), and RDKit or OIN adapters (v0.6.0).
- The other 0.3.0 follow-ups: M4-M8, M10, L1, L3, L4, L6, and test 0e's unprotected case. They stay in `missions/release-0.3.0/NOTES.md`.

## 4. User Stories (Atomic)

| ID | User Story | Acceptance Criteria | Priority |
|---|---|---|---|
| US1 | As a runner author, I want `preflight(asset)` to return a report, not raise, for any chemistry fault, so I can log it and skip the job. | A clashing or parity-invalid asset returns `passed=False` with the payload in `errors`. Only caller faults (unknown profile, bad `active_bonds`, wrong argument type) raise `ChemKitError(INVALID_VALIDATION_INPUT)` or `INVALID_ATOM_INDEX`. | P0 |
| US2 | As a runner author, I want the handoff's Tier 1 invariants checked even on raw input. | `preflight` accepts a `ChemicalAsset` or a mapping of its fields. A construction `ChemKitError` (`EMPTY_ASSET`, `NON_FINITE_COORDINATE`, and the rest) becomes the report's only error, and Tier 2 does not run. A Pydantic type fault still raises. | P0 |
| US3 | As a user, I want a `0.35 Å` pair to fail with a fixed code. | Each pair with `d < 0.50` gives one `NUCLEAR_CLASH` ERROR: indices `(i, j)`, `measured_value=d`, `expected_range=">= 0.50 A"`. Payloads are sorted by `(i, j)`. | P0 |
| US4 | As a user, I want an impossible `(charge, multiplicity)` to fail with a fixed code. | With `n_e = sum(Z) - charge`: `n_e < 0`, or `(n_e - (mult - 1))` odd, or `mult - 1 > n_e` gives one `CHARGE_MULTIPLICITY_MISMATCH` ERROR. Examples: H2O mult 2 fails; CH3 mult 2 passes; O2 mult 3 passes. | P0 |
| US5 | As an organic chemist, I want over-bonded atoms and close contacts flagged under `organic`. | `VALENCE_EXCEEDED` is ERROR above the charged maximum and WARNING between the neutral and charged maxima (Q-2). `VDW_CLASH` is a WARNING for pairs three or more bonds apart with `d < 0.70 (vdw_i + vdw_j)` (Q-1). A metal in the asset gives one `METAL_IN_ORGANIC_PROFILE` WARNING. | P0 |
| US6 | As an organometallic chemist, I want ferrocene and an η6-arene complex to pass `organometallic`. | Metal–ligand contacts are left out of the ligand atoms' valence. Metals get no valence check. A metal's coordination is counted in haptic sites (§5.4), and `COORDINATION_IMPLAUSIBLE` is a WARNING only above 12 sites. Ferrocene (2 sites) and (η6-C6H6)Cr(CO)3 (4 sites) give no errors and no warnings. | P0 |
| US7 | As a TS modeller, I want declared partial bonds allowed under `ts_guess`. | `active_bonds` is required and non-empty under `ts_guess`, and refused under other profiles. Each active pair with `d` outside `active_bond_range` (default `(1.40, 2.60)`, inclusive) gives an `ACTIVE_BOND_OUT_OF_RANGE` ERROR. Active pairs are excluded from the valence counts and the clash check. Valence and clash findings are WARNINGs only. Tier 1 is unchanged. An SN2-like and a Diels-Alder-like TS fixture pass. | P0 |
| US8 | As a caller, I want `diff_topology` to say `IDENTICAL_INDEXED` when nothing changed. | Same element sequence, same edge set, and the same orders when both are supplied, gives `tier="IDENTICAL_INDEXED"` with severity INFO and `permutation_map=None`. | P0 |
| US9 | As a caller, I want equivalent H swaps classified `EQUIVALENT_RELABELED`, with the map. | The cyclopentane swap (H of C1 and H of C2 trade carbons) and the ethane methyl-exchange fixture (Q-4 A) give `EQUIVALENT_RELABELED` with severity WARNING. `permutation_map` is a full `old_idx -> new_idx` map over all atoms. Applying it to `before`'s graph gives exactly `after`'s graph. `moved_atoms` lists the non-fixed atoms, and there is one `ATOMS_RELABELED` payload and a moiety note. | P0 |
| US10 | As a caller, I want real chemistry flagged. | Proton transfer to a heteroatom (glycine: H from O to N) gives `CHEMICALLY_CHANGED` with severity ERROR, `broken_bonds` holding the O–H pair, `formed_bonds` the N–H pair, and `offending_atom_indices` the atoms of both. A lost fragment (one bond broken, two components) and a changed composition or charge state are also `CHEMICALLY_CHANGED`, each with its own code. | P0 |
| US11 | As a caller, I want the diff to be deterministic and bounded. | The same inputs always give the same result, including `permutation_map`. The search stops at `search_budget` (default 1,000,000 backtracking steps) with `ChemKitError(TOPOLOGY_SEARCH_LIMIT)`, never a guessed tier. | P0 |
| US12 | As a RxnCat or TSOpt maintainer, I want a graph key. | `graph_key(asset)` is equal for isomorphic graphs (same elements and orders) under any atom order, and differs otherwise (Q-5 A). It is prefixed `ck1:`, and it is stable across patch releases. | P1 |
| US13 | As a TS modeller, I want an inverted centre caught. | With Q-3 A: a tetrahedral centre whose signed volume flips gives `CHEMICALLY_CHANGED` with `STEREO_INVERTED`. An enantiomer pair is `CHEMICALLY_CHANGED`. A near-planar centre is listed in `stereo_unjudged`. | P1 |
| US14 | As a caller, I want to choose which bonds the checks use. | `preflight` and `diff_topology` take `bonds="infer"` (the default) or `"asset"`, plus `rule` and `scale`, passed to `infer_bonds`. The report and the result name the bond source (`"asset"` or the rule name). | P0 |

## 5. Technical Specifications

### 5.1 Architecture and trade-offs

**Module layout** (the handoff's tree):
- `src/eta_chemkit/validators/__init__.py`, `preflight.py`, `topology_diff.py`.
- Private `_isomorphism.py` and `_valence.py`.
- `core/elements.py` gains `vdw_radius`, and `core/errors.py` gains the codes in §5.4.

The dependency direction is `validators -> geom -> core`; `geom` never imports `validators`. This matches the handoff's "pure Python + numpy + core + geom.mapping".

**Decisions derived here** (open to the red team):

1. **Raw input into preflight (US2).** `ChemicalAsset` already refuses empty and non-finite input, so a Tier 1 check on a built asset could never fire. `preflight` therefore also takes a mapping, builds the asset, and turns a construction `ChemKitError` into the report. *Trade-off:* `preflight` has two input types. The alternative, asset-only input with those two checks documented as guaranteed by construction, leaves the handoff's Tier 1 untestable.
2. **Report, not raise (US1).** Chemistry faults are data. Caller faults raise, consistent with ADR-0009's input rule. `passed` is `len(errors) == 0`.
3. **Tier 2 runs only after Tier 1 passes.** Bond inference on a geometry with nuclei 0.3 Å apart would produce noise. The report lists `tiers_run`.
4. **Per-code cap.** At most 50 payloads per code (sorted). If more exist, one `REPORT_TRUNCATED` INFO payload gives the omitted count in `measured_value`. This bounds a garbage 10⁴-atom geometry.
5. **Which graph.** `bonds="infer"` by default, with `rule="cordero_scaled"`, because a post-optimisation XYZ has no bonds. `bonds="asset"` uses `asset.bonds` as given, even if empty. `diff_topology` uses one source for both sides: comparing a supplied graph with an inferred one would report the difference between two rules as chemistry.
6. **Orders.** Compared only under `bonds="asset"`. An inferred graph is order 1.0 everywhere, so orders cannot differ.
7. **Tiers are graph-based** (Q-4 A). `IDENTICAL_INDEXED` means the element sequence and the edge set (with orders) are equal by index. `EQUIVALENT_RELABELED` means they are not equal by index, but an isomorphism `π: before -> after` exists that preserves the element, the bond set and the orders, and, with Q-3 A, inverts no judged centre. It also covers an engine that reordered the atoms. `CHEMICALLY_CHANGED` is everything else.
8. **Severity of `EQUIVALENT_RELABELED` is WARNING.** The handoff allows "INFO/WARNING". Any index-based downstream use (Z-matrix rows, protected bonds, active bonds) must remap, and a WARNING is harder to miss than an INFO.
9. **Choice of `π`.** Many isomorphisms can exist (methyl H permutations). The search is identity-first: atoms are taken in increasing index order, and for each, candidates are tried with `π(i) = i` first, then increasing index, within the refined colour class. The first complete, consistent map found wins. This is deterministic and tends to move few atoms. It is not a global minimum, and this is documented.
10. **Isomorphism engine.** The initial colour is `(Z, sorted multiset of incident orders)`. Refinement is joint 1-WL over both graphs together, so colours are comparable. If the colour histograms differ, the graphs are not isomorphic and no search is needed. Otherwise the engine backtracks with adjacency-consistency checks and the step budget (US11). The same engine, individualising and taking the lexicographically smallest serialisation, gives the canonical labelling for `graph_key`. *Trade-off:* exponential worst case on highly regular graphs (fullerenes, large symmetric clusters). The budget turns that case into a structured error instead of a hang. A nauty-class algorithm is not in scope: its licence is not on the safe list, and its paper-derived reimplementation is more than v0.4.0 needs.
11. **Broken and formed bonds.** These are reported only when the element sequences are equal by index (the usual post-optimisation case). When atoms were reordered and the graphs are not isomorphic, the index-level difference has no meaning, so the result is `TOPOLOGY_CHANGED` with empty bond lists. The message says why.
12. **Haptic sites** (US6). A metal's sites are the connected components of its contact atoms in the graph without metals. An η5-Cp ring is 1 site. A chelate's two donor atoms, not bonded to each other, are 2 sites. A metal–metal bond is 1 site. This is what keeps haptic ligands from looking like 10-coordinate metals.
13. **The vdW clash skips 1-2 and 1-3 pairs.** A geminal H···H at 1.78 Å and a C-C-C 1-3 pair at about 2.5 Å are bonded geometry, not clashes. Metal-containing pairs are skipped under `organometallic` and `ts_guess`, because their vdW radii are unreliable. The handoff states the rule without exclusions; without them, almost every molecule would warn.
14. **The valence check uses two limits.** An atom above the neutral maximum but within the charged maximum is a WARNING, whatever the total charge. Zwitterions (glycine's NH3+, amine N-oxides) are neutral overall, so an ERROR at the neutral limit would be a false positive on common molecules. Above the charged maximum is an ERROR. The count is the sum of bond orders: the neighbour count for inferred graphs, the supplied orders for `bonds="asset"`. Under `organometallic` and `ts_guess`, bonds to metals are not counted for non-metal atoms.

### 5.2 Blast radius

Measured with `python3 .agents/scripts/hyper_ledger.py impact --nodes errors,elements,mapping,graph,permutations`, which gave 13 nodes: alignment, asset, core, elements, errors, geom, graph, io_xyz, mapping, permutations, ring_scan, transforms, zmatrix. `hyper_codegraph.py search` returned `status: stale_index`, so the code behind the nodes was taken from their `files:` globs.

- **Changed:** `errors` (new codes; the M3 fix) and `elements` (`vdw_radius`, the CSV column, the parser's default-count check).
- **Read only:** `mapping` (`infer_bonds`, `BOND_RULES`), `graph` (`METAL_Z`, `stereocentres`), `asset`, `permutations`.
- **New:** a `validators` node (`src/eta_chemkit/validators/*.py`, `tests/test_preflight_validator.py`, `tests/test_topology_diff.py`, `tests/test_graph_key.py`), added through the ledger writer by the builder.
- **Known test couplings:**
  - Tests that count `ErrorCode` members or pin `__all__` lengths. The builder lists each one it moves and the reason in its proof, as in 0.3.1's R6.
  - `tests/test_core_elements.py` for the CSV.
  - The licence gate, for `ruff` in `uv.lock`.

### 5.3 Execution checklist (proposed slice order)

Slices that depend on an open question are marked. The others build on the defaults.

1. **01-validation-core.** The new `ErrorCode` members (§5.4), the M3 fix, the `validators` package, `ValidationReport`, `PROFILES`, input faults, and Tier 1: raw-input capture, `NUCLEAR_CLASH` with blocked pairwise distances as in `mapping`, `CHARGE_MULTIPLICITY_MISMATCH`, the per-code cap and `tiers_run`. No Tier 2 yet (a profile runs Tier 1 only). *No question.*
2. **02-profiles-structure.** The graph choice (`bonds`, `rule`, `scale`), `METAL_IN_ORGANIC_PROFILE`, haptic sites and `COORDINATION_IMPLAUSIBLE`, the `ts_guess` `active_bonds` contract and `ACTIVE_BOND_OUT_OF_RANGE`. Own-builder fixtures: ferrocene, (η6-C6H6)Cr(CO)3, SN2-like and Diels-Alder-like TS. *No question.*
3. **03-valence.** `_valence.py` (the table per Q-2), `VALENCE_EXCEEDED` with the two limits and the per-profile counting rules. *Waits on Q-2* (builds on A if the lead rules so).
4. **04-vdw.** The `vdw_radius` CSV rows and lookup (Q-1), `SOURCES.yml` provenance, the parser's default-count check for every quantity, and `VDW_CLASH` with the 1-2/1-3 and metal exclusions. *Waits on Q-1* (a source needs TJ's word and a PDF path, so this slice cannot build on a default).
5. **05-graph-engine.** `_isomorphism.py`: joint refinement, identity-first budgeted backtracking, canonical labelling; `graph_key` (Q-5 A default). Property tests: random relabelling of own-builder molecules gives the same key and a found isomorphism, and a single edge move gives a different key. *Builds on Q-5 A.*
6. **06-topology-diff.** `diff_topology`, `TopologyDiffResult`, `TIERS`, the moiety note, broken/formed/order-changed bonds, composition and charge-state checks, and the handoff's acceptance fixtures (Q-4 A for the methyl case). *Builds on Q-4 A.*
7. **07-stereo.** Signed-volume inversion on `stereocentres()` candidates, `STEREO_INVERTED`, `stereo_unjudged`, and the search constraint that `π` must not invert a judged centre. *Waits on Q-3* (dropped if B).
8. **08-release.** Version `0.4.0`, top-level exports, README (public names and behaviour, with each limitation in §7), CHANGELOG, the Living Master Plan working copy (v0.4.0 line), and `ruff` in the `dev` group with its licence record. Then run `ruff check` and fix what it reports in files this mission touched. Reports in other files go to NOTES.

### 5.4 Contracts

```python
# eta_chemkit.validators
PROFILES: tuple[str, ...] = ("organic", "organometallic", "ts_guess")
TIERS: tuple[str, ...] = ("IDENTICAL_INDEXED", "EQUIVALENT_RELABELED", "CHEMICALLY_CHANGED")

class ValidationReport(FrozenModel):
    passed: bool                              # == (len(errors) == 0)
    profile: str                              # one of PROFILES
    errors: tuple[ErrorPayload, ...]          # severity "ERROR" only
    warnings: tuple[ErrorPayload, ...]        # severity "WARNING" or "INFO"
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
    permutation_map: FrozenMap[int, int] | None     # full old_idx -> new_idx; only for EQUIVALENT_RELABELED
    moved_atoms: tuple[int, ...]              # old indices with π(i) != i, sorted
    moiety_note: str | None                   # e.g. "H 6 (on C 1) <-> H 9 (on C 2): equivalent sites"
    broken_bonds: tuple[tuple[int, int], ...] # sorted, index-level (§5.1 item 11)
    formed_bonds: tuple[tuple[int, int], ...]
    changed_orders: tuple[tuple[int, int, float, float], ...]   # (i, j, before, after), "asset" bonds only
    offending_atom_indices: tuple[int, ...]   # sorted union of atoms in the above
    issues: tuple[ErrorPayload, ...]          # the coded reasons, sorted by (code, indices)
    stereo_unjudged: tuple[int, ...]          # Q-3 A only; () otherwise
    bond_source: str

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
    search_budget: int = 1_000_000,
) -> str: ...                                  # "ck1:" + 64 hex chars

# eta_chemkit.core.elements
def vdw_radius(z: int, *, source: str = "<Q-1 source id>") -> float: ...   # MISSING_ELEMENT_DATA if absent
```

The handoff writes `errors` and `warnings` as `list[ErrorPayload]`. They are tuples here because ChemKit models are values (ADR-0002). The builder states this deviation in the README.

**New `ErrorCode` members** (values equal their names, R15 of 0.1.0). "Preflight" and "diff" say which function emits each code; "raises" marks a caller fault.

| Code | Emitted by | Severity | When |
|---|---|---|---|
| `INVALID_VALIDATION_INPUT` | both, raises | — | Unknown profile or tier argument; `active_bonds` missing under `ts_guess` or given elsewhere; a bad range; `search_budget` < 1; a non-asset argument. |
| `NUCLEAR_CLASH` | preflight | ERROR | A pair with `d < 0.50 Å`. |
| `CHARGE_MULTIPLICITY_MISMATCH` | preflight | ERROR | US4. |
| `REPORT_TRUNCATED` | preflight | INFO | More than 50 payloads of one code. |
| `VALENCE_EXCEEDED` | preflight | ERROR or WARNING | §5.1 item 14, US7. |
| `VDW_CLASH` | preflight | WARNING | §5.1 item 13. |
| `METAL_IN_ORGANIC_PROFILE` | preflight | WARNING | A `METAL_Z` atom under `organic`. |
| `COORDINATION_IMPLAUSIBLE` | preflight | WARNING | More than 12 haptic sites on a metal. |
| `ACTIVE_BOND_OUT_OF_RANGE` | preflight | ERROR | US7. |
| `ATOMS_RELABELED` | diff | WARNING | `EQUIVALENT_RELABELED`. |
| `BOND_BROKEN`, `BOND_FORMED`, `BOND_ORDER_CHANGED` | diff | ERROR | Index-level changes. |
| `TOPOLOGY_CHANGED` | diff | ERROR | Reordered atoms and no isomorphism. |
| `COMPOSITION_CHANGED` | diff | ERROR | A different atom count or element multiset. |
| `CHARGE_STATE_CHANGED` | diff | ERROR | A different charge or multiplicity. |
| `STEREO_INVERTED` | diff | ERROR | Q-3 A. |
| `TOPOLOGY_SEARCH_LIMIT` | diff and `graph_key`, raises | — | The budget ran out. |

`MISSING_ELEMENT_DATA` is reused as a preflight WARNING when an element lacks vdW or valence data. It is emitted once per element, and the check skips that element.

**Fixed check order in preflight:** construction → `NUCLEAR_CLASH` → `CHARGE_MULTIPLICITY_MISMATCH` → (if no Tier 1 error) graph → `METAL_IN_ORGANIC_PROFILE` → `ACTIVE_BOND_OUT_OF_RANGE` → `VALENCE_EXCEEDED` → `COORDINATION_IMPLAUSIBLE` → `VDW_CLASH` → `MISSING_ELEMENT_DATA` → `REPORT_TRUNCATED`.

**Fixed order in diff:** composition → charge state → graphs → identical-indexed test → (Q-3) stereo on identity → isomorphism search (with the stereo constraint) → index-level change lists.

### 5.5 Dependencies and licence checks
- **Runtime:** none new. Core stays pydantic and numpy. No RDKit in core, and none in these tests (RDKit stays in the 0.3.1 check environment, ADR-0020, and v0.4.0 adds no RDKit test).
- **Dev:** `ruff` (slice 08). Licence first: read only its licence field and LICENSE file (expected MIT), record the package, version, licence and how it was read in the slice proof, and the gate's allow-list does not widen. If the wheel bundles anything non-permissive, the slice stops and the lead asks TJ.
- **Data:**
  - vdW radii per Q-1, registered in `SOURCES.yml` with the DOI, the table locator per row, and TJ's ruling row.
  - The valence table per Q-2 is the project's own (in code, cited in its docstring), or per TJ's named source.
  - No other new element data. Masses stay out.
- **Fixtures:** built in code by the project's own builders (`tests/_geometry_builders.py`; ADR-0016's "own builders" route): cyclopentane, ethane, glycine (neutral and zwitterion), ferrocene, (η6-C6H6)Cr(CO)3, and SN2-like and Diels-Alder-like TS guesses. Nothing is copied from Eta-TSOpt or Eta-RxnCat fixtures, and no paper SI is used. These are deterministic geometric constructions, so nothing routes to `tests/candidate_outputs/`.

### 5.6 Adoption note for Eta-TSOpt and Eta-RxnCat (record only; no change there)
- RxnCat's `same_chemistry` accepts any H permutation that keeps the heavy-atom bonds by index and the H count on every heavy atom. ChemKit's `EQUIVALENT_RELABELED` is stricter: the whole permutation must be a graph isomorphism. It is also wider in one way: heavy atoms may permute when they are equivalent. Adoption must choose one rule per call site. ChemKit does not try to emulate `same_chemistry` in v0.4.0.
- TSOpt's `diff_reactant_product` diffs a reactant and a product on one atom order and derives coupled angle and dihedral keys. ChemKit's `broken_bonds`/`formed_bonds` give the bond part. The descriptor and coupled-coordinate keys stay in TSOpt.

## 6. Negative Constraints
- **DO NOT** import RDKit, networkx or any new runtime dependency in `src/`. Graph matching is ChemKit's own code.
- **DO NOT** read any code whose licence is not confirmed safe. That includes nauty/Traces, networkx's VF2 source and RDKit's source. Algorithms come from papers and specifications only.
- **DO NOT** type a vdW radius or valence value before TJ answers Q-1 or Q-2, or from any source but the one he names, read by its exact path.
- **DO NOT** inspect an `Eta_Scripts` folder, any `oin-*` path, Eta-TSOpt's held-out, `benchmarks/sets/**` or Transition1x-derived data. Change nothing in Eta-TSOpt or Eta-RxnCat.
- **DO NOT** let `preflight` raise for a chemistry fault, or fall back silently to another bond rule.
- **DO NOT** return a tier after the search budget is exhausted. Raise `TOPOLOGY_SEARCH_LIMIT`.
- **DO NOT** compare a supplied graph with an inferred one inside one `diff_topology` call.
- **DO NOT** write novel outputs anywhere but `tests/candidate_outputs/` through the project's generator, and never promote one.
- **DO NOT** run tests or timings outside the host heavy-job lane (`hacf-host.py job run`; the standing grant covers measured runs under 60 s and 300 MB), use a GPU, or put home paths or hostnames in tracked files.
- **DO NOT** edit `docs/handoff/`.

## 7. Risks & Mitigation

| Risk | Mitigation |
|---|---|
| Bond inference makes a false edge or misses one, and the diff reports chemistry that is only the rule's noise (a long C–C bond after optimisation, a close H contact). | One rule on both sides. The bond source is named in the result, and `rule`/`scale` are exposed. README: the diff is as good as the graph, and `bonds="asset"` is for callers who know the bonds. v0.3.0's field note (1.77 Å C···C read as bonded at 1.20x) goes into the README's limits. |
| Exponential isomorphism search on symmetric graphs. | Joint refinement first, a histogram mismatch returns early, the step budget, and `TOPOLOGY_SEARCH_LIMIT`. Slice 05 records the time for C60, a 1,000-atom alkane and a 10⁴-atom random relabelling in the proof (informational, lane load varies). |
| The identity-first `π` is not unique. Two callers could disagree on which map is "right". | The rule is documented: any valid `π` satisfies the contract, the choice is deterministic, and the test checks validity (graph equality after applying `π`), not one specific map, except for the handoff fixtures where the move is unique up to equivalent H. |
| Valence false positives on zwitterions, hypervalent main-group atoms or metal-bound ligands. | Two limits, WARNING in between (§5.1 item 14). Metal contacts excluded under `organometallic`. Elements outside the table are not checked. |
| vdW clash warnings on every molecule. | 1-2/1-3 exclusions, metal pairs skipped, the per-code cap, WARNING only. |
| Stereo (Q-3 A) flags a nearly planar centre as inverted. | The normalised-volume threshold of 0.2 in both structures, `stereo_unjudged` for the rest, and `stereocentres()`'s documented 1-WL limits repeated in the README. |
| `graph_key` changes across releases and breaks a stored cache. | The `ck1:` prefix is a format version. Any change to the serialisation bumps it, and a pinned-key test on the fixture set guards it. |
| Slices 03, 04 and 07 stall on TJ. | They are separate. 01, 02, 05, 06 and 08 build on the defaults. The release can ship without 04 (Q-1 C) and 07 (Q-3 B), with README notes. |

## 8. Success Metrics
- `uv run pytest tests/test_preflight_validator.py tests/test_topology_diff.py tests/test_graph_key.py` passes through the lane, and so does the full suite (no v0.3.1 test regresses; any moved pin is listed with its reason).
- Handoff acceptance: a 0.35 Å clash and an invalid parity fail Tier 1 with `NUCLEAR_CLASH` and `CHARGE_MULTIPLICITY_MISMATCH`. The organometallic and TS partial-bond fixtures pass their profiles. The cyclopentane and methyl H-swap fixtures are `EQUIVALENT_RELABELED` with a valid `permutation_map`. Proton transfer to a heteroatom is `CHEMICALLY_CHANGED`.
- `graph_key`: 100 random relabellings of each fixture give one key per molecule, and each single-edge edit gives a different key.
- Performance (informational, recorded in the proof): `preflight` on 10⁴ atoms within 2x `infer_bonds`' time on the same asset, and `diff_topology` on 1,000 atoms under 1 s.
- The licence gate passes with `ruff` added. Its licence record is in slice 08's proof.

## Status
Draft. The next stage is `/hyper-redteam` in a fresh context (the `spec-red-team` seat). Open for TJ: Q-1 to Q-5.
