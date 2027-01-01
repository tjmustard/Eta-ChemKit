# Red Team Report: v0.6.0 Draft PRD (optional RDKit adapter)

**For:** `/hyper-resolve`, which triages these findings into the release-0.6.0 mission and its slices.
**Input:** `spec/active/Draft_PRD.md` at 9238dce (branch `feature/v0.6.0-adapters`).
**Also read (read-only):** `AGENTS.md`, `docs/handoff/v0.6.0.md`, the lead's rulings
(`lead-rulings.md`, 01-01 08:07Z), `spec/compiled/architecture.yml` through `hyper_ledger.py impact`,
`hyper_lore.py list --json` (37 nodes, all PROPOSED, all `origin: agent`, so **no lore node is binding**;
the ADRs cited are context), and the shipped code at HEAD (v0.5.0 source, unchanged since 93e0a2f).
**Not read:** `spec/archive/`, `tests/candidate_outputs/`, RDKit's source, OIN-SMILES or any `oin-*` path,
an `Eta_Scripts` folder. No third-party code or data was opened, so there is no licence check to record.
RDKit behaviour below is taken from its published API as commonly documented. Where a finding depends
on RDKit behaviour the docs may not state, it says so, and the builder must confirm it from the docs
or in the live module.
**Code graph:** `hyper_codegraph.py search` answered (backend `codebase-memory-mcp`); call sites were
confirmed with `grep` over `src/` and `tests/`.

## Findings summary

Severity: **high** blocks a slice or makes a stated guarantee false. **Medium** is a silent loss or an
unspecified contract the builder would have to invent. **Low** is wording, a test gap or an NFR.

| ID | Sev | Section | Finding |
|---|---|---|---|
| RT-01 | high | 5.2 / lead ruling | `tests/test_records.py:112` pins `names[-6:]` to end at `INVALID_RECORD`. Appending four codes breaks it. This is a sixth edit to an older test, beyond the five count pins and `_EXPECTED_CODES`. Under the lead's ruling ("anything else in an older test is a stop"), it stops slice 01. |
| RT-02 | high | 5.3 `from_smiles` step 5, 5.4 | The stereo check compares whole-molecule canonical isomeric SMILES after assigning stereo from 3D. 3D assignment also sets the centres the input left unspecified. So every SMILES with an unspecified stereocentre or stereo double bond (for example `CC(O)CC`) fails with `EMBED_FAILED`. This contradicts 5.4 ("the seed decides them, and they are not flagged"). |
| RT-03 | high | Q-1 A, 5.3 `to_rdkit_mol` | No rule covers an asset whose `formal_charges` is `None`, which is every v0.5.0 asset, every XYZ read and every z-matrix build. With `charge != 0`, "from `formal_charges`" has nothing to read. Setting every atom to 0 builds a molecule whose total charge differs from `asset.charge`, and sanitization can still accept it. That is a silent wrong charge. |
| RT-04 | high | Q-1 A, 5.7, 8 | ADR-0035 (PROPOSED): "a new field means a new schema, which old readers refuse explicitly". A runner record whose `input_asset` carries `formal_charges` is still stamped `ck-record/1`. v0.5.0's `read_jsonl` then rejects it as "not a valid CalculationRecord" (`extra="forbid"`), not as an unknown schema. The draft keeps byte-identity only for the `None` case. |
| RT-05 | medium | Q-1 A, 5.3 step 4 | The draft never says whether the converter writes `formal_charges` as `None` or as a tuple of zeros for a neutral molecule. If it writes zeros, every adapter asset gets the new JSON key (RT-04 applies to every adapter asset). It would also never equal the same structure read from XYZ, and US6's "equals `a`" depends on the rule. |
| RT-06 | medium | Q-1 A, 5.7 | `permutations.py:205` rebuilds `ChemicalAsset` field by field. If it is not changed, `formal_charges` silently becomes `None` under every reindexing. The draft allows "dropped with a stated reason", which contradicts section 6 ("never a dropped … charge site"). A permutation is lossless by nature, so it must carry the charges through. |
| RT-07 | medium | Q-1 A, US10 | A wrong `formal_charges` length is given `INVALID_CHARGE`. Step 2 of the validator (ADR-0001) already reports a per-atom length disagreement (`atom_map_ids`) as `LENGTH_MISMATCH`. The two rules conflict, and ADR-0001's fixed order decides which code wins. |
| RT-08 | medium | Q-1 A | The draft names no way to leave a field out of the JSON dump when it is `None`. `model_dump_json()` writes `"atom_map_ids": null` today, and `exclude_none` would also drop that key, changing v0.5.0 bytes. The mechanism must work at the declared floor `pydantic>=2.6` (field-level `exclude_if` is newer than 2.6). It must also leave `model_dump()` and `model_copy` (`dict(self)`) behaving as before. |
| RT-09 | medium | D-2, 5.3 `to_rdkit_mol` step 4, US6 | Default sanitization re-perceives aromaticity, so `from_rdkit_mol` re-kekulizes, and RDKit picks the Kekulé form. Nothing in the docs promises it gives back the asset's form. If it does not, the round trip (US6) fails, and `diff_topology(bonds="asset")` reports changed bond orders for the same molecule. Fix: sanitize without the aromaticity step (RDKit's documented `SanitizeFlags`), keeping the Kekulé form as given. |
| RT-10 | medium | D-2, 5.3 | Under `graph_key(bonds="asset")`, two spellings of one polycyclic aromatic (for example naphthalene written in different atom orders) can get Kekulé forms that are not equivalent, so their keys differ. The default `bonds="infer"` is not affected. Neither the draft nor the README plan states this. |
| RT-11 | medium | D-3 | With `embed_3d=False`, stereo is dropped without warning: the asset holds no stereo, and only the raw SMILES in provenance shows it existed. RDKit depictions also draw every bond about 1.5 units long (C–H included), so these coordinates are not in Å. The `ChemicalAsset` docstring says coordinates are in Å, and `preflight` / runners infer bonds from distances. |
| RT-12 | medium | 5.3 `to_rdkit_mol` step 4 | "Assign stereo from 3D unless every z is exactly 0.0" treats any flat 3D structure as 2D. A planar E/Z alkene that has been aligned into the xy-plane loses its E/Z without warning. Use `provenance["coords_kind"]` or the conformer's 3D flag instead. |
| RT-13 | medium | 5.3 `from_rdkit_mol` step 5 | Provenance inherited from `eta_chemkit_provenance` keeps `smiles`, `embed_method`, `embed_seed` and `embed_threads`. Those are `from_smiles`-only keys, and nothing overwrites them. An asset whose coordinates the caller has since changed would still claim a seeded ETKDG embedding, so its reproducibility record is false. Clear every adapter key first. |
| RT-14 | medium | 5.3 | "Raise only `ChemKitError`" has gaps. (a) A malformed `eta_chemkit_provenance` property (bad JSON, or values that are not strings) makes `ChemicalAsset` raise a Pydantic `ValidationError` at step 0. (b) `_backend.require` catches only `ImportError`; a broken native install can raise other exceptions (for example a numpy ABI mismatch or an `OSError`). (c) An unsanitized molecule makes implicit-H queries raise RDKit errors, and the draft does not say which code that maps to. |
| RT-15 | medium | 5.3 `from_rdkit_mol` step 4 | The `eta_chemkit_multiplicity` property is trusted over radical electrons even when it is stale (the caller edited the molecule). Per-atom radical sites are lost in `to_rdkit_mol` (US6 does not list them). The high-spin reading makes a singlet biradical or carbene a triplet, and nothing marks that. |
| RT-16 | medium | D-1, R-table row 7 | `suggested_fix` points callers to `Chem.AddHs(mol, addCoords=True)`, but nothing proves `from_rdkit_mol` accepts that result. The H-count predicate is unspecified: implicit count, explicit count (for example `[nH]`, `[NH4+]`) or total. If the remedy fails, the commonest call fails. |
| RT-17 | medium | 5.3 `from_rdkit_mol` | Inputs not covered: query molecules (`MolFromSmarts`), a 2D conformer (labelled `rdkit_conformer` whatever the Is3D flag says), chiral tags that disagree with the conformer's geometry (the geometry wins without warning), enhanced stereo groups, and substance groups. |
| RT-18 | low | 5.3 step 2 | Silencing "RDKit's log for the call" changes process-wide log state: it races other threads and can re-enable logging the caller had turned off. Prefer RDKit's scoped log blocker, if the docs cover it, or state that the adapter is not thread-safe. |
| RT-19 | low | 5.2, 7 | A 100,000-character SMILES is accepted, but nothing bounds the atom count or the embed time (the risk table leaves timeouts to the caller). The SMILES is also copied whole into provenance, every record and the molecule property. Cap the echo length in error messages. Consider an atom cap or a documented `maxIterations`. |
| RT-20 | low | 5.3 `to_rdkit_mol` step 3 | A bond order of 1.5 is mapped to aromatic without setting the atoms' aromatic flags, and `from_rdkit_mol` never emits 1.5, so it cannot round-trip. An asset with no bonds (from XYZ) becomes a molecule of zero-valent atoms, accepted without warning. |
| RT-21 | low | US1, US2, 5.5 | US1 should also import `eta_chemkit.adapters.rdkit_adapter` directly and read `eta_chemkit.adapters.from_smiles` (which loads the module) with the raising fakes in place. "rdkit absent" should be forced (`sys.modules["rdkit"] = None`) rather than assumed from the environment. US4's fresh-process run should set a different `PYTHONHASHSEED`, to prove the hash-seed claim. |
| RT-22 | low | 5.2 | `logging/records.py`'s table is "not changed" in the source, but `PREFLIGHT_FAILED`'s allowed set is computed (`ERROR_CODES - runner codes`). It therefore grows by the four new codes. This is harmless, but the draft should state it. |
| RT-23 | low | 1 deviations, 8 | Not in the deviations table: the keyword-only `conf_id`, and the reading of the handoff's "Mocked … round-trip tests" (the draft's fakes prove the boundary only). US3's "preflight reports no ERROR" names no `bonds=` source or profile. |
| RT-24 | low | 5.4 | Provenance records only the method, seed and threads. If the adapter changes any ETKDGv3 default (for example chirality enforcement or random coordinates), the record cannot reproduce the embedding. Either state that none is changed, or record the ones that are. |

**Counts:** 4 high, 13 medium, 7 low (24 findings).

**Lead rulings, checked:**
- **Q-1 A:** upheld on conditions: RT-03, RT-04, RT-05, RT-06, RT-07 and RT-08 must be resolved in slice 02.
  The default that `graph_key` ignores `formal_charges` is **upheld**. R9 / ADR-0026 key elements, bond orders
  and (charge, multiplicity); moving the key would bump `ck1`, and a charge-site change without a bond change is rare. Add a test
  that `graph_key` and `diff_topology` give the same result with and without `formal_charges`, and say so in the README.
- **Q-2 A:** upheld.
- **52 → 56 with five pins plus `_EXPECTED_CODES`:** **challenged.** It is incomplete (RT-01). The draft's section 6
  ("only the five count pins and the version pin move") also forbids the `_EXPECTED_CODES` edit the lead allows,
  so the draft and the ruling disagree.
- **D-1, D-2, D-4, D-5:** upheld, with RT-16 (D-1) and RT-09 / RT-10 (D-2).
- **D-3:** **challenged** (RT-11).

**Needs TJ:** none strictly. **RT-04** changes the public record format (`ck-record/1` versus a
`ck-record/2`), and the repository is public, so I recommend sending it to TJ as an FYI with the lead's choice.
Everything else is the lead's or resolve's.

---

## Intent & 1. Introduction & Goals Analysis
* **Clarifying Questions:**
  - The handoff's acceptance criterion says "Mocked/installed round-trip tests pass", but the draft's fakes prove only
    the boundary (5.1). Is "installed" alone taken as meeting it? Record that reading as a deviation (RT-23).
  - `conf_id` is an addition to the handoff's `from_rdkit_mol(mol)` signature but is missing from the deviations table (RT-23).
* **What-If Scenarios:**
  - An Eta-RxnCat migration (v0.9.x) feeds `from_rdkit_mol` the implicit-H molecules it builds today. D-1 refuses all of
    them, so the migration hangs on the suggested fix working (RT-16).
* **Points for Improvement:**
  - Complete the deviations table (conf_id, the mocked round-trip reading).

## 2. Confidence Mandate (Q-1, Q-2, D-1..D-5) Analysis
* **Clarifying Questions:**
  - Q-1 A: for a neutral molecule, is `formal_charges` `None` or all zeros (RT-05)? And what does `to_rdkit_mol` do with
    `None` when `charge != 0` (RT-03)? Recommended: write `None` when every charge is 0. In `to_rdkit_mol`, treat `None`
    as all zeros when `charge == 0`, and raise `UNSUPPORTED_STRUCTURE` when `charge != 0` ("per-atom charges unknown").
  - Q-1 A: which code does a length fault take, `LENGTH_MISMATCH` (step 2) or `INVALID_CHARGE` (RT-07)? Recommended:
    check the length in step 2 with the other per-atom lengths; check the sum and integer type in step 10 with `INVALID_CHARGE`.
  - Q-1 A: what is the JSON-omission mechanism, and is it proven at `pydantic>=2.6` (RT-08)?
  - D-3: should `embed_3d=False` with a stereo SMILES refuse, or mark it (RT-11)?
* **What-If Scenarios:**
  - An agent runs `XtbRunner` on `from_smiles("[NH4+]")`, and the record is read later by a v0.5.0 install. It fails
    with a validation error instead of a clean "unknown schema" (RT-04).
  - A caller builds a carbocation asset by hand with `charge=1`, `formal_charges=None`. `to_rdkit_mol` writes all zeros,
    sanitization accepts the undervalent carbon (no implicit Hs allowed), and the RDKit molecule is neutral while its
    `eta_chemkit_charge` property says +1 (RT-03).
  - `from_smiles("C[C@H](O)C=CC", embed_3d=False)` gives an asset with no stereo. It is sent to a runner, whose
    inferred-bond preflight reads the 1.5-unit depiction bonds as stretched C–H bonds or clashes (RT-11).
* **Points for Improvement:**
  - RT-04: either bump to `ck-record/2` when any embedded asset carries `formal_charges` (the ADR-0035 rule), or
    supersede ADR-0035's "new field means new schema" by a proposed lore node stating the forward-compatibility break,
    and say in the README that v0.5.0 readers cannot read such records. Resolve chooses; TJ gets it as an FYI.
  - D-3, the minimum: `provenance["stereo"] = "not_encoded"` whenever the input SMILES had stereo and `embed_3d=False`,
    and the README says depiction coordinates are not Å geometry and not runner input. The stricter option:
    `UNSUPPORTED_STRUCTURE` for stereo SMILES with `embed_3d=False`.

## 3. Scope Analysis
* **Clarifying Questions:**
  - Item 3 says "Four new error codes (52 to 56)". Is that codes 53–56 with the count going 52 → 56? Write it as
    "the count goes from 52 to 56".
* **What-If Scenarios:**
  - Query molecules are out of scope (SMARTS), but nothing stops `from_rdkit_mol(Chem.MolFromSmarts(...))` (RT-17).
* **Points for Improvement:**
  - State that `from_rdkit_mol` refuses query molecules, 2D conformers (or labels them `2d_conformer`), enhanced stereo
    and substance groups, each with `UNSUPPORTED_STRUCTURE` (RT-17).

## 4. User Stories Analysis
* **Clarifying Questions:**
  - US3: is `preflight` run with `bonds="asset"`, `"infer"` or both, and with which profile (RT-23)? Recommended: both,
    `organic`.
  - US5: do mapped hydrogens survive "Hs removed" in the canonical comparison? A mapped `[H:5]` kept on one side only
    would make the SMILES differ. Confirm from the docs of RDKit's H removal.
  - US6: what does "equals `a` in every field" mean for `formal_charges` of `None` versus all zeros (RT-05)?
* **What-If Scenarios:**
  - US5 passes on a fully specified test set, while the shipped check rejects `CC(O)CC` (RT-02). The live set has no
    unspecified centre, so this goes unseen.
  - US6 passes with benzene and toluene, whose Kekulé forms are all equivalent, and fails on naphthalene or
    azulene (RT-09).
* **Points for Improvement:**
  - Add to the US3/US5 live set: one SMILES with an unspecified stereocentre, one with an unspecified double bond, and one
    polycyclic aromatic whose Kekulé forms are not all equivalent.
  - US6: add an asset whose Kekulé form is not the one RDKit would choose (RT-09), plus the `None`/zeros case.
  - US7: add query molecules, a 2D conformer, a malformed provenance property, and an unsanitized molecule.
  - US10: add "reindexing (`IndexPermutation.apply`) permutes `formal_charges`" (RT-06), and "`graph_key`/`diff_topology`
    are unchanged by `formal_charges`".

## 5.1 Architecture and trade-offs Analysis
* **Clarifying Questions:**
  - `_backend.require` catches `ImportError` only. What does it do with a backend whose import raises anything else
    (RT-14b)?
* **What-If Scenarios:**
  - The caller's RDKit wheel was built for numpy 1.x, and the environment has numpy 2. The import raises a
    non-ImportError (or prints and raises), so a raw exception escapes every adapter function.
  - A file named `rdkit.py` in the working directory is imported as the backend. This is ordinary Python behaviour,
    but the README should say the backend is whatever `import rdkit` resolves to.
* **Points for Improvement:**
  - `require` catches `Exception` at import. `ImportError` maps to `MISSING_OPTIONAL_BACKEND`; anything else maps to
    `MISSING_OPTIONAL_BACKEND` with "import raised <type>", also `from None`. Hand back a broken install as "not usable",
    never as a traceback.
  - The lazy-import test (US1): see RT-21.

## 5.2 Error codes Analysis
* **Clarifying Questions:**
  - Has the lead ruled on the `tests/test_records.py:112` tail-name pin (RT-01)? The least-meaning change is to keep
    its assertion about the v0.5.0 six (as `names[-10:-4]`), with the new four pinned in `tests/test_adapters.py`. It is
    still a sixth edit, so it needs the lead's word before slice 01.
* **What-If Scenarios:**
  - The builder follows section 6 literally ("only the five count pins and the version pin move"). It cannot append to
    `_EXPECTED_CODES` or touch line 112, so slice 01 cannot pass part 2.
* **Points for Improvement:**
  - List all seven edits to older tests by file and line in 5.2: five `len(ErrorCode)` pins; `_EXPECTED_CODES`
    (`tests/test_core_asset.py:143`); the tail-name list (`tests/test_records.py:112`). Align section 6 with that list.
  - State that `PREFLIGHT_FAILED`'s computed allowed set grows by the four codes (RT-22).

## 5.3 Function contracts Analysis
* **Clarifying Questions:**
  - `from_smiles` step 5: is the stereo comparison restricted to the stereo elements the input specified (RT-02)?
    Recommended: compare the input's specified elements, centre by centre and bond by bond, with those perceived from
    3D, all on the input's atom indices. Leave unspecified ones out of the comparison, as 5.4 promises.
  - `from_rdkit_mol` step 2: which RDKit H-count predicate defines "implicit or count-only hydrogens" (RT-16)?
  - `from_rdkit_mol` step 4: when does the multiplicity property win over the radical count (RT-15)? Recommended: use
    the property only when its parity agrees with the molecule's electron count; otherwise raise `UNSUPPORTED_STRUCTURE`
    naming both values.
  - `to_rdkit_mol` step 4: which sanitize operations run (RT-09)?
  - What happens to a provenance property that fails to parse (RT-14a)?
* **What-If Scenarios:**
  - A caller runs `from_smiles` → `to_rdkit_mol` → RDKit edits → `from_rdkit_mol`. The new asset keeps the old
    `smiles` and `embed_seed` (RT-13) and the old multiplicity (RT-15).
  - A caller aligns an asset of 2-butene into the xy-plane (all z = 0.0) and calls `to_rdkit_mol`. E/Z is never
    assigned (RT-12).
  - A caller's molecule has chiral tags for R, but its conformer is the S geometry. The asset silently becomes S
    (RT-17).
* **Points for Improvement:**
  - RT-09: `to_rdkit_mol` sanitizes without aromaticity perception, so the asset's Kekulé bonds are the molecule's bonds.
    Drop the 1.5 → aromatic mapping, or specify atom flags for it (RT-20).
  - RT-13: `from_rdkit_mol` removes every key of the 5.4 table from the inherited provenance before it sets its own.
  - RT-14: parse the provenance property in the adapter. Anything but a JSON object of string pairs raises
    `UNSUPPORTED_STRUCTURE` ("eta_chemkit_provenance is not a string map"), before `ChemicalAsset` is built.
  - RT-16: a live test that `from_rdkit_mol(Chem.AddHs(Chem.MolFromSmiles(s), addCoords=True))` succeeds for the US3 set.
    If it does not, D-1's remedy is wrong.
  - RT-20: refuse a bond-less asset with more than one atom in `to_rdkit_mol`, or state in the README that the molecule is
    chemically meaningless.

## 5.4 Provenance and reproducibility Analysis
* **Clarifying Questions:**
  - Does the adapter change any ETKDGv3 default (RT-24)?
  - The claim "bitwise-identical in any process" is tested with one second process. Is a different `PYTHONHASHSEED`
    set for it (RT-21)?
* **What-If Scenarios:**
  - A minor RDKit update changes an ETKDGv3 default. `rdkit_version` records the version, so the README's "not across
    versions" holds. But the stereo check could start rejecting a molecule that passed before, and nothing detects it
    short of the live module.
  - Two callers embed `OCC` and `CCO` with the same seed and get different geometries. This is stated and correct, but
    `graph_key(bonds="asset")` may differ too for the polycyclic case (RT-10), which is not stated.
* **Points for Improvement:**
  - Add RT-10 and the D-3 limits to the README's "Not reproducible / not preserved" list.
  - Cap the SMILES echoed in error messages (for example, the first 200 characters plus the length) (RT-19).

## 5.5 Tests and suite parts Analysis
* **Clarifying Questions:**
  - Part 2 is an explicit file list plus `tests/rdkit_check` (release-0.5.0 R18). Confirm that `tests/test_adapters.py` is
    not added to part 2's list, and that the new live module is the only new skip (7). The draft implies both; state them.
* **What-If Scenarios:**
  - The core suite runs on a developer machine where a user-site `rdkit` exists. "rdkit absent" then isn't, and US2
    passes or fails depending on the machine (RT-21).
* **Points for Improvement:**
  - Force absence with `sys.modules["rdkit"] = None` in a subprocess, and force the raising case with a fake on `sys.path`.
  - The live run records RSS and wall time (as drafted). Add a per-test wall-time guard, so an ETKDG stall fails rather
    than holding the lane lease.

## 5.6 OIN seam Analysis
* **Clarifying Questions:** none. The seam designs nothing for OIN and reads no OIN code; this is compliant with the hold.
* **What-If Scenarios:**
  - A future `oin_smiles` backend raises a non-ImportError at import. RT-14b's fix covers it too, with no change to `_backend`.
* **Points for Improvement:** none beyond RT-14b.

## 5.7 Blast radius Analysis
`hyper_ledger.py impact --files src/eta_chemkit/core/asset.py` → nodes `[asset]`. Its blast radius: `alignment, asset, core,
geom, graph, io_xyz, logging, mapping, permutations, ring_scan, runners, transforms, validators, zmatrix`.
* **Clarifying Questions:**
  - For each `ChemicalAsset` build site, is `formal_charges` carried, permuted or dropped, and is the drop stated?
    The sites are: `core/permutations.py:205` (rebuilds field by field), `core/io_xyz.py:239` (XYZ reader),
    `geom/zmatrix.py:462`, `runners/contract.py:831` (output geometry), `validators/preflight.py:452` (mapping input),
    and `geom/transforms.py:67,117` (`model_copy`, which carries it through).
* **What-If Scenarios:**
  - A caller reindexes a zwitterion with `IndexPermutation`. Without a change, the result has `formal_charges=None`
    and validates. Charge sites are lost with no error (RT-06).
  - `model_copy(update={"charge": 1})` on an adapter asset now raises `INVALID_CHARGE` (the sum no longer matches). This is
    a behaviour change for an existing API call; it is correct, but state it in the CHANGELOG.
* **Points for Improvement:**
  - Permutations must permute (RT-06). XYZ, z-matrix and runner output may drop `formal_charges`, with the drop stated in
    the README alongside the existing "XYZ drops bonds and `atom_map_ids`".
  - Record schema: RT-04.

## 5.8 Open follow-ups Analysis
* **Clarifying Questions:** none.
* **What-If Scenarios:**
  - 0.4.0 (a), the licence gate cannot read `dist-info/sboms`. The draft is right that v0.6.0 adds no package to the
    project environment. The check environment's rdkit wheel bundles native libraries under letter "1" (ADR-0020), and
    `requirements.txt` is unchanged (checked: rdkit 2026.9.2, numpy 2.5.5 and pydantic 2.14.4 are pinned). So the
    SBOM gap grows no further here.
* **Points for Improvement:** none.

## 5.9 Execution checklist Analysis
* **Clarifying Questions:**
  - Slice 01 cannot pass part 2 until RT-01 is ruled on. Should the ruling come before resolve compiles slice 01?
* **What-If Scenarios:**
  - Slice 02 grows, because RT-03 to RT-08 land on it, and it touches the whole-graph node `asset`. Slices 03 and 04 depend
    on its None/zeros rule (RT-05). Slice 03 cannot follow the "A and C differ only in the (Q-1) items" default if
    RT-05 is undecided.
* **Points for Improvement:**
  - Put the RT-05 and RT-03 rules in the mission SPEC, not only in slice 02, because slices 03 and 04 consume them.

## 5.10 Contracts and dependencies Analysis
* **Clarifying Questions:**
  - Is `pydantic>=2.6` still the real floor once slice 02's serializer lands (RT-08)? If the mechanism needs a newer
    pydantic, raising the floor is a dependency change, and it goes to the lead.
* **What-If Scenarios:** none beyond RT-08.
* **Points for Improvement:** none.

## 6. Negative Constraints Analysis
* **Clarifying Questions:**
  - "Only the five count pins and the version pin move" conflicts with the lead's `_EXPECTED_CODES` ruling and with
    RT-01. Which wins?
* **What-If Scenarios:**
  - "Never a dropped isotope, charge site or bond" is contradicted by D-3 (stereo), RT-06 (permutations), RT-12
    (flat 3D) and RT-15 (radical sites).
* **Points for Improvement:**
  - Add "never a dropped stereo element or radical site without an error or a provenance mark", or list each stated loss
    explicitly as a README limit.

## 7. Risks & Mitigation Analysis
* **Clarifying Questions:**
  - "The live set includes meso and symmetric cases": does it include unspecified stereo (RT-02)?
* **What-If Scenarios:**
  - An ETKDG stall inside the lane holds the host lease for the whole slice (RT-19, 5.5).
  - Concurrent `from_smiles` calls in threads race the RDKit log state (RT-18).
* **Points for Improvement:**
  - Add rows for RT-09/RT-10 (Kekulé form), RT-04 (record compatibility) and RT-18 (thread safety).

## 8. Success Metrics Analysis
* **Clarifying Questions:**
  - "Parts 1 and 2 pass at their v0.5.0 counts … only the count and version pins change": this must name the
    `_EXPECTED_CODES` and tail-name edits (RT-01).
* **What-If Scenarios:**
  - Every metric passes, yet adapter records are unreadable by v0.5.0 (RT-04). No metric measures compatibility.
* **Points for Improvement:**
  - Add a metric: a record from `XtbRunner` (fake engine) run on `from_smiles("[NH4+]")` either has the v0.5.0 shape or a
    bumped `record_schema`, as resolve decides.

---

Next: run `/hyper-resolve` to triage these findings.
