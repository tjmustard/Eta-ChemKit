---
id: OPR.0.3.1
mission: release-0.3.1
stage: wip
verified: "2027-01-01 against scaffold (hyper_scope mission create)"
created: "2027-01-01"
intent: "infer_bonds gains a closed set of named bond rules (cordero_scaled default, bit for bit v0.3.0; pyykko_scaled for Eta-TSOpt; rdkit_connectivity for Eta-RxnCat, pure numpy) so each caller keeps its own bond graphs on ChemKit, proven against each caller's own code and, for RDKit, live in a separate pinned test environment."
depends_on: []
hacf_schema: 1
hacf_type: SuperPRD
hacf_status: compiled
node_id: null
lore_refs: [ADR-0004, ADR-0008, ADR-0009, ADR-0010, ADR-0011, ADR-0016]
hacf_source: {draft: spec/active/Draft_PRD.md}
---

# SuperPRD: v0.3.1 Selectable bond rule for infer_bonds

## Intent

`infer_bonds` gains a selectable, closed set of named bond rules: `cordero_scaled` (the default, bit for bit v0.3.0), `pyykko_scaled` (Eta-TSOpt's `covalent_graph`) and `rdkit_connectivity` (Eta-RxnCat's `perceive_bonds`, pure numpy). Each caller can then keep its own bond graphs when it moves onto ChemKit, and graph-equivalence tests against each caller's own code prove it.

## 1. Introduction & Goals

**Problem.** Under the plan of record, ChemKit becomes the geometry layer that Eta-TSOpt and Eta-RxnCat call. Each of the three projects infers bonds from coordinates with its own rule, so a straight swap to ChemKit's `infer_bonds` would change the bond graphs those callers compute. Bond graphs drive TSOpt's TS core matching and RxnCat's 66 `perceive_bonds` call sites.

| Caller | Function (read at) | Rule |
|---|---|---|
| ChemKit | `geom/mapping.infer_bonds` (v0.3.0, `4274c03`) | `d^2 <= (1.20 * (r_i + r_j))^2`, Cordero 2008 default rows, Z 1-96, no lower cut (ADR-0011) |
| Eta-TSOpt | `library/matcher.covalent_graph` / `_graph` (`56a8b81`) | `norm(p_i - p_j) <= 1.30 * (r_i + r_j)`, Pyykkö-Atsumi 2009 single-bond radii held in pm (`coords/constants._RADII_PM`), Z 1-118, inclusive |
| Eta-RxnCat | `mapping/report.perceive_bonds` (`bec7fa5`) | `rdDetermineBonds.DetermineConnectivity(mol)` with defaults, rdkit 2026.9.2 |

**RDKit behaviour facts** (tag `Release_2026_09_2`, BSD-3-Clause, licence read first; established by the architect and the red team, confirmed by slice 01 before any code uses them):
- `determineConnectivity` with its defaults removes every existing bond, sets `setNoImplicit(true)` on each atom and calls `ConnectTheDots(&mol, ctdQUICKREMOVE_H_H_CONTACTS)`. Nothing runs after that call. `ctdIGNORE_H_H_CONTACTS = 0x1` and `ctdQUICKREMOVE_H_H_CONTACTS = 0x2`. Only IGNORE changes the pair test, so H-H pairs (H2 included) bond normally on this path.
- `ConnectTheDots` returns early when there is no conformer. Otherwise it always calls `ConnectTheDots_Large`; there is no size dispatch.
- Pair test: `EXTDIST 0.45`, `MAXDIST 5.45` (checked per axis, then on the total), `MINDIST2 0.16`, `MAXDIST2 29.7025`. Coordinates and radii are stored as `float` and widened to `double` in `IsBonded`; `r = (float)getRcovalent(elem)`, from `atomic_data.cpp`'s `rCov` column (Cordero 2008, low spin for transition metals, 1.9 Å when unknown). Bond if `dist2 <= (r_i + r_j + 0.45)^2` and inside the floor and cap.
- Enumeration: a spatial hash with 1024 buckets and cell size 5.45. Atoms are visited in index order, and each probes 27 cell keys against already-inserted atoms (`j < i`). Buckets are head-inserted lists, so the most recently inserted atom is seen first. Bonds are added in that order, which becomes each atom's adjacency order.
- Hydrogen pass, after all candidates, in index order, for each H whose degree is above 1. Step A (QUICKREMOVE): record the *last* H-neighbour bond and the *last* non-H bond in adjacency order, and remove the H one if both exist. Step B: if the degree is still above 1, keep the nearest neighbour (strict `<`, so the first in adjacency order wins a tie) and remove the rest, from both ends.

ChemKit's Cordero column equals RDKit's `rCov` for the spot-checked elements. The exceptions are the three spin-split metals, where ChemKit's default row is high spin (Fe 1.52) and RDKit takes low spin (Fe 1.32). So the RDKit-compatible rule needs no RDKit data, only the low-spin rows of the same Cordero Table 2 (OPEN-2 "A"; ADR-0010 anticipated them as new rows).

**Solution overview.** `infer_bonds(asset, scale=None, *, rule="cordero_scaled")` takes a named rule from a closed, read-only registry `BOND_RULES` of frozen `BondRule` values. Element data gains a Pyykkö 2009 column (Eta-TSOpt's transcription) and the Cordero low-spin rows. Equivalence is proven three ways:
- against a frozen copy of v0.3.0's `infer_bonds` for the default;
- against an attributed copy of TSOpt's `_graph` for `pyykko_scaled`;
- against RDKit itself, run live in a separate pinned test environment that is never part of ChemKit's lock or wheel, for `rdkit_connectivity`.

**Audience.**
- The Eta-TSOpt and Eta-RxnCat leads, at their future swap (not before Eta-TSOpt v0.9.0 ships and RxnCat's current release is out).
- ChemKit's own v0.4.0 topology diff, which will take a rule rather than hard-code one.

**Goals.**
1. A caller gets exactly its own graph from ChemKit, proven on the structures named in §5.1 R3/R4, and on the platform named in R13.
2. Nothing changes for current ChemKit callers: the default rule's output is unchanged, bit for bit (R4).
3. RDKit never enters ChemKit's runtime, wheel, `pyproject.toml` dependencies or `uv.lock` (ADR-0004 gate unchanged; lead ruling 01-01).

## 2. Confidence Mandate

**Score: 9/10.** The two caller rules were read from code at pinned commits, and the RDKit semantics from source at a pinned tag. Every red-team finding F-01 to F-17 has a recorded resolution in §5.1, and TJ's Q-1 answer with the lead's ruling settles the RDKit environment. The point short of 10: two things are known only once slice 01 has run. The first is the licence set of the native libraries bundled in the rdkit and Pillow wheels. The second is the exact spatial-hash and H-pass details that the red team summarised but did not quote. Slice 01 records both, and it stops the RDKit slices, not slices 02-03, if either one contradicts this SPEC.

**Settled (quoted; do not re-ask).**
- **Q-1, RDKit use.** TJ, verbatim (advisor relay, row `qitem-20270101005920-b97f6a6634aee233`, answering `qitem-20261231195244-7652e3fcfe7d4133`): "I'm actually a little more lenient. I'm happy with allowing ArtyKit and Pillow in ChemKit completely. No need to only allow it in a throwaway environment." ("ArtyKit" is dictation for RDKit.) Data rules and TJ-only promotion are unchanged.
- **Lead ruling (01-01) on Q-1.** "RDKit stays test/tooling-only: a dev/test extra (or separate tool env), never a runtime dependency of the eta_chemkit wheel; the rdkit_connectivity rule is checked in tests, not shipped as a hard dependency. ... Record every resolved licence of RDKit and its bundled native libraries; copyleft or unknown = stop and ask. Data rules and TJ-only fixture promotion unchanged."
- **RT-Q1** (the red team's question on Pillow MIT-CMU and the bundled libraries) is superseded by the two items above: Pillow is allowed, and the bundled libraries are recorded under the lead's stop rule (R1).
- **Pyykkö 2009 radii.** TJ allowed them "later as its own cited column when a slice needs it" (OPEN-2, row `qitem-20261229212849-3c05bbd1cf9d81ff`), restated in the plan of record TJ approved ("1", row `qitem-20261230203757-bd219e83c5458d97`).
- **Cordero 2008 low-spin rows.** Already ruled (OPEN-2 "A", v0.2.0 GO "A"): the same Table 2, new rows (ADR-0010).
- **Version.** v0.3.1, its own mission (architect's recommendation; lead's call, taken in the row that started this resolve).
- **Boundaries.** Licence first; the clean room (no `Eta_Scripts`); OIN-SMILES on hold; Eta-TSOpt and Eta-RxnCat read-only, copied with attribution; no Eta-TSOpt held-out, `benchmarks/sets/**` or Transition1x-derived paths; CPU only through the host heavy-job lane; no home paths or hostnames in tracked files.

**Open for TJ.** None. R1 carries one conditional stop: if slice 01 finds a copyleft or unidentifiable licence in the RDKit check environment, slices 04-05 wait for TJ's letter through the lead. Slices 02-03 do not wait.

**Determinism.** Every v0.3.1 output is deterministic. No random number generator is used, tests included: seeded sets come from project-owned formulas (R5). This mission writes nothing to `tests/candidate_outputs/` (R2).

## 3. Scope

### In scope

- RDKit check environment: a tracked, pinned requirements file, a licence record of its fully resolved tree including bundled native libraries, and the RDKit facts confirmed from source (slice 01).
- Element data: a `pyykko2009` covalent-radius source (Z 1-118, Eta-TSOpt's transcription, attributed); Cordero 2008 low-spin rows for Mn, Fe and Co; `covalent_radius(element, *, source="cordero2008", variant=None)`; per-source completeness in the loader; `SOURCES.yml` re-check (slice 02).
- `BondRule`, `BOND_RULES` and `infer_bonds(asset, scale=None, *, rule="cordero_scaled")` in `eta_chemkit.geom` (not re-exported at the top level; R7).
- Equivalence proofs: a frozen oracle of v0.3.0's `infer_bonds`; an attributed oracle of TSOpt's `_graph`; a live RDKit differential test (gated, required at the release gate), including an Eta-RxnCat allow-list.
- Deliberate amendments of the v0.3.0 tests listed in R6 (element-data and export pins).
- Follow-ups from `missions/release-0.3.0/NOTES.md` that fit: M2 and L5 (the top-level `covalent_radius` export and the README name list), L2 (element-data faults name their line), M9 (`__version__` against `importlib.metadata`), and the lore anchor refresh (R16).
- CHANGELOG `[0.3.1]`, README "Bond rules" section, `__version__ = "0.3.1"`, the Living Master Plan working-copy line.

### Out of scope (v0.3.1)

- Any change in Eta-TSOpt or Eta-RxnCat: no file, branch, test run or env sync there, and no message to their seats.
- Threading `rule` through `build_graph`, the ring scans or the Z-matrix builders. Callers pass `bonds=infer_bonds(asset, rule=...)`, which those APIs already accept.
- RxnCat's other RDKit use, `covalent_radius_angstrom` (`GetRcovalent`). It stays RxnCat's business. ChemKit's `covalent_radius(z, variant="l.s.")` with the default rows gives the same values for Z 1-96 (slice 04's Q-3 check), and the hand-off may say so (F-17).
- Bond orders, charges, valence, Hückel; RDKit's `useHueckel=True`, `useVdw=True` and bond-order paths.
- A user-defined rule with free parameters. The registry is closed; a new rule is a new decision.
- Atomic masses and vdW radii. RDKit's 1.9 Å radius for unknown elements (R12).
- The v0.6.0 RDKit adapter. The empty `[rdkit]` extra stays empty.
- Reference graph files for TJ to promote (R2).
- The other release-0.3.0 follow-ups (M3-M8, M10, L1, L3, L4, L6, test 0e's unprotected case). They stay in `missions/release-0.3.0/NOTES.md`.

## 4. User Stories (Atomic)

- **US1 (P0).** As a caller, I want `infer_bonds(asset)` and `infer_bonds(asset, 1.2)` to behave exactly as in v0.3.0, so that nothing I built moves. *Acceptance:* every v0.3.0 test of `infer_bonds`, `build_graph`, `map_conserved_core`, the ring scans and the Z-matrix passes unchanged; the element-data and export tests listed in R6 are amended as listed there and nowhere else. A frozen oracle (v0.3.0's `infer_bonds` body from `4274c03`) equals `infer_bonds(a)`, `infer_bonds(a, s)` and `infer_bonds(a, s, rule="cordero_scaled")` on the whole `Bond` tuple over the R4 sets (builders, the seeded set, the boundary set at the exact double limit and one ulp either side, every `scale` used in v0.3.0 tests). `infer_bonds(a, None)` now means the rule's own factor (it raised `INVALID_GEOMETRY_INPUT` in v0.3.0); that is the only call whose behaviour changes.
- **US2 (P0).** As a caller, I want `covalent_radius(z, source="pyykko2009")` so that I can read the TSOpt radii, cited. *Acceptance:* Z 1-118 return, for every Z, exactly the double that TSOpt's code computes from `_RADII_PM[Z-1]` at `56a8b81` (a test against the attributed oracle asserts all 118); `ELEMENT_DATA_SOURCES["pyykko2009"]` and the README say the values are Eta-TSOpt's transcription of Pyykkö & Atsumi 2009 at `56a8b81`; the Cordero default calls are unchanged; argument faults follow R10's matrix.
- **US3 (P0).** As a caller, I want `covalent_radius("Fe", variant="l.s.")` so that I can read the Cordero low-spin rows. *Acceptance:* Mn, Fe and Co `l.s.` rows return the Cordero Table 2 values, typed from the PDF under the v0.2.0 GO ruling with a per-value locator (`Table 2, p. 2836, row Fe l.s.`); the defaults stay high spin; `variant="h.s."` returns the default row; R10's matrix holds.
- **US4 (P0).** As the Eta-TSOpt lead, I want `infer_bonds(a, rule="pyykko_scaled")` to return exactly TSOpt's `covalent_graph(symbols, x)`, so that TS core matching does not move when we swap. *Acceptance:* zero edge differences against the attributed TSOpt oracle on every ChemKit builder structure, the R5 seeded and boundary sets, and the ADR-0016 allow-list at `56a8b81` (R3); the boundary pair of R9 bonds at the limit and not one ulp beyond.
- **US5 (P0).** As the Eta-RxnCat lead, I want `infer_bonds(a, rule="rdkit_connectivity")` to return exactly what RDKit's `DetermineConnectivity` gives through my `perceive_bonds`, so that my call sites can move behind a shim. *Acceptance:* implements §1's semantics with RDKit's insertion order (R8). The hand-pinned synthetic cases of R8 pass in the default suite, without RDKit. The live differential test (R2) finds zero edge differences against the attributed `perceive_bonds` oracle on every builder structure, the R5 seeded, H-cluster and boundary sets, and the ADR-0016 allow-list, with rdkit 2026.9.2 on Linux x86-64. The proof records the counts, with 0 skipped.
- **US6 (P0).** As a caller, I want a wrong rule call to fail with a structured error, so that I never get a silent fallback. *Acceptance:* an unknown rule name, or a `rule` that is not a `str`, raises `INVALID_GEOMETRY_INPUT` listing the `BOND_RULES` keys. A non-`None` `scale` with `rule="rdkit_connectivity"` raises `INVALID_GEOMETRY_INPUT`. `scale` with a scaled rule overrides its factor, under v0.3.0's `as_real_scalar(positive=True)` checks. An element with no radius in the rule's source raises `MISSING_ELEMENT_DATA` naming every such atom before any distance is computed (ADR-0011), for every rule, Z 97-118 under `rdkit_connectivity` included (R12).
- **US7 (P1).** As an agent, I want `BOND_RULES[name]` to expose the rule's fields, so that I can record which rule made a graph. *Acceptance:* `BondRule` is a FrozenModel (ADR-0002) with `name`, `radius_source`, `metal_variant` (`None` or `"l.s."`), `form` (`"scaled"`/`"additive"`), `factor`, `min_distance` (`None` or Å), `max_distance` (`None` or Å), `hydrogen_pass` (`"none"` or `"rdkit_quick_remove"`), `precision` (`"float64"`/`"float32_widened"`), `citation`; `BOND_RULES` is a read-only mapping with exactly three keys; values are picklable, hashable and equal after a pickle round trip.
- **US8 (P1).** As the Eta-RxnCat lead, I want the RDKit-compatible rule proven on structures Eta-RxnCat computed itself. *Acceptance:* an allow-list at one pinned eta-rxncat commit, built under R3's lineage rule, with each entry's provenance statement recorded; the live differential test finds zero edge differences on every listed structure. If no structure qualifies, the list is empty, the proof says why, and the hand-back to the lead says that RxnCat-side equivalence is still RxnCat's to prove.

## 5. Technical Specifications

### 5.1 Resolutions (one per red-team finding, and TJ's answer)

| R | Finding | Status | Resolution |
|---|---|---|---|
| R1 | F-05 (high), RT-Q1, Q-1 | resolved | **RDKit lives only in a separate, pinned check environment.** TJ's Q-1 answer allows RDKit and Pillow in ChemKit; the lead ruled that they stay test/tooling-only. A tracked `tools/rdkit_check/requirements.txt` pins `rdkit==2026.9.2`, `pillow==13.0.0` and numpy at the version `uv.lock` holds (exact `==` pins; `uv pip compile` output with hashes for the resolved tree). The environment is built in the scratch area, outside the repository, through the host heavy-job lane, and never in the project `.venv`: the licence gate (`tools/licence_gate.py`) reads the installed environment as well as `uv.lock`, so it must never run inside the check environment, and the check environment runs only the RDKit test module. `pyproject.toml` and `uv.lock` do not change, the `[rdkit]` extra stays empty, and the gate's allow-list stays as it is. **Licence record (slice 01, before any RDKit test code):** every package of the resolved tree (name, version, `License-Expression`/`License`/classifiers, how read), and every native library in `rdkit.libs/` and `pillow.libs/` (the upstream project the file comes from, its licence and where that licence was read: the project's licence file or the RDKit source tree's `External/` licence files at the tag, never the library's code). **Stop rule (lead):** a copyleft-only licence or an unidentifiable one stops slices 04-05. The builder writes the record, the lead asks TJ by letter, and slices 02-03 continue. A dual licence offering a permissive option is recorded with the option taken. A permissive licence that is not on the project list is recorded and allowed under TJ's answer ("RDKit and Pillow in ChemKit completely"), because these libraries ship inside those two wheels. |
| R2 | F-06, F-07, F-08, Q-1 | resolved | **A live differential test replaces promoted reference files.** Q-1 A needed reference graphs because ChemKit could not hold RDKit; TJ's answer removes that reason. `tests/rdkit_check/test_rdkit_equivalence.py` calls `pytest.importorskip("rdkit")` and compares `infer_bonds(a, rule="rdkit_connectivity")` with an attributed copy of eta-rxncat's `perceive_bonds` at `bec7fa5` (`tests/oracles/rxncat_perceive_bonds.py`, copied verbatim with a header naming the repository, path, commit and MIT; it imports rdkit lazily). The default suite (project env, no rdkit) collects the module and skips it with the reason `rdkit check environment not active`. With `CHEMKIT_REQUIRE_RDKIT_CHECK=1` set, a missing rdkit, or an unset `ETA_TSOPT_REPO`/`ETA_RXNCAT_REPO`, is a **failure**, not a skip. The release gate runs the module in the check environment with all three variables set, and its proof records "ran, N structures per set, 0 skipped" with the platform (`platform.platform()`, machine) and the rdkit version. Nothing is written to `tests/candidate_outputs/` or `tests/fixtures/`. No coordinates from Eta-TSOpt or Eta-RxnCat are committed: the tests read them at test time (R3). This deviates from the draft's Q-1 A reference files. It is resolver-derived from TJ's answer, and the lead may restore the files. |
| R3 | F-07, F-08 | resolved | **Pinned, read-only inputs with a lineage rule.** Eta-TSOpt: the ADR-0016 allow-list at `56a8b81` (the four paths and the checks of release-0.3.0 R1(a)), read by `git -C $ETA_TSOPT_REPO show 56a8b81:<path>`. Eta-RxnCat: an allow-list at one commit the builder pins (`ETA_RXNCAT_COMMIT` in the test module), read the same way from `ETA_RXNCAT_REPO`. An RxnCat entry is listed only if RxnCat's own metadata (a doc, a commit message or a generator name, quoted in the test module's comment and the proof) states that RxnCat computed it. Its whole input lineage must also be free of OIN-SMILES, a paper's SI, held-out data and third-party datasets. Unstated lineage means excluded. The builder chooses from metadata only (`git log`, `git ls-files`, docs), never by opening a candidate to judge it. Git is called with an argument list (no shell) and `-c core.fsmonitor=false`. A set variable whose repository lacks the pinned commit, or whose blob oid differs from the one pinned in the test module, is a failure. The ChemKit builder structures and the R5 sets are in-code and always run. |
| R4 | F-04 (high), F-01 | resolved | **The default is frozen by an oracle, not a metric.** `tests/oracles/chemkit_v030_infer_bonds.py` holds v0.3.0's `infer_bonds` body from `4274c03`, under a header naming its commit. It is compared on the whole `Bond` tuple with `infer_bonds(a)`, `infer_bonds(a, s)` and `infer_bonds(a, s, rule="cordero_scaled")` on: every builder structure in `tests/_geometry_builders.py`; the R5 seeded set; a boundary set with, for every element pair present in the builders, a pair placed at the exact double limit (`fl(scale*(r_i+r_j))` on the x axis, with the precondition that `sq <= limit*limit` holds and fails one ulp beyond) and one ulp either side; every `scale` value used in the v0.3.0 tests. `cordero_scaled` keeps v0.3.0's expression and its order exactly (`sq` summed per axis x, y, z; `limit = scale * (r_i + r_j)`; `sq <= limit * limit`). |
| R5 | F-03, F-04, F-09, F-15 | resolved | **Seeded and adversarial sets from project-owned formulas, with no RNG** (release-0.3.0 R9(c) style). Value `m` of a set comes from `frac((m+1)*0.6180339887498949)` (golden-ratio sequence). Sets: (a) 200 mixed-element boxes, 10-120 atoms, elements drawn from `H C N O F P S Cl Br Mn Fe Co Ni Pd Cs`, box sized for about 20% bonded pairs; (b) 200 H-cluster structures: 2-6 H within 0.5-1.3 Å of each other around one or two heavy atoms or metals, including H2 leaving a metal hydride; (c) the boundary pairs of R4 and R9 for each rule's own limit; (d) the 5.45 Å cap: a Cs-Fr pair (Cordero 2.44 + 2.60 + 0.45 = 5.49 Å) at 5.44, 5.45 and 5.47 Å, and a pair with one axis just above 5.45 Å (F-15). `tests/_bond_sets.py` holds the generators; the default suite uses them with each rule's oracle, and the RDKit module uses them live. |
| R6 | F-01 (high) | resolved | **The v0.3.0 tests that change, and how (and none other).** `tests/test_core_elements.py`: `test_csv_has_exact_header_and_96_rows_in_z_order` asserts the new layout: the Cordero group is Z 1-96 with one default each; the Pyykkö group is Z 1-118 with one default each; the l.s. rows are exactly Mn, Fe and Co. `test_covalent_radius_matches_its_csv_row` is parametrised over the Cordero default rows only, and a new test covers the Pyykkö rows. `test_variant_labels_are_exactly_the_agreed_rows` is keyed by `(z, source, variant)`, with the expected set `Csp3` C, `h.s.` and `l.s.` for Mn/Fe/Co. `tests/test_core_asset.py::test_public_exports_match_on_both_levels`: `__version__ == "0.3.1"` (slice 05); the `__all__` sets are unchanged (R7). `tests/test_geom_transforms.py::test_geom_package_exports_and_is_not_imported_by_the_top_level`: geom `__all__` gains `BondRule` and `BOND_RULES` (length 26); the top-level invariant stays. Any other v0.3.0 test that changes is a stop, reported to the lead. |
| R7 | F-02 (high) | resolved | **`BondRule` and `BOND_RULES` live in `eta_chemkit.geom` only** (defined in `geom/mapping.py`, re-exported from `eta_chemkit.geom`). The top level exports no geom name, and `import eta_chemkit` still does not import `eta_chemkit.geom` (the v0.3.0 invariant stands). |
| R8 | F-03 (high), F-16, Q-2 | resolved | **`rdkit_connectivity` emulates RDKit's insertion order; no code is copied.** The rule is written from the behaviour facts of §1 as confirmed by slice 01, not by porting `ProximityBonds.cpp`. RDKit is cited in the docstring with its tag. Its numeric constants (0.45, 0.16, 5.45, 29.7025) are cited facts of RDKit's behaviour, not copied code. Candidate pairs are produced in RDKit's enumeration order: atoms in index order, the 27 cell keys in RDKit's probe order, each bucket most-recently-inserted first, `j < i` only, with RDKit's handling of hash collisions. Each atom's adjacency list is then the order its bonds were added. The H pass runs steps A and B over those lists in index order, and a removal is visible to later atoms. Exact float ties go to the first in adjacency order, as in RDKit. So no divergence list is kept: any difference from RDKit is a defect. Pair test: float32 coordinates and radii widened to float64, the per-axis 5.45 Å check and then `MINDIST2 <= dist2 <= MAXDIST2` and `dist2 <= (r_i + r_j + 0.45)^2`, in the arithmetic order slice 01 records. The H-pass distance precision is recorded by slice 01 and pinned by the differential test. Enumeration uses the spatial hash only for ordering; the pair test stays blocked (ADR-0011 memory). **Hand-pinned synthetic cases** (default suite, literals derived from the semantics, then confirmed live): H between two heavy atoms (non-tie, and an exact tie); H2; an H with one H and one heavy neighbour (step A); an H with two H neighbours and one heavy neighbour where adjacency order decides step A with no tie; a bridging hydride between two Fe (l.s. radii); a pair at 0.39 Å and one at the 0.40 Å floor; the R5(d) cap cases. If a hand-derived literal disagrees with live RDKit, the builder stops and reports it to the lead; it does not re-pin. If exact emulation of the order proves infeasible, the builder also stops and reports (a replan), rather than narrowing the claim. |
| R9 | F-09 | resolved | **`pyykko_scaled` uses a blocked per-axis form**: `d = sqrt((dx*dx + dy*dy) + dz*dz)` per pair in `(block, n)` arrays, then `d <= factor * (r_i + r_j)`. The per-axis form avoids TSOpt's `(m, 3)` array, which would break ADR-0011's memory envelope. A test compares it bit for bit with `np.linalg.norm(diff, axis=1)` on the R5(c) near-boundary pairs, so a change in numpy's reduction order fails a test instead of moving graphs silently. The TSOpt oracle runs TSOpt's own code on every set. Boundary pair: atoms at `(0,0,0)` and `(L,0,0)` with `L = fl(1.30*(r_i+r_j))`. If TSOpt's norm of that pair is not exactly the limit, step `L` by `np.nextafter` until it is; the test asserts the precondition, then that the pair bonds and that one ulp beyond does not. |
| R10 | F-10 | resolved | **Element data per source, one lazy parse (ADR-0008 kept).** The loader parses the CSV once (cached) into `{(source, z, variant): value}` plus the default row per `(source, z)`. Completeness is checked per source: `cordero2008` Z 1-96, `pyykko2009` Z 1-118, each `(z, source)` with exactly one default; a source registered in `ELEMENT_DATA_SOURCES` with no complete range fails as `INVALID_ELEMENT_DATA`. Every `INVALID_ELEMENT_DATA` fault names its line or, for a completeness fault, the source and the missing Z (this also closes follow-up L2). `_RADIUS_RANGE (0.2, 2.7)` applies to every row. A Pyykkö value outside it is a stop, reported to the lead; the range is not widened. **Lookup matrix for `covalent_radius(element, *, source="cordero2008", variant=None)`:** an invalid element raises `INVALID_ELEMENT` (unchanged). A `source` that is not a registered id, or not a `str`, raises `MISSING_ELEMENT_DATA`, with the message listing the registered ids. A `variant` that is neither `None` nor a `str` raises `MISSING_ELEMENT_DATA`. `variant=None` returns the default row of `(z, source)`. A named variant returns that row if it exists, the default row included (`covalent_radius("Fe", variant="h.s.") == covalent_radius("Fe")`). A named variant with no row raises `MISSING_ELEMENT_DATA` naming the element, source and variant (`covalent_radius("Fe", source="pyykko2009", variant="l.s.")`, `covalent_radius("C", variant="l.s.")`). Z beyond the source's range raises `MISSING_ELEMENT_DATA` as today. No new error code: `ERROR_CODES` stays at 28. |
| R11 | F-11 | resolved | **The key stays `pyykko2009`, and the contract is "equals Eta-TSOpt".** `ELEMENT_DATA_SOURCES["pyykko2009"]` reads "Pyykkö P., Atsumi M., Chem. Eur. J. 2009, 15, 186-197, doi:10.1002/chem.200800987; values as transcribed in Eta-TSOpt src/eta_tsopt/coords/constants.py at 56a8b81 (MIT)". The builder confirms the DOI from the article's landing page or header, never a data table. Each row's locator reads `eta-tsopt src/eta_tsopt/coords/constants.py @56a8b81, _RADII_PM[Z-1]; Pyykkö & Atsumi 2009`. CSV values are written as the Å decimal of the pm integer (pm/100, exactly representable as the correctly rounded decimal), and the US2 test proves the parsed double equals TSOpt's computed double for all 118. The README states that the column is TSOpt's transcription. The copy is TJ's MIT code, with attribution in the commit message and the CSV locator. |
| R12 | F-10, draft §5.3 | resolved | **Z 97-118 under `rdkit_connectivity` raise `MISSING_ELEMENT_DATA`.** RDKit silently uses 1.9 Å there, and ChemKit does not reproduce a silent fallback. The README "Bond rules" section lists this divergence and R13's platform note. |
| R13 | F-14 | resolved | **Platform.** The equivalence claim is for Linux x86-64, where the rdkit manylinux wheel is built for baseline x86-64 and does not contract floating-point operations into FMA. The proof records the platform. The README says that on other platforms (arm64 macOS builds may contract `a*b+c`), RDKit itself can differ by an ulp on a boundary pair, and ChemKit matches the Linux x86-64 behaviour. |
| R14 | F-12 | resolved | **No home paths in tracked files.** Mission and slice texts name the host lane by name (`hacf-host.py job run`, its path in the seat brief), and the sibling repositories as `$ETA_TSOPT_REPO`/`$ETA_RXNCAT_REPO` or `<tsopt-repo>`. The check environment lives in the scratch area, and no path to it is tracked. |
| R15 | F-13 | resolved | **Blast radius includes the package inits** (§5.2): nodes `core`, `elements`, `eta_chemkit`, `geom`, `mapping`. The slices' `hacf_touches` list `src/eta_chemkit/__init__.py` (slice 05, `__version__`), `src/eta_chemkit/geom/__init__.py` (slice 03) and `src/eta_chemkit/core/__init__.py` (slice 02, only if an export changes; none is planned). |
| R16 | Lead's follow-ups | resolved | **Folded in:** release-0.3.0 PROGRESS "Merge / ship" is ticked in the resolve commit (shipped `4274c03`). **Lore anchor refresh** in slice 02: `python3 .agents/scripts/hyper_lore.py index` moves about 60 planned anchors of ADR-0001 to ADR-0017 to resolved anchors, now that their components and files exist. The builder runs it, checks that every move names a component or file that exists at HEAD (`hyper_ledger.py` / `git ls-files`), and commits `lore_hypergraph.yml` (and `lore/MAP.md`/`lore/CANON.md` if they change) as its own commit. It approves and rejects nothing. **M2 + L5:** the top-level `covalent_radius` export, shipped since v0.2.0 and used in the README, is kept as public API. The v0.2.0 SPEC's "exported from `eta_chemkit.core`" is read as a floor, not a limit, and the README's name list is corrected to match `__all__` (slice 05). **L2:** R10. **M9:** slice 05 adds a test that `eta_chemkit.__version__ == importlib.metadata.version("eta-chemkit")`. Every other follow-up stays in `missions/release-0.3.0/NOTES.md`. |
| R17 | F-17 | resolved | Out-of-scope note in §3: RxnCat's `covalent_radius_angstrom` stays RxnCat's. Slice 04's live Q-3 check records that ChemKit's rows match RDKit's `rCov` (float32 images) for Z 1-96, with l.s. for Mn/Fe/Co. |
| R18 | Q-3 | resolved | **The `rCov` cross-check is live and on float32 images.** In the check environment, `np.float32(covalent_radius(z, variant=...))` (the rule's choice of row) equals `np.float32(Chem.GetPeriodicTable().GetRcovalent(z))` for Z 1-96. Any mismatch other than spin is a stop, reported to the lead. ChemKit never takes a value from RDKit. |

### 5.2 Blast radius

`python3 .agents/scripts/hyper_ledger.py impact --files src/eta_chemkit/geom/mapping.py,src/eta_chemkit/core/elements.py,src/eta_chemkit/__init__.py,src/eta_chemkit/geom/__init__.py,src/eta_chemkit/core/__init__.py`:
- nodes `core`, `elements`, `eta_chemkit`, `geom`, `mapping`;
- blast radius `alignment`, `asset`, `core`, `elements`, `eta_chemkit`, `geom`, `graph`, `io_xyz`, `mapping`, `permutations`, `ring_scan`, `transforms`, `zmatrix`; unmapped none.

`geom/_graph.py` calls `infer_bonds(asset)` with the default rule, so `graph`, `ring_scan` and `zmatrix` keep their behaviour; US1 and R4 are the guard. The `elements` change is additive: `covalent_radius(z)` keeps its default behaviour, and the loader keeps ADR-0008's lazy, cached, `INVALID_ELEMENT_DATA` contract.

### 5.3 Execution checklist (slice order)

1. **01-rdkit-check-env** (spike): the pinned requirements file; build the environment through the lane; the R1 licence record; confirm §1's RDKit facts from source and record the hash, probe-order, collision, arithmetic and H-pass precision details (R8). No `src/` change.
2. **02-element-data**: the Pyykkö column and Cordero l.s. rows, the R10 loader and lookup matrix, `SOURCES.yml`, the R6 element-test amendments, the TSOpt radii oracle, and the lore anchor refresh (R16).
3. **03-bond-rule-api**: `BondRule`, `BOND_RULES` with `cordero_scaled` and `pyykko_scaled` (slice 04 adds the third entry, so no unimplemented rule is ever registered), `infer_bonds(rule=)`, `cordero_scaled` with the R4 oracle, `pyykko_scaled` with R9 and the TSOpt `_graph` oracle, the R5 sets, US6 errors, the geom export amendment.
4. **04-rdkit-connectivity**: the `rdkit_connectivity` entry and the R8 engine, its US6 errors, synthetic cases, the live differential module with the TSOpt allow-list, the R18 check. Waits on slice 01's record passing R1's stop rule.
5. **05-rxncat-set-and-release**: the R3 RxnCat allow-list and its live run (US8); CHANGELOG `[0.3.1]`, README "Bond rules" (divergences R12, R13), `__version__`, M9, M2/L5, the Living Master Plan line; release gates as in v0.3.0, with the gated RDKit run recorded (R2).

### 5.4 Contracts

```python
# eta_chemkit.core.elements
ELEMENT_DATA_SOURCES: dict[str, str]   # + "pyykko2009" (R11)
def covalent_radius(element: str | int, *, source: str = "cordero2008", variant: str | None = None) -> float

# eta_chemkit.geom.mapping (re-exported from eta_chemkit.geom only; R7)
class BondRule(FrozenModel): ...       # fields per US7
BOND_RULES: Mapping[str, BondRule]     # read-only; cordero_scaled, pyykko_scaled, rdkit_connectivity
def infer_bonds(asset: ChemicalAsset, scale: float | None = None, *, rule: str = "cordero_scaled") -> tuple[Bond, ...]
```

| Rule | radii | test | factor | floor / cap | H pass | precision | Z |
|---|---|---|---|---|---|---|---|
| `cordero_scaled` | cordero2008 defaults | `sq <= (f*(r_i+r_j))^2`, v0.3.0 order | 1.20 | none | none | float64 | 1-96 |
| `pyykko_scaled` | pyykko2009 | `sqrt((dx²+dy²)+dz²) <= f*(r_i+r_j)` | 1.30 | none | none | float64 | 1-118 |
| `rdkit_connectivity` | cordero2008, `l.s.` for Mn/Fe/Co | `dist2 <= (r_i+r_j+0.45)^2`, per-axis 5.45, `0.16 <= dist2 <= 29.7025` | +0.45 Å | 0.40 / 5.45 Å | `rdkit_quick_remove` (R8) | float32 widened | 1-96 |

Every rule returns `Bond`s with `i < j`, `order=1.0`, sorted by `(i, j)`, identical on every call; `asset.bonds` is ignored, as today.

### 5.5 Dependencies and licence checks

- Runtime: none new (numpy, pydantic). Dev group: unchanged. `pyproject.toml` dependency tables and `uv.lock` do not change; the licence gate passes with an unchanged allow-list.
- Check environment (R1): `tools/rdkit_check/requirements.txt`, never installed into the project env.
- Inputs by `git show` only: eta-tsopt `56a8b81` (`library/matcher.py`, `coords/constants.py`, the ADR-0016 allow-list); eta-rxncat `bec7fa5` (`mapping/report.py`) and the pinned allow-list commit.

| Item | Version / ref | Licence | How read (by whom) |
|---|---|---|---|
| Eta-TSOpt | `e397fed` (code at `56a8b81`) | MIT (TJ) | `git show HEAD:LICENSE` (architect, red team) |
| Eta-RxnCat | `bec7fa5` | MIT (TJ) | `git show HEAD:LICENSE` (architect, red team) |
| RDKit source | `Release_2026_09_2` | BSD-3-Clause | `license.txt` fetched before any source file (architect, red team) |
| RDKit wheel | 2026.9.2 | `License: BSD-3-Clause` (METADATA); bundled `LICENSE.md` MIT (PyPI packaging) | dist-info, plain read (architect) |
| Pillow | 13.0.0 | MIT-CMU; allowed by TJ's Q-1 answer | `License-Expression`, plain read (red team) |
| Bundled native libraries of rdkit and Pillow | as resolved | **to be recorded by slice 01 (R1)**: `rdkit.libs/` holds RDKit's own libraries plus boost 1.85 and libraries built from RDKit's `External/` code (e.g. Avalon, coordgen, maeparser, FreeSASA, InChI, RingDecomposerLib); `pillow.libs/` holds 18 image and font libraries (e.g. freetype, harfbuzz, libjpeg, libpng, libtiff, libwebp, openjpeg, lcms2, zstd) | file names listed by the resolver (directory listing only); licences not read yet |
| Pyykkö 2009 radii | Chem. Eur. J. 2009, 15, 186-197 | facts with citation; TJ's OPEN-2 allowance | via TSOpt's MIT transcription (R11) |
| Cordero 2008 l.s. rows | doi:10.1039/b801115j | already ruled (OPEN-2 "A", v0.2.0 GO "A") | the PDF at the two exact v0.2.0 GO paths only |

## 6. Negative Constraints

- **DO NOT** change `infer_bonds(asset)`'s or `infer_bonds(asset, scale)`'s output, or ADR-0011's comparison form and arithmetic order for `cordero_scaled`.
- **DO NOT** add RDKit, Pillow or anything that pulls them to `pyproject.toml`, `uv.lock`, the project `.venv` or any import under `src/`; a test asserts that no module under `src/` imports `rdkit`, and `import eta_chemkit` loads no rdkit.
- **DO NOT** run the licence gate, or the whole suite, inside the RDKit check environment; it runs `tests/rdkit_check/` only.
- **DO NOT** copy RDKit code. Its constants in the rule are cited behaviour facts with the tag. RDKit's values are a cross-check only (R18); ChemKit never takes a value from it.
- **DO NOT** write, branch, commit, run tests, sync environments or run jobs in eta-tsopt or eta-rxncat; read only with `git -C <repo> show|log|ls-files`; never message their seats.
- **DO NOT** read eta-tsopt held-out paths, `benchmarks/sets/**` or anything Transition1x-derived, or any eta-rxncat structure outside R3's lineage rule; never open a candidate structure to judge its provenance.
- **DO NOT** read `spec/archive/` or `tests/candidate_outputs/`, any `Eta_Scripts` folder, OIN-SMILES or `oin-*` paths; never list or search `~/Documents`; open the Cordero PDFs only by the two exact v0.2.0 GO paths.
- **DO NOT** commit Eta-TSOpt or Eta-RxnCat coordinates, or write `tests/fixtures/` or `tests/candidate_outputs/`.
- **DO NOT** silently fall back: a missing radius, unknown rule, source or variant, or an invalid combination raises a structured error.
- **DO NOT** let a gated test pass by skipping at the release gate (`CHEMKIT_REQUIRE_RDKIT_CHECK=1`).
- **DO NOT** run anything outside the host heavy-job lane, use a GPU, or put home paths or hostnames in tracked files.
- **DO NOT** add masses, vdW radii, bond orders, or `rule` to `build_graph`/scans/builders.
- **DO NOT** amend a v0.3.0 test other than those R6 lists.

## 7. Risks & Mitigation

| Risk | Mitigation |
|---|---|
| A bundled native library in rdkit or Pillow is copyleft-only or unidentifiable | R1: slice 01 records every library before any RDKit test code; a hit stops slices 04-05 only, and the lead asks TJ by letter |
| RDKit's insertion order (spatial hash, LIFO buckets, collisions) is not reproduced exactly, and step A or a tie picks a different neighbour | R8: slice 01 confirms the facts from source; the emulation is checked live on the R5(b) H-cluster sets and adversarial order cases; a difference is a defect, and infeasibility is a replan, not a narrowed claim |
| An ulp-level boundary flip makes "equivalent" fail | Precision and arithmetic order are part of each rule (R4, R8, R9); boundary sets at the exact limit and one ulp either side |
| numpy changes `linalg.norm`'s reduction order | R9's bit-for-bit comparison test fails first |
| Gated tests skip silently and a slice passes with half its proof unrun | R2: `CHEMKIT_REQUIRE_RDKIT_CHECK=1` at the release gate; the proof records counts and 0 skipped |
| RxnCat structure provenance is unclear, or OIN-derived upstream | R3's lineage rule; unstated means excluded; an empty list is reported, not padded |
| RDKit differs by platform (FMA) | R13: the claim is scoped to Linux x86-64 and the README says so |
| A Pyykkö value falls outside `_RADIUS_RANGE` | R10: stop and report; never widen silently |
| TSOpt's radii or rule change after `56a8b81` | Pinned commit; the swap-time re-check belongs to TSOpt |
| The check environment's rdkit is resolved differently later | Exact pins with hashes (R1); the proof records the resolved tree |

## 8. Success Metrics

- US1: the frozen oracle equals the default and `cordero_scaled` on every R4 set, zero differing `Bond` tuples; every v0.3.0 test outside R6 passes unchanged.
- US4: zero edge differences against the TSOpt oracle on every builder structure, R5 set and ADR-0016 structure.
- US5 and US8: zero edge differences against live RDKit through the `perceive_bonds` oracle on every set, on Linux x86-64, with the counts and 0 skipped recorded in the release-gate proof.
- The licence gate passes with an unchanged allow-list; `uv.lock` and `pyproject.toml` dependency tables unchanged; `import eta_chemkit` loads no rdkit; slice 01's licence record has no copyleft-only or unknown entry (or TJ's letter on it is quoted).
- `infer_bonds` on 1e4 atoms, per rule: time and `tracemalloc` peak recorded in the proof against ADR-0011's envelope (≤ 1.5x of 0.84 s, ≤ 120 MB); informational, not asserted (the lane's load varies).

## Slices

<!-- BEGIN HACF GENERATED: slices -->
| id | slice | intent |
|---|---|---|
| OPR.0.3.1.1 | slices/01-rdkit-check-env | Pin and build the separate RDKit check environment outside the repository, record the licence of every package and bundled native library in it under the lead's stop rule, and confirm from RDKit source the behaviour facts rdkit_connectivity must emulate; nothing under src/ changes. |
| OPR.0.3.1.2 | slices/02-element-data | Add the pyykko2009 covalent-radius column (Eta-TSOpt's transcription, attributed) and the Cordero 2008 low-spin rows for Mn, Fe and Co, with covalent_radius(source=, variant=) under one lazy, per-source-checked parse that keeps every default call unchanged, and refresh the lore anchors. |
| OPR.0.3.1.3 | slices/03-bond-rule-api | Add BondRule, the read-only BOND_RULES registry and infer_bonds(asset, scale=None, *, rule='cordero_scaled') to eta_chemkit.geom, with cordero_scaled proven bit-identical to v0.3.0 by a frozen oracle and pyykko_scaled proven equal to Eta-TSOpt's _graph by an attributed oracle. |
| OPR.0.3.1.4 | slices/04-rdkit-connectivity | Register rdkit_connectivity and implement it in pure numpy from the confirmed RDKit behaviour facts, with RDKit's insertion order, float32 widening, floor, cap and hydrogen pass, proven by hand-pinned synthetic cases and a live differential test against RDKit 2026.9.2 through an attributed copy of Eta-RxnCat's perceive_bonds. |
| OPR.0.3.1.5 | slices/05-rxncat-set-and-release | Prove rdkit_connectivity live on an Eta-RxnCat allow-list built under the lineage rule, then release v0.3.1 with CHANGELOG, a README Bond rules section stating the RDKit divergences, __version__, the M2/L5/M9 follow-ups and the Living Master Plan line, under v0.3.0's release gates plus the required RDKit run. |
<!-- END HACF GENERATED: slices -->

## Status

- compiled
