---
id: OPR.0.6.0
mission: release-0.6.0
stage: wip
verified: "2027-01-01 against scaffold (hyper_scope mission create)"
created: "2027-01-01"
intent: "Give ChemKit a lazy, optional RDKit adapter (from_rdkit_mol, to_rdkit_mol, from_smiles with seeded, provenance-recorded 3D embedding) that imports rdkit only from the caller's own environment and fails with MISSING_OPTIONAL_BACKEND without it, plus optional per-atom formal_charges on ChemicalAsset versioned as ck-record/2 in records, with the OIN-SMILES adapter deferred behind the adapters seam."
depends_on: []
hacf_schema: 1
hacf_type: SuperPRD
hacf_status: compiled
node_id: null
lore_refs: [ADR-0001, ADR-0002, ADR-0004, ADR-0020, ADR-0026, ADR-0030, ADR-0035]
hacf_source: {draft: spec/active/Draft_PRD.md}
---

# SuperPRD: Release v0.6.0, optional RDKit adapter (OIN-SMILES deferred)

## Intent

Give ChemKit callers a lazy, optional RDKit adapter in `eta_chemkit.adapters`: `from_rdkit_mol`, `to_rdkit_mol` and `from_smiles`. `from_smiles` embeds 3D coordinates with a fixed seed and one thread and records how it did so in provenance. rdkit is imported only from the caller's own environment and never becomes a ChemKit dependency. Without it, each function raises `MISSING_OPTIONAL_BACKEND`. `ChemicalAsset` gains optional per-atom `formal_charges` (Q-1 A), so charged species round-trip. The OIN-SMILES adapter is deferred (on hold), and the adapters package is the seam it will plug into.

Sources: the draft PRD at 9238dce (spec.architect), the red-team report at 7d4b863 (24 findings), and the lead's rulings of 01-01 08:07Z and 08:13Z (quoted in §2). The draft's inputs were `docs/handoff/v0.6.0.md` (TJ's milestone spec, read-only), the Master Handoff's rules, `docs/Living_Master_Plan.md` and the v0.5.0 code. The resolver rechecked the code facts below at 7d4b863.

## 1. Introduction & Goals

**Problem.** `ChemicalAsset` is the shared structure model of the Eta ecosystem, but nothing gets a structure into it from a SMILES string or an RDKit molecule, or hands one back to RDKit. Each Eta repository keeps its own RDKit glue for that. `ChemicalAsset` also holds only a total `charge`, so a nitro group, an ammonium ion or a zwitterion loses its charge sites on the way in.

**What exists to build on** (v0.5.0; rechecked at 7d4b863):
- `ErrorCode` has 52 members, ending `TOPOLOGY_SEARCH_LIMIT, MAX_STEPS, RUNTIME_ERROR, ENGINE_OUTPUT_UNPARSEABLE, INVALID_RUNNER_INPUT, INVALID_RECORD`. `MISSING_OPTIONAL_BACKEND` already exists (reserved in v0.1.0, used by the runners).
- `len(ErrorCode) == 52` is pinned at `tests/test_core_asset.py:202`, `tests/test_core_elements.py:217`, `tests/test_geom_transforms.py:1579`, `tests/test_preflight_validator.py:70` and `tests/test_records.py:122`. `_EXPECTED_CODES` is at `tests/test_core_asset.py:143` (asserted at lines 203-204). `tests/test_records.py:112` pins `names[-6:]` to the six names from `TOPOLOGY_SEARCH_LIMIT` to `INVALID_RECORD`.
- `ChemicalAsset`'s validator runs steps 0-9 in `core/asset.py` (ADR-0001): step 2 is `LENGTH_MISMATCH` for per-atom lengths, step 6 `INVALID_CHARGE`, step 7 `INVALID_MULTIPLICITY`, step 9 `INVALID_ATOM_MAP`.
- `ChemicalAsset(...)` is built directly only in `core/io_xyz.py:239` (the XYZ reader) and `core/permutations.py:205` (`IndexPermutation.apply`, field by field). Everything else uses `from_symbols`, `model_validate` or `model_copy`. `runners/contract.py:831` builds the opt output geometry with `from_symbols` as "a bond-less asset with the input's state" (v0.5.0 R19).
- `CalculationRecord.record_schema` is `Literal["ck-record/1"]` (`logging/records.py:94`). `read_jsonl` refuses any other schema before validation (line 302). `tests/test_records.py:320` expects `make(record_schema="ck-record/2")` to raise `ValueError`, and `tests/test_records.py:468` expects a line with `"ck-record/2"` plus an unknown field to be refused as `INVALID_RECORD` whose message names `line 1` and `ck-record/2`.
- `pyproject.toml`: `pydantic>=2.6`, `numpy>=2.4.1`; `uv.lock` pins pydantic 2.14.4; Python `>=3.12`. The extras `rdkit`, `oin`, `cli` are empty.
- `tests/rdkit_check/test_rdkit_equivalence.py` carries the module guard (skip without rdkit; fail with `CHEMKIT_REQUIRE_RDKIT_CHECK=1`). `tools/rdkit_check/requirements.txt` pins rdkit 2026.9.2, numpy 2.5.5 and pydantic 2.14.4 by hash (ADR-0020, TJ's letter "1").
- Suite parts (release-0.5.0 R18): part 1 is `tests/test_geom_transforms.py tests/test_geom_graph.py tests/test_zmatrix_ring_scan.py`; part 3 is `tests/test_records.py tests/test_runner_contract.py tests/test_runners.py`; part 2 is every other `tests/test_*.py` by explicit path plus `tests/rdkit_check`.

**Solution overview.**
- A new subpackage `eta_chemkit.adapters`: `__init__.py` (lazy exports), `_backend.py` (one backend loader), `rdkit_adapter.py` (the three functions). No module-level third-party import.
- Four new error codes; `len(ErrorCode)` goes from 52 to 56.
- `ChemicalAsset.formal_charges: tuple[int, ...] | None = None`, left out of every dump when `None`, so v0.5.0 assets and records stay byte-identical. A record carrying it is `ck-record/2` (R4).
- Core tests with no rdkit (`tests/test_adapters.py`, part 3; `tests/test_formal_charges.py`, part 2). Live conversion tests in `tests/rdkit_check/test_rdkit_adapter.py`, required at the release gate.

**Audience.** Python callers who already have RDKit in their own environment: agents in CodeMode scripts, and Eta-RxnCat and Eta-TSOpt at the v0.9.x migrations.

**Deviations from the handoff (`docs/handoff/v0.6.0.md`), each with its reason.**

| Handoff item | This mission | Why |
|---|---|---|
| `adapters/oin_adapter.py`, `from_oin_smiles`, `to_oin_smiles` | Not built, not stubbed, no API designed. | OIN-SMILES is on hold (project rule; lead ruling 01-01 08:00Z). |
| "OIN-SMILES & RDKit" in the title | RDKit only. | Same. |
| Acceptance "neither `oin_smiles` nor `rdkit` installed" | Kept for both names (US1). | That check needs no OIN code. |
| `from_smiles(smiles, embed_3d=True)` | Plus a keyword-only `seed=61453`. | Embedding is random; the seed must be fixed and recorded. |
| `from_rdkit_mol(mol)` | Plus a keyword-only `conf_id=-1` (RT-23). | A molecule can hold several conformers; -1 is RDKit's default conformer. |
| "Mocked/installed round-trip tests pass" | Read as: core tests with fakes prove the boundary (missing backend, lazy import, argument checks); conversion and round trips are proven installed, in the live module, required at the gate (RT-23). | A fake RDKit detailed enough to test conversion would test the fake. |
| `ChemicalAsset` unchanged | Gains optional `formal_charges` (Q-1 A). | Charged species cannot round-trip otherwise. |

## 2. Confidence Mandate

**Score: 9/10.** The boundary, the codes, the model change and the record rule are fixed by the rulings and by R1-R26 below, and each is testable with no rdkit. The point short of 10 is RDKit itself: the adapter is written from RDKit's published documentation only, and the exact behaviour of sanitization flags, stereo perception from 3D and the log blocker is confirmed only in the live module. Any such behaviour the docs do not state is reported by the builder, not assumed, and a false `EMBED_FAILED` or a failed round trip on a valid molecule is a stop for the lead.

**Settled (the lead's rulings, quoted; do not re-ask). TJ can override any of them.**
- **Q-1: A.** "ChemicalAsset gains an optional `formal_charges` field. It is validated, its sum must equal `charge`, and it is omitted from JSON when None, so v0.5.0 records and PINNED keys stay byte-identical. Slice 02 builds. Whether graph_key should include formal charges is a design point for the red team and resolve; the default is that it stays unchanged, because R9 keeps the key to elements and bonds." (The red team upheld the default; R24.)
- **Q-2: A.** "Keep `[rdkit]` and `[oin]` empty, as shipped since v0.1.0. The README says `[rdkit]` installs nothing and RDKit comes from the user's own environment."
- **Codes.** "The four new codes (52 -> 56) and the five len(ErrorCode) pin moves are confirmed: count edits only, plus the four names appended to _EXPECTED_CODES per the v0.5.0 RT-02 lesson."
- **RT-01:** "accepted. The older-test rule is amended. Allowed edits are: (a) the five len(ErrorCode) count pins, 52 -> 56; (b) the four names appended to _EXPECTED_CODES; (c) the tail-window index shift in tests/test_records.py:112 (`names[-6:]` becomes the fixed slice that still selects the same six v0.5.0 names, as v0.4.0 did with [22:28]). Nothing else; any other edit to an older test is a stop. This supersedes the draft's section 6 sentence."
- **RT-02:** "accepted. The stereo check compares only the centres (and double bonds) the input specified. Centres the input left unspecified are not judged, and their assigned values are not reported as stereo the user asked for. An input with unspecified centres embeds normally."
- **RT-03:** "accepted. to_rdkit_mol with formal_charges None and charge != 0 raises UNSUPPORTED_STRUCTURE. The message names formal_charges as the fix. Never guess where a charge sits."
- **RT-04:** "accepted, lead's choice (FYI to TJ). A record is written as ck-record/2 only when an asset in it carries formal_charges; otherwise it stays ck-record/1 and byte-identical to v0.5.0. read_jsonl reads both. A v0.5.0 reader then rejects /2 as an unknown schema, never as corrupt data. ADR-0035 holds."
- **RT-05..RT-08 (conditions of Q-1 A):** "None and all-zeros are distinct. The permutations.py rebuild must carry formal_charges (a silent drop is a defect). LENGTH_MISMATCH versus INVALID_CHARGE follows the existing code table. The omission mechanism must work at the pydantic>=2.6 floor and be tested."
- **D-3 (RT-11):** "resolve's judgement. At minimum, embed_3d=False warns when it drops stereo, and the README says the 2D coordinates are depiction units, not Å. Refusing a stereo input under embed_3d=False is acceptable too."
- **D-1..D-5** stand ("unless the red team shows a reason"); the red team upheld D-1, D-2, D-4 and D-5 with amendments (R9, R16) and challenged D-3 (R11).
- "The other Mediums and Lows: resolve's judgement, within the project rules." Resolve decided each in §5.1 by the red team's recommended fix or a stricter fail-closed one. No question to TJ is open.

## 3. Scope

### In scope
1. `src/eta_chemkit/adapters/__init__.py`, `_backend.py`, `rdkit_adapter.py` (§5.3).
2. Four new error codes, appended after `INVALID_RECORD`: `INVALID_ADAPTER_INPUT`, `INVALID_SMILES`, `EMBED_FAILED`, `UNSUPPORTED_STRUCTURE`. The count goes from 52 to 56.
3. `ChemicalAsset.formal_charges` (Q-1 A), carried by `IndexPermutation.apply`, and the `ck-record/2` rule in `logging/records.py` (R4-R8).
4. `tests/test_adapters.py` (core, no rdkit; part 3) and `tests/test_formal_charges.py` (core; part 2).
5. `tests/rdkit_check/test_rdkit_adapter.py`: live, opt-in by `CHEMKIT_REQUIRE_RDKIT_CHECK=1`, required at slices 03, 04 and 05.
6. Release: `__version__ = "0.6.0"`, README, CHANGELOG `[0.6.0]`, the Living Master Plan working copy, the ledger nodes.

### Out of scope (v0.6.0)
- The OIN-SMILES adapter, any `oin_*` file, any reading of OIN-SMILES (on hold).
- RDKit as a dependency or a filled extra (Q-2 A).
- Force-field clean-up, conformer ensembles, more than one conformer per call (D-4).
- SMARTS, reaction SMILES, query molecules, Mol blocks, InChI, enhanced stereo, substance groups (all refused, R17).
- Top-level `eta_chemkit` exports of the adapter functions (D-5).
- `formal_charges` in `graph_key` or `diff_topology` (R24), in XYZ files, in z-matrix builds or in runner output geometry (R6).
- The CLI and skill manifest (v0.7.0). The earlier missions' open follow-ups (draft §5.8; none is adapter work).

## 4. User Stories (Atomic)

- **US1 (P0).** As a caller without RDKit, I want `import eta_chemkit` and `import eta_chemkit.adapters` to work and import neither `rdkit` nor `oin_smiles`. *Acceptance:* In a subprocess with `rdkit` and `oin_smiles` fakes on `sys.path` that raise on import: `import eta_chemkit`, `import eta_chemkit.adapters`, `import eta_chemkit.adapters.rdkit_adapter`, and reading `eta_chemkit.adapters.from_smiles` all succeed, and neither name is in `sys.modules` afterwards (R21).
- **US2 (P0).** As a caller without RDKit, I want each adapter function to raise a structured `MISSING_OPTIONAL_BACKEND` with an install hint. *Acceptance:* In subprocesses, with absence forced (`sys.modules["rdkit"] = None`), with an `import rdkit` that raises `ImportError`, and with one that raises a non-ImportError (R14b): each of the three functions raises `ChemKitError(MISSING_OPTIONAL_BACKEND)`. `suggested_fix` names installing RDKit into the caller's own environment. The message names the exception type, never the exception's text or a path, and the error has no `__cause__` or `__context__` chain.
- **US3 (P0).** As a caller with RDKit, I want `from_smiles` to give an all-explicit-H 3D `ChemicalAsset` with its charge, formal charges, multiplicity, atom maps and provenance. *Acceptance:* Live, over the R23 set (about 20 SMILES: neutral, charged and zwitterionic, aromatic including a polycyclic, stereo R/S and E/Z specified, one unspecified centre, one unspecified double bond, atom-mapped, two-fragment salt, radical): each converts; heavy atoms keep SMILES parse order and Hs follow; `preflight(asset, "organic", bonds="asset")` and `bonds="infer"` each report no ERROR; provenance holds exactly the keys of §5.4.
- **US4 (P0).** As a caller, I want `from_smiles` to be reproducible under a stated scope. *Acceptance:* Live: the same SMILES and seed, twice in one process and once in a fresh process with a different `PYTHONHASHSEED`, give bitwise-identical coords. Two seeds on n-octane give different coords. The README states what is and is not reproducible (§5.4).
- **US5 (P0).** As a caller, I want the embedding to keep every stereo element the SMILES specified, or to get an error. *Acceptance:* Live: for each specified centre and double bond of each R23 stereo SMILES, the label perceived from the embedded 3D geometry, on the input's atom indices, equals the input's (R2). A SMILES with unspecified elements embeds without error, and `provenance["stereo_unspecified"]` counts them. A forced mismatch (the comparator patched) raises `EMBED_FAILED`.
- **US6 (P0).** As a caller, I want `from_rdkit_mol` and `to_rdkit_mol` to round-trip. *Acceptance:* Live: `from_rdkit_mol(to_rdkit_mol(a))` equals `a` in every field but provenance, for every US3 asset and for a naphthalene asset in a Kekulé form RDKit would not choose (R9). `to_rdkit_mol(from_rdkit_mol(m))` keeps atom order, elements, Kekulé bond orders, formal charges, atom map numbers and coordinates bitwise. `from_rdkit_mol(Chem.AddHs(m, addCoords=True))` succeeds for every R23 molecule given as a heavy-atom molecule with a conformer (R16).
- **US7 (P0).** As a caller, I want unsupported input refused with a named code, never silently altered. *Acceptance:* Core where no rdkit is needed, live otherwise: each row of §5.2's table and each refusal in §5.3 has a test that names its code (bad SMILES, `>`, dummy atom, isotope, implicit Hs, no conformer, a 2D conformer with stereo, tags disagreeing with the geometry, query molecule, enhanced stereo, substance group, a dative bond, a malformed provenance property, an unsanitized molecule, a bond order of 1.5, a bond-less multi-atom asset, `formal_charges=None` with `charge != 0`, stereo under `embed_3d=False`, bad argument types, a negative or too-large seed).
- **US8 (P0).** As a maintainer, I want the core suite to need no RDKit and stay in its time budget. *Acceptance:* `tests/test_adapters.py` passes with no rdkit and joins part 3, which stays under 30 s and 300 MB through the lane. `tests/test_formal_charges.py` joins part 2's explicit list. Part 2 gains one collected skip (the new live module).
- **US9 (P1).** As TJ, I want the OIN seam left clean and the deferral stated. *Acceptance:* No `oin_adapter.py` exists. The adapters package docstring, the README and the CHANGELOG say the OIN-SMILES adapter is deferred pending TJ's go. `_backend.require` takes a backend name, so OIN needs no change to it.
- **US10 (P1).** As a caller, I want per-atom formal charges on `ChemicalAsset`. *Acceptance:* `formal_charges` validates per R7. It is left out of `model_dump()` and `model_dump_json()` when `None` (R8), so a v0.5.0 asset's JSON is byte-identical to a literal captured from v0.5.0. `None` and all zeros stay distinct (R5). `IndexPermutation.apply` permutes it (R6). `graph_key` and `diff_topology` give the same result with and without it (R24). The module's model tests also pass at pydantic 2.6 (R8).
- **US11 (P1).** As a reader of records, I want a record with formal charges to be clearly versioned. *Acceptance:* A `CalculationRecord` whose `input_asset` or `output_asset` carries `formal_charges` has `record_schema == "ck-record/2"`; any other has `"ck-record/1"` and is byte-identical to v0.5.0. A stated schema that disagrees with its assets raises `ValueError`. `read_jsonl` reads both; any other schema is refused as unknown. `tests/test_records.py` passes unchanged except edit (c) (R4).

## 5. Technical Specifications

### 5.1 Resolutions (one per red-team finding, and the lead's rulings)

| R | Finding | Status | Resolution |
|---|---|---|---|
| R1 | RT-01 (high) | resolved (lead: RT-01) | **Older-test edits, exhaustive.** Slice 01 may make exactly: (a) `len(ErrorCode) == 52` → `56` at `tests/test_core_asset.py:202`, `tests/test_core_elements.py:217`, `tests/test_geom_transforms.py:1579`, `tests/test_preflight_validator.py:70`, `tests/test_records.py:122`; (b) the four new names appended to `_EXPECTED_CODES` (`tests/test_core_asset.py:143`); (c) `names[-6:]` at `tests/test_records.py:112` becomes the fixed slice `names[46:52]`, which selects the same six v0.5.0 names. Slice 05 moves the version pin (`tests/test_core_asset.py:1754`) to `"0.6.0"`, the per-release pin. Nothing else in any older test changes; any other edit is a stop for the lead. This supersedes the draft's §6 sentence. The four new names and their order are pinned in the new `tests/test_adapters.py`. |
| R2 | RT-02 (high) | resolved (lead: RT-02) | **Stereo check on specified elements only.** One private comparator, shared by `from_smiles` and `from_rdkit_mol` (R17): for every atom whose input chiral tag is specified, and every double bond whose input stereo is specified, the CIP label perceived from the 3D conformer (on a copy, stereo assigned from 3D by RDKit's documented API) must equal the input's label, on the input's atom indices (`AddHs` appends Hs, so heavy-atom indices are unchanged). Unspecified centres and double bonds are not compared, embed normally, and are counted in `provenance["stereo_unspecified"]` (decimal) so the caller can see that the seed decided them. The whole-molecule canonical-SMILES comparison of the draft is dropped. The builder names the documented calls in the proof; a valid embedding rejected (meso, pseudo-asymmetric, symmetric cases) is a stop for the lead. |
| R3 | RT-03 (high) | resolved (lead: RT-03) | **`to_rdkit_mol` and `formal_charges=None`.** `None` with `charge == 0`: every atom gets formal charge 0. `None` with `charge != 0`: `UNSUPPORTED_STRUCTURE`, message "per-atom charges unknown", `suggested_fix` naming `formal_charges`. Never guess a charge site. |
| R4 | RT-04 (high) | resolved (lead: RT-04) | **`ck-record/2` only with formal charges.** `record_schema` becomes `Literal["ck-record/1", "ck-record/2"]`. The derived schema is `/2` when `input_asset.formal_charges` or `output_asset.formal_charges` is not `None`, else `/1`. Left out by the caller, the field takes the derived value (a before-validator); stated, it must equal the derived value or the model raises `ValueError`. So `make(record_schema="ck-record/2")` on a charge-free record still raises (`tests/test_records.py:320`, unchanged) and `make().record_schema == "ck-record/1"` (`:337`, unchanged). `RECORD_SCHEMA` stays `"ck-record/1"`; a `RECORD_SCHEMAS` tuple names both. `read_jsonl` accepts both and refuses any other as unknown before validation, as now. Every `INVALID_RECORD` message `read_jsonl` raises for a line whose `record_schema` is a string names that value, so `tests/test_records.py:468` (a `/2` line with an unknown field) passes unchanged. A v0.5.0 reader refuses a `/2` line as an unknown schema (its line 302). ADR-0035 holds. `tests/test_records.py` gets no edit beyond R1 (c); the new record tests (a `/2` round trip, a `/1` record byte-identical to a v0.5.0 literal, a mismatched stated schema, `ck-record/3` refused) go in `tests/test_formal_charges.py`. If a runner passes `record_schema` explicitly today, it stops passing it (slice 02 checks `runners/contract.py`). |
| R5 | RT-05 (medium) | resolved (lead: Q-1 conditions) | **`None` versus zeros.** The model keeps them distinct: it never turns a tuple of zeros into `None` or back, and a tuple of zeros is dumped. The adapter's converter writes `None` when every atom's formal charge is 0, and a tuple otherwise (a zwitterion's net-zero charges are a tuple). So a neutral molecule's asset has no new key and stays `ck-record/1`. `to_rdkit_mol` treats `None` (with `charge == 0`) and zeros alike, so a hand-made all-zeros asset round-trips to `None`; US6's equality is stated for adapter-made assets, and the zeros case is tested to give `None`. |
| R6 | RT-06 (medium) | resolved (lead: Q-1 conditions) | **Build sites.** `core/permutations.py:205` permutes `formal_charges` like `atom_map_ids` (`None` stays `None`). `model_copy` users (`geom/transforms.py`, alignment, ring scan) carry it unchanged. The XYZ reader (`core/io_xyz.py:239`) and z-matrix builds set `None`: their formats hold no charge sites. `runners/contract.py:831` (R19's bond-less output geometry) leaves it `None`, as it drops bonds and maps, because charge sites belong to a bond graph the engine may have changed; the record still carries the input's. `validators/preflight.py:452` validates a mapping as given. Each drop is stated in the README beside "XYZ drops bonds and `atom_map_ids`". No source file but `core/asset.py`, `core/permutations.py` and `logging/records.py` changes for Q-1. `model_copy(update={"charge": ...})` now raises `INVALID_CHARGE` when the new total disagrees with `formal_charges`; the CHANGELOG states it. |
| R7 | RT-07 (medium) | resolved (lead: Q-1 conditions, existing code table) | **Codes for `formal_charges`.** Step 0 (Pydantic `ValidationError`): not a sequence, or an element that is not an `int` (a `bool` is refused), as for `atom_map_ids`. Step 2 (`LENGTH_MISMATCH`): its length joins the per-atom lengths compared there. New step 10 (`INVALID_CHARGE`), after step 9: its sum differs from `charge`. Steps 0-9 are otherwise unchanged, so every v0.5.0 fault reports the same code as before. |
| R8 | RT-08 (medium) | resolved (lead: Q-1 conditions) | **Omission when `None`.** Use a serializer mechanism that pydantic 2.6 documents (for example a wrap-mode `model_serializer` on `ChemicalAsset` that drops only the `formal_charges` key, and only when its value is `None`); not `exclude_none`, which would drop `atom_map_ids: null`, and not field-level `exclude_if`, which is newer than 2.6. It applies to `model_dump()` and `model_dump_json()`, and to a nested asset inside `CalculationRecord`. `model_copy` and `model_validate` are unaffected; v0.5.0 JSON without the key reads as `None`. Proof: a v0.5.0 asset JSON literal and a v0.5.0 record JSON literal (captured at 7d4b863 into the test module, not into `tests/fixtures/`) are reproduced byte for byte. **Floor test:** `tests/test_formal_charges.py` and `tests/test_core_asset.py` also run through the lane in an ephemeral, isolated environment outside the repository with `pydantic==2.6.4` (for example `uv run --isolated --no-project --with pydantic==2.6.4 --with numpy==<lock version> --with pytest ...`). Before that run, the builder reads and records the licence of each package it fetches (pydantic, pydantic-core, annotated-types: MIT expected; typing-extensions: PSF-2.0, TJ's named exception). `uv.lock` and `.venv` do not change. If 2.6.4 cannot be installed on the host's Python 3.12, stop for the lead: raising the floor is a dependency change. |
| R9 | RT-09 (medium), RT-20 | resolved | **Kekulé form kept.** `to_rdkit_mol` sanitizes with every documented sanitize operation except aromaticity perception (`SanitizeFlags`), so the asset's bonds are the molecule's bonds and no aromatic flag is set. `from_rdkit_mol` kekulizes a copy only when the molecule has aromatic bonds. A bond order of 1.5 in `to_rdkit_mol` raises `UNSUPPORTED_STRUCTURE` with the fix "kekulize first"; the draft's 1.5 → aromatic mapping is dropped. US6 includes naphthalene in the Kekulé form RDKit would not choose. |
| R10 | RT-10 (medium) | resolved | **`graph_key(bonds="asset")` and Kekulé forms.** Stated, not changed: the README says two spellings of one polycyclic aromatic can get non-equivalent Kekulé forms and so different `graph_key(bonds="asset")`, while the default `bonds="infer"` does not depend on the Kekulé form. One live test documents it on naphthalene. |
| R11 | RT-11 (medium), D-3 | resolved (resolve's judgement, within the lead's ruling) | **`embed_3d=False` refuses stereo.** A SMILES with any specified stereo element under `embed_3d=False` raises `UNSUPPORTED_STRUCTURE`, with the fix "use embed_3d=True, or remove the stereo marks". Refusal is fail-closed (ADR-0030), tests cleanly with no warnings API, and can be loosened later without breaking a caller; loosening a warning into a refusal later would. Without stereo, `embed_3d=False` gives RDKit's 2D depiction (z = 0, after `AddHs`) with `provenance["coords_kind"] = "2d_depiction"`. The README says depiction coordinates are in RDKit depiction units, not Å, and are not runner or `preflight` input. |
| R12 | RT-12 (medium) | resolved | **When `to_rdkit_mol` reads stereo from 3D.** It marks the conformer 3D and assigns stereo from 3D unless `provenance.get("coords_kind") == "2d_depiction"`; a flat 3D asset (all z = 0.0) is read as 3D. The all-z-zero rule of the draft is dropped. |
| R13 | RT-13 (medium) | resolved | **Inherited provenance.** `from_rdkit_mol` parses `eta_chemkit_provenance` (R14), removes every adapter key (the §5.4 table, including `smiles`, the `embed_*` keys, `stereo_unspecified` and `multiplicity_source`), then sets its own. |
| R14 | RT-14 (medium) | resolved | **Only `ChemKitError` escapes.** (a) `eta_chemkit_provenance` must parse as a JSON object of string keys to string values, else `UNSUPPORTED_STRUCTURE` ("eta_chemkit_provenance is not a string map"), before any asset is built; any Pydantic `ValidationError` from building the asset becomes `UNSUPPORTED_STRUCTURE` naming the field, and a `ChemKitError` from the asset's validator passes through unchanged. (b) `_backend.require` catches `Exception` around the import: `ImportError` gives `MISSING_OPTIONAL_BACKEND` "not installed"; any other gives `MISSING_OPTIONAL_BACKEND` "import raised <type>"; both `from None`, no path or exception text in the message. `BaseException` subclasses (`KeyboardInterrupt`, `SystemExit`) propagate. (c) Every RDKit call is wrapped: an RDKit exception becomes the step's code (parse → `INVALID_SMILES`, embedding → `EMBED_FAILED`, everything else → `UNSUPPORTED_STRUCTURE`), naming the exception type. An unsanitized input molecule to `from_rdkit_mol` raises `UNSUPPORTED_STRUCTURE` with the fix "sanitize the molecule first". |
| R15 | RT-15 (medium) | resolved | **Multiplicity.** `from_rdkit_mol` uses the `eta_chemkit_multiplicity` property when present: it must be an integer of at least 1, else `UNSUPPORTED_STRUCTURE`; parity with the electron count is then the asset's own step 7 (`INVALID_MULTIPLICITY`, passed through). Without it: total radical electrons + 1 (high-spin). `provenance["multiplicity_source"]` is `property` or `radical_electrons`, so a high-spin reading is marked. `to_rdkit_mol` sets no per-atom radical electrons (it writes the multiplicity property); the README states that radical sites are not carried and that the property is trusted as written. |
| R16 | RT-16 (medium), D-1 | resolved | **The H predicate.** `from_rdkit_mol` refuses any atom whose documented total hydrogen count (implicit plus explicit count) exceeds the number of its neighbours that are hydrogen atoms. This accepts the output of `Chem.AddHs(mol, addCoords=True)` and refuses `[nH]`, `[NH4+]` and implicit Hs left as counts. `suggested_fix` names `Chem.AddHs(mol, addCoords=True)`; US6 proves that remedy on every R23 molecule. |
| R17 | RT-17 (medium) | resolved | **`from_rdkit_mol` input refusals**, each `UNSUPPORTED_STRUCTURE` naming the atom, bond or feature: query atoms or bonds (a SMARTS molecule); enhanced stereo groups; substance groups; a conformer that is not 3D when the molecule has any specified stereo element; specified chiral tags or double-bond stereo that disagree with the conformer's geometry (the R2 comparator). A non-3D conformer without stereo is accepted and labelled `coords_kind = "2d_depiction"` (so R12 reads it as 2D). |
| R18 | RT-18 (low) | resolved | **RDKit log.** Use RDKit's documented scoped log blocker for each call if the docs cover it; otherwise the builder reports that and the README states that the adapter changes RDKit's process-wide log state during a call and is not thread-safe in that respect. The adapter never leaves logging enabled that the caller disabled. |
| R19 | RT-19 (low) | resolved | **Size and echo.** The SMILES limit stays 100,000 characters. Error messages quote at most the first 200 characters of a SMILES, plus its length. Provenance keeps the full string (it is data). No atom cap and no embed timeout: the README states that ETKDG can be slow on large or strained molecules and that the caller bounds the call; the live tests use 40 heavy atoms or fewer and run under the lane's job timeout. |
| R20 | RT-20 (low) | resolved | **Bond-less assets.** `to_rdkit_mol` of an asset with more than one atom and no bonds raises `UNSUPPORTED_STRUCTURE` with the fix "build bonds first (for example `infer_bonds`)". A single-atom asset (an ion) is accepted. The 1.5 case is R9. |
| R21 | RT-21 (low) | resolved | **Test strength.** US1 as written (the submodule import and the lazy attribute read). Absence is forced in a subprocess with `sys.modules["rdkit"] = None`; the raising cases use fakes on `sys.path`. US4's fresh process sets a `PYTHONHASHSEED` different from the parent's. |
| R22 | RT-22 (low) | resolved | **`PREFLIGHT_FAILED`'s allowed set.** It is computed (`ERROR_CODES` minus the runner codes), so it grows by the four adapter codes. Harmless and stated; `tests/test_adapters.py` asserts the four are in it. `logging/records.py`'s status table is otherwise unchanged. |
| R23 | RT-23 (low) | resolved | **Deviations and the live set.** The deviations table now lists `conf_id` and the reading of "Mocked/installed". US3's `preflight` runs `profile="organic"` with `bonds="asset"` and with `bonds="infer"`. The live SMILES set adds an unspecified stereocentre (`CC(O)CC`), an unspecified double bond (`CC=CC`), a polycyclic aromatic (naphthalene), a nitro compound, an ammonium ion and a zwitterion (glycine), a meso compound and an atom-mapped SMILES with a mapped hydrogen. A false ERROR from `preflight` on a valid molecule is a stop for the lead. |
| R24 | Q-1 (graph key), RT report | resolved (lead default, upheld by the red team) | **`graph_key` and `diff_topology` ignore `formal_charges`.** The key stays `ck1` (ADR-0026: elements, bond orders, charge and multiplicity). A test in `tests/test_formal_charges.py` shows each gives the same result with and without `formal_charges`; the README says so. |
| R25 | RT-24 (low) | resolved | **ETKDGv3 parameters.** The adapter changes only `randomSeed` (the seed) and `numThreads` (1) from the documented ETKDGv3 defaults, and the README says so. Any other change in a later release adds its own provenance key. |
| R26 | Resolver: draft §6 versus the lead's rulings | resolved | The draft's §6 line "only the five count pins and the version pin move" is replaced by R1 in §6 below. The draft's §3 "(52 to 56)" reads "the count goes from 52 to 56". |

### 5.2 Error codes (slice 01; appended after `INVALID_RECORD` under a `# v0.6.0: adapters` comment; each value equals its name)

| Code | Raised when |
|---|---|
| `INVALID_ADAPTER_INPUT` | A caller fault: `smiles` not a `str`; `asset` not a `ChemicalAsset`; `mol` not an `rdkit.Chem.Mol`; `embed_3d` not a `bool`; `seed` or `conf_id` not an `int`, or a `bool`; a seed below 0 or of 2**31 or more; a `conf_id` the molecule does not have. |
| `INVALID_SMILES` | The string is empty, longer than 100,000 characters, contains `>`, or RDKit cannot parse it. |
| `EMBED_FAILED` | ETKDGv3 returns no conformer (the message names the seed), or a specified stereo element is not reproduced (R2). |
| `UNSUPPORTED_STRUCTURE` | The molecule has something `ChemicalAsset` cannot hold, or something §5.3 refuses, or RDKit cannot sanitize the molecule `to_rdkit_mol` builds. The message names the atom or bond index and the feature. |

`len(ErrorCode)` goes from 52 to 56. The older-test edits are exactly R1's.

### 5.3 Function contracts

All three functions raise only `ChemKitError`: the codes of §5.2, `MISSING_OPTIONAL_BACKEND`, or a `ChemKitError` that `ChemicalAsset`'s own validator raises (passed through unchanged, for example `INVALID_ATOM_MAP` for repeated RDKit atom map numbers). No RDKit or Pydantic exception escapes (R14). None mutates a caller's molecule: they work on copies.

**`from_smiles(smiles: str, embed_3d: bool = True, *, seed: int = 61453) -> ChemicalAsset`**
1. Argument checks (`INVALID_ADAPTER_INPUT`; `INVALID_SMILES` for empty, too long, or containing `>`), then `require("rdkit")`.
2. Parse with default sanitization, under the log rule of R18. A failure gives `INVALID_SMILES`.
3. Refuse dummy atoms (atomic number 0) and isotope labels (`UNSUPPORTED_STRUCTURE`).
4. If `embed_3d` is `False` and any stereo element is specified: `UNSUPPORTED_STRUCTURE` (R11).
5. `AddHs`.
6. If `embed_3d`: ETKDGv3 with `randomSeed = seed`, `numThreads = 1`, one conformer, no other parameter changed (R25); a failure gives `EMBED_FAILED`. Then the R2 stereo check. Otherwise 2D depiction coordinates.
7. Build the asset through the shared converter with the provenance of §5.4.

**`from_rdkit_mol(mol, *, conf_id: int = -1) -> ChemicalAsset`**
1. `require("rdkit")`, then argument checks. `conf_id` must name an existing conformer (-1 is the default conformer); a molecule with no conformer gives `UNSUPPORTED_STRUCTURE`.
2. Refuse (`UNSUPPORTED_STRUCTURE`): an unsanitized molecule (R14c); dummy atoms; isotopes; hydrogens not present as atoms (R16); query atoms or bonds, enhanced stereo groups, substance groups, a non-3D conformer with specified stereo, and stereo tags disagreeing with the geometry (R17); any bond other than single, double, triple or aromatic.
3. Kekulize a copy if it has aromatic bonds (R9); a failure gives `UNSUPPORTED_STRUCTURE`.
4. The shared converter: symbols and Z in atom index order; coords as float64 Å from the conformer; `bonds` with orders 1.0, 2.0, 3.0; `charge` = the sum of formal charges; `formal_charges` per R5; `atom_map_ids` = the atom map numbers, or `None` when all are 0; `multiplicity` per R15.
5. Provenance per R13 and §5.4.

**`to_rdkit_mol(asset: ChemicalAsset) -> rdkit.Chem.Mol`**
1. Type check, then `require("rdkit")`.
2. Refuse (`UNSUPPORTED_STRUCTURE`): `formal_charges is None` with `charge != 0` (R3); a bond order other than 1.0, 2.0, 3.0, naming the bond (R9); more than one atom and no bonds (R20).
3. Build an editable molecule: one atom per asset atom, in order, no implicit Hs, formal charges from `formal_charges` (or 0), atom map numbers from `atom_map_ids`. Bonds: single, double, triple.
4. One conformer from `coords`. Sanitize without aromaticity perception (R9); a failure gives `UNSUPPORTED_STRUCTURE` naming RDKit's exception type. Assign stereo from 3D unless `coords_kind` is `2d_depiction` (R12).
5. Molecule properties: `eta_chemkit_charge`, `eta_chemkit_multiplicity`, `eta_chemkit_provenance` (sorted-key JSON), `eta_chemkit_version`.

### 5.4 Provenance and reproducibility

Keys the adapter writes (every value a string, as `FrozenMap[str, str]` requires):

| Key | Value |
|---|---|
| `adapter` | `rdkit` |
| `adapter_function` | `from_smiles` or `from_rdkit_mol` |
| `rdkit_version` | `rdkit.__version__` |
| `eta_chemkit_version` | `eta_chemkit.__version__` |
| `smiles` | the input string, as given (`from_smiles` only) |
| `coords_kind` | `3d_etkdg`, `2d_depiction` or `rdkit_conformer` |
| `embed_method` | `ETKDGv3` (`3d_etkdg` only) |
| `embed_seed` | the seed in decimal (`3d_etkdg` only) |
| `embed_threads` | `1` (`3d_etkdg` only) |
| `stereo_unspecified` | the count of stereo centres and double bonds left unspecified, in decimal (`3d_etkdg` and `rdkit_conformer` only; R2) |
| `multiplicity_source` | `property` or `radical_electrons` (R15) |

**Reproducible.** The same SMILES string, seed, RDKit version and platform give bitwise-identical coordinates in any process: one thread, a fixed seed, no wall-clock or hash-seed input (US4).

**Not reproducible or not preserved, and the README says so:** across RDKit versions and platforms (measured on Linux x86-64 only; macOS not measured); across SMILES strings that spell the same molecule; stereo elements the SMILES leaves unspecified (the seed decides them; counted in `stereo_unspecified`); `graph_key(bonds="asset")` across Kekulé forms (R10); radical sites (R15); `formal_charges` through XYZ, z-matrix and runner output geometry (R6); depiction coordinates are not Å (R11); RDKit's own embedding after `to_rdkit_mol`.

The default seed, 61453, is a documented constant. RDKit's unseeded `-1` is refused.

### 5.5 Tests and suite parts

- **Core, no rdkit.** `tests/test_adapters.py` joins part 3 (`tests/test_records.py tests/test_runner_contract.py tests/test_runners.py tests/test_adapters.py`): US1, US2 (three failure modes per function), the pre-import argument checks, the four codes' order and values, `adapters.__all__` and `__dir__`, R22. `tests/test_formal_charges.py` joins part 2's explicit list: US10, US11, R4-R8, R24. Part 3's budget is under 30 s and 300 MB through the lane; part 4 is created only if part 3 measures 30 s or more.
- **Live.** `tests/rdkit_check/test_rdkit_adapter.py` carries the module guard of `test_rdkit_equivalence.py` (skip without rdkit; fail without it under `CHEMKIT_REQUIRE_RDKIT_CHECK=1`) and needs neither `ETA_TSOPT_REPO` nor `ETA_RXNCAT_REPO`. It covers US3-US7, US10's live parts, R10 and R16. Part 2 collects it as one more module-level skip (6 → 7, passed count unchanged except `tests/test_formal_charges.py`'s additions).
- **Live run,** required at slices 03, 04 and 05: `CHEMKIT_REQUIRE_RDKIT_CHECK=1 PYTHONPATH=src python -m pytest -q tests/rdkit_check/test_rdkit_adapter.py` inside the scratch check environment built from `tools/rdkit_check/requirements.txt` (outside any repository and outside `.venv`), through the host lane, with 0 skipped. Wall time, RSS, platform and `rdkit.__version__` are recorded in the proof. `tools/rdkit_check/requirements.txt` is unchanged.
- **Candidate outputs: none.** The live tests check invariants (labels, graph equality, `preflight` with no ERROR, bitwise equality across runs), not coordinates. Nothing goes to `tests/candidate_outputs/`; nothing waits for promotion.

### 5.6 The OIN seam

`_backend.require(name)` is backend-neutral, with its install hint built from the name. `adapters/__init__.py` has one `_LAZY` map that a later mission extends. The `oin = []` extra stays (Q-2 A). Nothing else is designed for OIN; its contract is written only after TJ's go.

### 5.7 Blast radius

- `python3 .agents/scripts/hyper_ledger.py impact --files src/eta_chemkit/__init__.py,src/eta_chemkit/core/errors.py,pyproject.toml` gives `core`, `errors`, `eta_chemkit`; its radius is every node, because `errors` is imported everywhere, though appended members change no existing path (draft §5.7).
- `impact --files src/eta_chemkit/core/asset.py` gives `asset`; its radius is `alignment, asset, core, geom, graph, io_xyz, logging, mapping, permutations, ring_scan, runners, transforms, validators, zmatrix` (red team §5.7). R6 decides every build site; only `core/asset.py`, `core/permutations.py` and `logging/records.py` change for Q-1.
- **Changed:** `errors` (01), `asset` and `permutations` (02), `logging` (02), `eta_chemkit` (05: version only; `_LAZY` unchanged, D-5).
- **New:** an `adapters` node (Module, `member_of: eta_chemkit`, `depends_on: core`), added by slice 01's builder with `hyper_ledger.py ensure-node`, never by hand. Nothing existing depends on it; it depends on `core` only (`asset`, `errors`, `frozen`). Its live tests use `validators` and `geom`.

### 5.8 Execution checklist (slice order)

1. **01-adapters-seam.** The four codes and R1 (a)-(c). `adapters/__init__.py`, `_backend.py`, `rdkit_adapter.py` with the three functions doing their argument checks and `require("rdkit")`, then raising a placeholder `UNSUPPORTED_STRUCTURE` ("not yet built"). `tests/test_adapters.py` (US1, US2, US9, R21, R22); part 3 grows. The `adapters` ledger node.
2. **02-formal-charges.** `ChemicalAsset.formal_charges` (R5, R7, R8), `IndexPermutation.apply` (R6), `ck-record/2` (R4), `tests/test_formal_charges.py` (US10, US11, R24), the pydantic 2.6 floor run. Depends on 01.
3. **03-rdkit-from.** `from_smiles` and `from_rdkit_mol`, the shared converter, the R2 comparator, provenance, every input refusal; the live module with US3, US4, US5, US7 and the `from_rdkit_mol` part of US6 (R16). Depends on 01 and 02.
4. **04-rdkit-to.** `to_rdkit_mol` (R3, R9, R12, R20) and the round trips (US6, R10) in the live module. Depends on 03.
5. **05-release.** `__version__ = "0.6.0"` and its pin; README (requirements, Q-2 wording, every limit of §5.4, D-1, D-2, R6, R10, R11, R15, R18, R19, R25, the OIN deferral, `ck-record/2`); CHANGELOG `[0.6.0]` (including the `model_copy` behaviour of R6); the Living Master Plan working copy; parts 1, 2 and 3 and the live module through the lane. Depends on 01-04.

### 5.9 Contracts and dependencies

- Runtime dependencies unchanged: `pydantic>=2.6`, `numpy>=2.4.1`. `uv.lock` unchanged (Q-2 A). `tools/licence_gate.py` passes unchanged.
- RDKit: BSD-3-Clause; its bundled libraries allowed only in the test-only check environment (TJ's letter "1", ADR-0020). Tested version 2026.9.2. No run-time version floor: `rdkit_version` is recorded and the README names the tested version.
- RDKit's **published documentation only** (the Getting Started guide and the API reference at rdkit.org/docs), never its source. Every RDKit call the adapter makes is cited to its doc page in the slice proof; behaviour the docs do not state is reported, not relied on.
- The only packages fetched in this mission are slice 02's floor run (R8), each licence read first and recorded. Any other new package is a stop for the lead, licence first.

## 6. Negative Constraints

- **DO NOT** import `rdkit` or `oin_smiles` at module level anywhere under `src/eta_chemkit`, or from `eta_chemkit/__init__.py` or `adapters/__init__.py`.
- **DO NOT** add rdkit to `[project.dependencies]`, to an extra, to `uv.lock` or to `.venv` (Q-2 A).
- **DO NOT** read, list or search OIN-SMILES or any `oin-*` path; **DO NOT** create `oin_adapter.py` or design its API.
- **DO NOT** read RDKit's source code; only its published documentation, each API cited in the proof.
- **DO NOT** fall back silently: no backend means `MISSING_OPTIONAL_BACKEND`; an unmappable feature, a charge site that is not known, or a stereo element that cannot be kept means `UNSUPPORTED_STRUCTURE` or `EMBED_FAILED`, never a dropped isotope, charge site, bond or stereo element. The losses §5.4 lists are the only stated ones.
- **DO NOT** accept RDKit's unseeded `-1`, run the embedding with more than one thread, or change any other ETKDGv3 default (R25).
- **DO NOT** mutate the caller's `rdkit.Chem.Mol`.
- **DO NOT** change any older test beyond R1 (a), (b), (c) and the version pin in slice 05. Any other edit is a stop for the lead.
- **DO NOT** add `formal_charges` to `graph_key` or `diff_topology` (R24), or change `ck1`.
- **DO NOT** change `runners/`, `validators/`, `geom/` or `core/io_xyz.py` for Q-1 (R6), except dropping an explicit `record_schema` argument if a runner passes one (R4).
- **DO NOT** add packages to `tools/rdkit_check/requirements.txt`, or build or run the check environment or the floor environment inside any repository or `.venv`.
- **DO NOT** write to `tests/candidate_outputs/` or `tests/fixtures/`.
- **DO NOT** touch `docs/handoff/`, an `Eta_Scripts` folder, or Eta-RxnCat's or Eta-TSOpt's repositories.
- **DO NOT** run anything but CPU work, and only through the host lane. **DO NOT** put home paths or host names in tracked files.

## 7. Risks & Mitigation

| Risk | Mitigation |
|---|---|
| RDKit behaviour the docs leave unstated (sanitize flags, 3D stereo perception, the log blocker). | Live module required at 03, 04, 05 with 0 skips; each call cited; unstated behaviour reported; a false `EMBED_FAILED` or failed round trip is a stop for the lead. |
| The stereo comparator rejects a valid embedding (meso, pseudo-asymmetric). | R2 compares CIP labels per specified element; R23's live set includes meso and symmetric cases. |
| ETKDG stalls on a large or strained molecule. | README states it; the caller bounds the call; live tests use 40 heavy atoms or fewer under the lane's timeout (R19). |
| Q-1 touches `asset`, whose radius is the whole graph. | R6 decides every build site; `None` is omitted from every dump (R8) and v0.5.0 bytes are proven identical; only three source files change. |
| A record with formal charges is unreadable by v0.5.0. | R4: it is `ck-record/2`, which v0.5.0 refuses as an unknown schema; `/1` stays byte-identical. TJ has the choice as an FYI. |
| The serializer mechanism needs a newer pydantic than the floor. | R8's floor run at 2.6.4; a failure is a stop (a floor change is the lead's). |
| The Kekulé form changes on the way through RDKit. | R9 sanitizes without aromaticity perception; US6 tests a non-default Kekulé form. R10 states the `graph_key(bonds="asset")` consequence. |
| RDKit's log state races across threads. | R18: the scoped blocker, or a stated limit. |
| The check environment covers Linux x86-64 only. | The README says so; macOS waits for v0.9.0's CI matrix. |

## 8. Success Metrics

- The handoff's acceptance checks pass: `import eta_chemkit` with neither backend (US1); every adapter function gives `MISSING_OPTIONAL_BACKEND` without RDKit (US2); core (boundary) and installed (conversion) tests pass (US3-US7).
- US1-US11 each have a passing test named in a slice proof.
- Parts 1 and 2 pass at their v0.5.0 counts plus `tests/test_formal_charges.py`'s tests, with 7 skips instead of 6; the only older-test edits are R1's and the version pin (the diff is in the proofs).
- Part 3 passes in under 30 s and 300 MB through the lane.
- The live module passes with `CHEMKIT_REQUIRE_RDKIT_CHECK=1` and 0 skipped; wall time and RSS recorded.
- A `CalculationRecord` (fake engine) on an asset with `formal_charges` is `ck-record/2`; one without is byte-identical to v0.5.0 (US11).
- The licence gate passes unchanged, `uv.lock` is byte-identical to `main`'s, and no `oin` file exists.

## Slices

<!-- BEGIN HACF GENERATED: slices -->
| id | slice | intent |
|---|---|---|
| OPR.0.6.0.1 | slices/01-adapters-seam | Append the four adapter error codes with mission R1's exact older-test edits and create eta_chemkit.adapters (lazy exports, the backend-neutral _backend.require, and rdkit_adapter.py whose three functions check their arguments and require rdkit), proven with no rdkit installed. |
| OPR.0.6.0.2 | slices/02-formal-charges | Add the optional ChemicalAsset.formal_charges (validated per R7, omitted from every dump when None per R8, permuted per R6) and version records that carry it as ck-record/2 per R4, keeping every v0.5.0 asset and record byte-identical and proving the mechanism at pydantic 2.6. |
| OPR.0.6.0.3 | slices/03-rdkit-from | Build from_smiles and from_rdkit_mol on one shared converter with seeded single-thread ETKDGv3 embedding, the R2 stereo comparator, the section 5.4 provenance and every refusal of mission section 5.3, from RDKit's documentation only, proven live in the check environment. |
| OPR.0.6.0.4 | slices/04-rdkit-to | Build to_rdkit_mol with formal charges per R3, the asset's Kekule bonds kept by sanitizing without aromaticity perception (R9), stereo from 3D unless the coordinates are a depiction (R12), and bond-less or 1.5-order assets refused (R9, R20), and prove both round trips live. |
| OPR.0.6.0.5 | slices/05-release | Release v0.6.0: version 0.6.0 with its pin, the README and CHANGELOG stating every limit the mission names, the Living Master Plan working copy, and parts 1-3 and the live module passing through the lane. |
<!-- END HACF GENERATED: slices -->

## Status

- compiled
