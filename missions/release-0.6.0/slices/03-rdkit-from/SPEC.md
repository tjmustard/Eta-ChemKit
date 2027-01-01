---
id: OPR.0.6.0.3
slice: 03-rdkit-from
mission: release-0.6.0
status: active
stage: wip
verified: "2027-01-01 against scaffold (hyper_scope slice create)"
created: "2027-01-01"
intent: "Build from_smiles and from_rdkit_mol on one shared converter with seeded single-thread ETKDGv3 embedding, the R2 stereo comparator, the section 5.4 provenance and every refusal of mission section 5.3, from RDKit's documentation only, proven live in the check environment."
depends_on: [OPR.0.6.0.1, OPR.0.6.0.2]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: adapters
parent: eta_chemkit
hacf_touches: ["src/eta_chemkit/adapters/*.py", tests/test_adapters.py, tests/rdkit_check/test_rdkit_adapter.py]
hacf_oracle: [[uv, run, pytest, tests/test_adapters.py, tests/test_formal_charges.py, tests/rdkit_check, "-q"], [uv, run, python, "-I", tools/licence_gate.py]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: RDKit into ChemKit (from_smiles, from_rdkit_mol)

## Intent

Build `from_smiles` and `from_rdkit_mol` on one shared converter, with seeded single-thread ETKDGv3 embedding, the R2 stereo comparator, the §5.4 provenance and every refusal of mission §5.3, from RDKit's published documentation only, and prove them live in the check environment.

## Covers

US3, US4, US5, US7

## 1. The Confidence Mandate

**Score: 9/10.** Mission §5.3, §5.4, R2, R5, R11, R13-R19, R23 and R25 fix every step, refusal, code and provenance key, and the live module's guard and run are the existing ones (ADR-0020). The point short of 10 is RDKit behaviour the docs may not state exactly (3D stereo perception and CIP labels on meso centres, the total-H query, the log blocker). The builder cites each call's doc page and reports anything unstated; a false `EMBED_FAILED` or a valid molecule refused is a stop for the lead.

## Mini-requirements

1. **`from_smiles`** per mission §5.3 steps 1-7: checks, `require("rdkit")`, parse (log per R18), refuse dummies and isotopes, refuse specified stereo under `embed_3d=False` (R11), `AddHs`, ETKDGv3 with only `randomSeed` and `numThreads = 1` changed (R25) or a 2D depiction, the R2 check, the shared converter.
2. **`from_rdkit_mol`** per mission §5.3 steps 1-5, with every refusal of R14c, R16 and R17, kekulizing a copy only when it has aromatic bonds (R9).
3. **The shared converter**: mission §5.3 step 4; `formal_charges` `None` when every charge is 0, else a tuple (R5); multiplicity per R15 with `multiplicity_source`.
4. **The R2 comparator** (private, shared): CIP labels of the specified centres and double bonds, perceived from 3D on a copy, against the input's, on the input's atom indices; unspecified elements counted into `stereo_unspecified`. `from_smiles` maps a mismatch to `EMBED_FAILED`; `from_rdkit_mol` to `UNSUPPORTED_STRUCTURE` (R17).
5. **Provenance** exactly the §5.4 keys for each `coords_kind`; inherited provenance parsed and cleared per R13 and R14a.
6. **Errors** only `ChemKitError` (R14): every RDKit call wrapped, each RDKit or Pydantic exception mapped to the step's code naming its type; SMILES echo capped (R19).
7. **Live module** `tests/rdkit_check/test_rdkit_adapter.py`: the guard of `test_rdkit_equivalence.py`; the R23 SMILES set (about 20, 40 heavy atoms or fewer) for US3 (including `preflight` with `bonds="asset"` and `"infer"`, profile `organic`), US4 (twice in one process, once in a fresh process with a different `PYTHONHASHSEED`; two seeds on n-octane differ), US5 (each specified element kept; `CC(O)CC` and `CC=CC` embed with `stereo_unspecified` counted; a patched comparator gives `EMBED_FAILED`), US7 (each refusal of this slice's functions and its code), and R16's remedy (`from_rdkit_mol(Chem.AddHs(m, addCoords=True))` on each R23 molecule as a heavy-atom molecule with a conformer).
8. **Core tests** (`tests/test_adapters.py`): the placeholder tests of slice 01 for these two functions are replaced by the new behaviour's pre-import checks; nothing in the core suite needs rdkit.

## 3. Implementation Plan (Task List)

- [x] Read the RDKit documentation pages each call needs and list them (the proof's citation table).
- [x] Write the live module's tests for US3, US4, US5, US7 and R16 first; run them in the check environment through the lane and record which fail.
- [x] The converter and the R2 comparator (items 3-4).
- [x] `from_smiles` (item 1), then `from_rdkit_mol` (item 2), provenance and error mapping (items 5-6).
- [x] The live module with `CHEMKIT_REQUIRE_RDKIT_CHECK=1` in the scratch check environment through the lane, 0 skipped, wall time, RSS, platform and `rdkit.__version__` recorded; parts 2 and 3 and the licence gate through the lane.
- [x] `hypergraph_updater.py --from-diff`; write the proof with `hyper_spec.py proof`.

**Operating notes.** The check environment is built from `tools/rdkit_check/requirements.txt` in scratch, outside every repository and `.venv`, as release-0.3.1 did. Every run goes through the host heavy-job lane. Stage explicit paths only.

## 4. The Negative Space (Constraints)

- **DO NOT** read RDKit's source; cite a documentation page for every call.
- **DO NOT** accept `-1` as a seed, use more than one thread, or change any other ETKDGv3 default.
- **DO NOT** drop a stereo element, charge site, isotope or bond silently; refuse with the mission's code.
- **DO NOT** mutate the caller's molecule.
- **DO NOT** add a package to `tools/rdkit_check/requirements.txt`, or make the core suite need rdkit.
- **DO NOT** edit an older test, or pin any coordinate as a fixture.

## Proof contract

- [ ] The live module passes with `CHEMKIT_REQUIRE_RDKIT_CHECK=1` and 0 skipped through the lane (wall time, RSS, platform and rdkit version recorded); parts 2 and 3 and the licence gate exit 0; part 2 shows the new module as one collected skip.
- [ ] US3: every R23 SMILES converts with explicit Hs in parse order, `preflight` reports no ERROR under both bond sources, and provenance holds exactly the §5.4 keys.
- [ ] US4: coordinates are bitwise-identical in one process and in a fresh process with a different `PYTHONHASHSEED`; two seeds differ on n-octane.
- [ ] US5: every specified stereo element is kept; unspecified ones embed and are counted; a forced mismatch raises `EMBED_FAILED`.
- [ ] US7: each refusal of `from_smiles` and `from_rdkit_mol` in mission §5.3 gives its code; no RDKit or Pydantic exception escapes; R16's `AddHs(addCoords=True)` remedy succeeds on every R23 molecule.
- [ ] A citation table names the RDKit documentation page for every RDKit call, and lists any behaviour the docs do not state.

## Source material

- `missions/release-0.6.0/SPEC.md` §5.3, §5.4, §5.5, R2, R5, R9, R11, R13-R19, R23, R25.
- `tests/rdkit_check/test_rdkit_equivalence.py` (the module guard), `tools/rdkit_check/requirements.txt`.
- `src/eta_chemkit/adapters/` (slice 01), `src/eta_chemkit/core/asset.py` (slice 02's `formal_charges`).
- RDKit's published documentation (rdkit.org/docs: Getting Started, API reference).

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- OPR.0.6.0.1 (the seam and codes).
- OPR.0.6.0.2 (`formal_charges`).
