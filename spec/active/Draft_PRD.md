---
intent: 'v0.6.0 ships a lazy, optional RDKit adapter (from_rdkit_mol, to_rdkit_mol, from_smiles with seeded, provenance-recorded 3D embedding) that imports rdkit only from the user''s own environment and fails with MISSING_OPTIONAL_BACKEND when it is absent; the OIN-SMILES adapter is deferred (on hold) behind a clean adapters seam.'
hacf_schema: 1
hacf_type: SuperPRD
hacf_status: draft
lore_refs: [ADR-0001, ADR-0002, ADR-0004, ADR-0020, ADR-0030]
---

# SuperPRD: Release v0.6.0, optional RDKit adapter (OIN-SMILES deferred)

## Intent

Give ChemKit callers a lazy, optional RDKit adapter: `from_rdkit_mol`, `to_rdkit_mol` and `from_smiles`.
`from_smiles` embeds 3D coordinates with a fixed seed and records how it did so in provenance. rdkit is
imported only from the caller's own environment and never becomes a ChemKit dependency. Without it, each
function raises `MISSING_OPTIONAL_BACKEND`. The OIN-SMILES adapter is deferred (on hold) behind the same
seam.

Written by the architect seat (spec.architect) for the lead's row qitem-20270101080032-6ba5eadb7d62dead,
from: `docs/handoff/v0.6.0.md` (TJ's milestone spec, read-only), the Master Handoff's rules,
`docs/Living_Master_Plan.md`, the code on `main` at 93e0a2f (v0.5.0), `tools/rdkit_check/`, ADR-0020 and
the open follow-ups in `missions/release-0.5.0/NOTES.md` and `missions/release-0.4.0/NOTES.md`.
Iterative state: `spec/compiled/architecture.yml` holds 18 nodes, all clean. No lore node is binding
(`hyper_lore.py list --json`: 37 nodes, all PROPOSED, all `origin: agent`). The lore cited is context.

Interview mode: the project routes every human question to TJ through the lead as a lettered question
with a default (lead row, "Questions for TJ"). The Phase 1-4 questions are therefore answered from the
codebase or decided here with the reason, and only the real forks are left as **Q-1** and **Q-2** (section 2).

## 1. Introduction & Goals

**Problem.** Eta-ChemKit's `ChemicalAsset` is the shared structure model of the Eta ecosystem, but
nothing can get a structure into it from a SMILES string or an RDKit molecule, or hand one back to
RDKit. Each Eta repository (Eta-RxnCat first) keeps its own RDKit glue for that. The handoff asks for an
optional adapter that does this without putting RDKit into ChemKit's core or its dependency tree.

**Solution overview.**
- A new subpackage, `eta_chemkit.adapters`, with one module, `rdkit_adapter.py`, offering three functions:
  - `from_rdkit_mol(mol, *, conf_id=-1) -> ChemicalAsset`;
  - `to_rdkit_mol(asset) -> rdkit.Chem.Mol`;
  - `from_smiles(smiles, embed_3d=True, *, seed=61453) -> ChemicalAsset`.
- `rdkit` is imported only inside those functions, by `importlib.import_module`, from whatever
  environment the caller runs in. If it cannot be imported, the call raises `ChemKitError` with
  `MISSING_OPTIONAL_BACKEND` and an install hint. `import eta_chemkit` and `import eta_chemkit.adapters`
  never import rdkit.
- `from_smiles` with `embed_3d=True` embeds one conformer by ETKDGv3 with a fixed seed and one thread.
  It records `rdkit_version`, the method and the seed in `provenance`, and checks that the embedded
  stereo matches the SMILES.
- The OIN-SMILES adapter is **deferred**. OIN-SMILES is on hold by project rule: no seat reads its code
  or API without TJ's separate go. v0.6.0 builds no `oin_adapter.py`, not even a stub, and designs no
  OIN signature. The adapters package and its lazy pattern are the seam it will plug into (section 5.6).

**Audience.** Python callers of `eta_chemkit` who already have RDKit in their own environment: agents in
CodeMode scripts, and Eta-RxnCat and Eta-TSOpt at the v0.9.x migrations.

**Deviations from the handoff (v0.6.0.md), each with its reason.**

| Handoff item | This draft | Why |
|---|---|---|
| `src/eta_chemkit/adapters/oin_adapter.py`, `from_oin_smiles`, `to_oin_smiles` | Not built. Deferred. | OIN-SMILES is on hold (project rule). Its API is not to be guessed (lead ruling 01-01 08:00Z). |
| "`OIN-SMILES` & `RDKit`" in the milestone title | RDKit only. | Same reason. |
| Acceptance "neither `oin_smiles` nor `rdkit` is installed" | Kept for both names: the import test also proves `oin_smiles` is never imported. | That check needs no OIN code. |
| `from_smiles(smiles: str, embed_3d: bool = True)` | The same, plus a keyword-only `seed`. | The lead's constraint: embedding is random, so the seed must be specified and recorded. |

## 2. Confidence Mandate

**Score: 8/10.** The adapter's boundary, its failure codes and its tests can be specified from ChemKit's
code and RDKit's public documentation alone. Two forks belong to TJ; neither blocks slices 01, 03 or 04.

**Q-1 (TJ): per-atom formal charges.** `ChemicalAsset` holds only a total `charge`. RDKit holds a formal
charge on every atom. So a nitro group (N+, O-), an ammonium ion or a zwitterion cannot round-trip: the
charge sites are lost on the way in, and `to_rdkit_mol` cannot rebuild a molecule that RDKit will sanitize.
- **A (recommended):** add an optional `formal_charges: tuple[int, ...] | None = None` to `ChemicalAsset`.
  - It is validated as a new step 10 after the atom-map step: its length is n and its sum equals `charge`, else `INVALID_CHARGE`.
  - It is left out of the JSON dump when it is `None`, so every v0.5.0 asset and `ck-record/1` record serializes byte-identically.
  - It is a core-model change (v0.1.0's model, ADR-0001), so it is its own droppable slice (02).
- **B:** keep the model; the adapter writes the charges into `provenance["formal_charges"]` as a comma list.
  That puts data in the provenance map, and a record reader cannot validate it. Not recommended.
- **C:** lossy. Only the total charge is kept. `to_rdkit_mol` sets every formal charge to 0 and raises
  `UNSUPPORTED_STRUCTURE` when RDKit cannot sanitize the result, which covers most charged species.
  Slice 02 is dropped.

*Default if unanswered when slice 03 starts: slices 03-05 are written so that A and C differ only in the
items marked "(Q-1)"; slice 02 waits for the answer and nothing before it depends on it.*

**Q-2 (TJ): the `[rdkit]` extra.** The Master Handoff lays out `pyproject.toml` with `[oin]`, `[rdkit]`
and `[cli]` extras, and v0.1.0 shipped them empty (`rdkit = []`, `oin = []`, `cli = []`). The lead's
standing ruling is that RDKit is never a ChemKit dependency, not even an extra (ADR-0020).
- **A (recommended):** keep `rdkit = []` and `oin = []` empty, as now. The README says plainly that
  `pip install eta-chemkit[rdkit]` installs nothing, and that the caller installs RDKit in their own
  environment. No packaging change.
- **B:** remove the empty `rdkit` and `oin` extras, so that nothing suggests an install route that does
  not exist. This departs from the handoff's layout.
- **C:** fill it (`rdkit = ["rdkit>=2026.9.2"]`). rdkit then enters `uv.lock` and the licence gate
  (ADR-0004). RDKit's wheel bundles native libraries that TJ's letter "1" allowed only in the test-only
  scratch environment, so C needs a new licence letter and reverses the lead's ruling.

*Default if unanswered: A. It changes nothing, so no slice waits on Q-2; only the README wording in
slice 05 depends on it.*

**Decided here (not TJ questions), each open to the red team:**
- D-1. Every asset the adapter makes has **explicit hydrogens**, because `ChemicalAsset` has no implicit-H field. `from_smiles` adds them with RDKit's `AddHs`. `from_rdkit_mol` refuses a molecule with implicit or count-only hydrogens and tells the caller to add them with coordinates first.
- D-2. **Kekulé bond orders.** Aromatic bonds become 1.0 or 2.0 on a kekulized copy; the caller's molecule is never changed. Only single, double and triple bonds map (1.0, 2.0, 3.0). Any other RDKit bond type (dative, zero, ionic, quadruple, hydrogen, other) raises `UNSUPPORTED_STRUCTURE`: it fails closed, the stance of ADR-0030.
- D-3. `embed_3d=False` gives RDKit's **2D depiction** coordinates (z = 0, after `AddHs`), marked `provenance["coords_kind"] = "2d_depiction"`. Stereo is not encoded in them. The input SMILES is kept in provenance.
- D-4. No force-field clean-up after embedding (no MMFF or UFF) in v0.6.0: ETKDGv3 geometry only.
- D-5. The adapter's functions are exported from `eta_chemkit.adapters`, **not** from the `eta_chemkit` top level. A bare `eta_chemkit.from_smiles` would not say which backend it uses once the OIN adapter exists.

## 3. Scope

**In scope.**
1. `src/eta_chemkit/adapters/__init__.py`: the package, its lazy exports, and one private backend loader (`_backend.py`) that turns any `ImportError` into `MISSING_OPTIONAL_BACKEND`.
2. `src/eta_chemkit/adapters/rdkit_adapter.py`: `from_rdkit_mol`, `to_rdkit_mol`, `from_smiles` (section 5.3).
3. Four new error codes (52 to 56): `INVALID_ADAPTER_INPUT`, `INVALID_SMILES`, `EMBED_FAILED`, `UNSUPPORTED_STRUCTURE`.
4. (Q-1 A only) the optional `ChemicalAsset.formal_charges`.
5. `tests/test_adapters.py` for the core suite, with no rdkit. It joins suite part 3.
6. `tests/rdkit_check/test_rdkit_adapter.py`: the live round trips in the existing `tools/rdkit_check` environment, opt-in by `CHEMKIT_REQUIRE_RDKIT_CHECK=1` and required at the release gate.
7. Release: `__version__ = "0.6.0"`, README, CHANGELOG `[0.6.0]`, the Living Master Plan working copy, the ledger nodes.

**Out of scope.**
- The OIN-SMILES adapter, any `oin_*` file, any reading of OIN-SMILES (on hold).
- RDKit as a dependency or a filled extra (Q-2 C would need TJ).
- Force-field optimization, conformer ensembles, more than one conformer per call.
- SMARTS, reaction SMILES, query molecules, Mol blocks, InChI.
- Top-level `eta_chemkit` exports of the adapter functions (D-5).
- The CLI and skill manifest (v0.7.0).
- The open follow-ups from earlier missions, none of which is adapter work (section 5.8).

## 4. User Stories (Atomic)

| ID | User Story | Acceptance Criteria | Priority |
|---|---|---|---|
| US1 | As a caller without RDKit, I want `import eta_chemkit` and `import eta_chemkit.adapters` to work and import neither `rdkit` nor `oin_smiles`. | A subprocess test, run with a `rdkit` and an `oin_smiles` on the path that raise on import, imports both and finds neither in `sys.modules`. | P0 |
| US2 | As a caller without RDKit, I want each adapter function to raise a structured `MISSING_OPTIONAL_BACKEND` with an install hint. | With `rdkit` absent, and separately with an `import rdkit` that raises `ImportError`, each of the three functions raises `ChemKitError` with code `MISSING_OPTIONAL_BACKEND`. The payload's `suggested_fix` names installing RDKit into the caller's own environment. The message names the exception type but not the import error's text (no paths). | P0 |
| US3 | As a caller with RDKit, I want `from_smiles` to give an all-explicit-H 3D `ChemicalAsset` with its charge, multiplicity, atom maps and provenance. | Live: a set of about 20 SMILES (neutral, charged (Q-1), aromatic, stereo R/S and E/Z, atom-mapped, two-fragment salt, radical) all convert. Heavy atoms keep SMILES parse order and Hs follow. `preflight` reports no ERROR. Provenance holds the keys of section 5.4. | P0 |
| US4 | As a caller, I want `from_smiles` to be reproducible under a stated scope. | Live: the same SMILES and seed, called twice in one process and once in a fresh process, give bitwise-identical coords. Two different seeds on a flexible molecule (n-octane) give different coords. The README states what is and isn't reproducible (section 5.4). | P0 |
| US5 | As a caller, I want the embedded geometry to keep the SMILES's stereochemistry, or to get an error. | Live: for each stereo SMILES, the canonical isomeric SMILES of `to_rdkit_mol(from_smiles(s))`, with stereo assigned from 3D, equals that of `s`. An internal stereo mismatch raises `EMBED_FAILED` (tested by patching the check). | P0 |
| US6 | As a caller, I want `from_rdkit_mol` and `to_rdkit_mol` to round-trip. | Live: `from_rdkit_mol(to_rdkit_mol(a))` equals `a` in every field but provenance, for every US3 asset. `to_rdkit_mol(from_rdkit_mol(m))` keeps atom order, elements, Kekulé bond orders, formal charges (Q-1), atom map numbers and coordinates bitwise. | P0 |
| US7 | As a caller, I want unsupported input refused with a named code, never silently altered. | Core and live: a bad SMILES gives `INVALID_SMILES`. Reaction SMILES (`>`), dummy atoms (`*`), isotopes, implicit Hs in `from_rdkit_mol`, a missing conformer, and a non-single/double/triple bond each give `UNSUPPORTED_STRUCTURE`. Bad argument types and a negative seed give `INVALID_ADAPTER_INPUT`. | P0 |
| US8 | As a maintainer, I want the core suite to need no RDKit and stay in its time budget. | `tests/test_adapters.py` passes with no rdkit and joins part 3, which stays under 30 s and 300 MB through the lane. Part 2 gains one collected skip (the new check module) and nothing else. | P0 |
| US9 | As TJ, I want the OIN seam left clean and the deferral stated. | There is no `oin_adapter.py`. The adapters package docstring, the README and the CHANGELOG say the OIN-SMILES adapter is deferred pending TJ's go. The loader in `_backend.py` takes a backend name, so OIN needs no change to it. | P1 |
| US10 | (Q-1 A) As a caller, I want per-atom formal charges on `ChemicalAsset`. | `formal_charges` validates (length n, integer, sum equals `charge`, else `INVALID_CHARGE`). It is left out of JSON when `None`. Every v0.5.0 record in the test suite serializes byte-identically. | P1 |

## 5. Technical Specifications

### 5.1 Architecture and trade-offs
- **Layering.** `adapters` is a new Module node, `member_of: eta_chemkit`, `depends_on: core` (`asset`, `errors`, `frozen`) only. It does not depend on `geom`, `validators`, `logging` or `runners`; only its live tests use `preflight` and `graph_key`. No existing module depends on it.
- **Lazy import, two levels.** (1) `eta_chemkit/__init__.py` is unchanged except for the version: the adapters are not in its `_LAZY` map (D-5). (2) `adapters/__init__.py` exports the three names through its own `__getattr__`, in the pattern of release 0.4.0 R18. `rdkit_adapter.py` has no module-level third-party import; each public function calls `_backend.require("rdkit")` first, or after the ChemKit-side argument checks for `from_smiles` and `to_rdkit_mol` (5.3).
- **Backend loader.** `_backend.require(name) -> ModuleType` calls `importlib.import_module(name)` and catches `ImportError` (and so `ModuleNotFoundError`). It raises `MISSING_OPTIONAL_BACKEND` with `from None`, so a broken install never leaks a traceback path. It imports submodules (`rdkit.Chem`, `rdkit.Chem.rdDistGeom`, and so on) the same way. It caches nothing, so a test can add or remove a fake between calls.
- **Trade-off, fakes against live.** Fakes in the core suite prove only the boundary: missing backend, lazy import, argument checks, the error-code table. Conversion correctness is proven only live, against real RDKit 2026.9.2 in the check environment, and that proof is **required** at the release gate (a skip there is a failure), as ADR-0020 set for `rdkit_connectivity`. A fake RDKit detailed enough to test conversion would test the fake.
- **RDKit documentation only.** The builder reads RDKit's published documentation (the Getting Started guide and the API reference at rdkit.org/docs), never its source. Every RDKit call the adapter makes is cited to its doc page in the slice proof. An API whose behaviour the docs do not state is not relied on; the builder reports it (as with the PySCF ruling, release-0.5.0 NOTES 07:29Z).

### 5.2 Error codes (52 to 56)
Appended after `INVALID_RECORD`, in this order, under a `# v0.6.0: adapters` comment:

| Code | Raised when |
|---|---|
| `INVALID_ADAPTER_INPUT` | A caller fault: wrong argument type (`smiles` not a `str`, `asset` not a `ChemicalAsset`, `mol` not an `rdkit.Chem.Mol`, `embed_3d` not a `bool`, `seed` not an `int`, or a `bool`), a negative seed or one of 2**31 or more, or a `conf_id` the molecule does not have. |
| `INVALID_SMILES` | RDKit cannot parse the string, it is empty, or it is longer than 100,000 characters. |
| `EMBED_FAILED` | ETKDGv3 returns no conformer, or the embedded stereo does not match the SMILES (US5). |
| `UNSUPPORTED_STRUCTURE` | The molecule has something ChemicalAsset cannot hold, or RDKit cannot sanitize the molecule `to_rdkit_mol` builds (D-1, D-2, US7). The message names the atom or bond index and the feature. |

The five `len(ErrorCode) == 52` pins move to 56. They are in tests/test_core_asset.py,
tests/test_core_elements.py, tests/test_geom_transforms.py, tests/test_records.py and
tests/test_preflight_validator.py. These are count-coupling edits of the kind the v0.4.0 lead ruling
(04:08Z) allowed; no other existing test changes meaning. `logging/records.py`'s status-to-codes table
is not changed: an adapter is not a runner and writes no record.

### 5.3 Function contracts
All three raise only `ChemKitError`, with the codes in 5.2 or `MISSING_OPTIONAL_BACKEND`, plus any
`ChemKitError` that `ChemicalAsset`'s own validator raises (for example, `INVALID_ATOM_MAP` for repeated
RDKit atom map numbers, passed through unchanged). No RDKit exception escapes: the adapter catches it at
each RDKit call and names its type in the message.

**`from_smiles(smiles: str, embed_3d: bool = True, *, seed: int = 61453) -> ChemicalAsset`**
1. Argument checks (`INVALID_ADAPTER_INPUT`, `INVALID_SMILES` for empty or too long, or containing `>`), then `require("rdkit")`.
2. Parse with RDKit's SMILES parser, default sanitization, RDKit's log silenced for the call. `None` gives `INVALID_SMILES`.
3. Refuse dummy atoms (atomic number 0) and isotope labels (`UNSUPPORTED_STRUCTURE`).
4. `AddHs`.
5. If `embed_3d`: ETKDGv3 parameters with `randomSeed = seed` and `numThreads = 1`, one conformer. A failure gives `EMBED_FAILED`, naming the seed. Then the stereo check: on a copy, assign stereo from 3D, and compare the canonical isomeric SMILES (Hs removed) with the input's. A difference gives `EMBED_FAILED`. Otherwise compute 2D depiction coordinates (D-3).
6. Build the asset through the shared converter (below), with the provenance of 5.4.

**`from_rdkit_mol(mol, *, conf_id: int = -1) -> ChemicalAsset`**
1. `require("rdkit")`, then type checks. `conf_id` must name an existing conformer; -1 means the default conformer. No conformer at all gives `UNSUPPORTED_STRUCTURE`.
2. Refuse: dummy atoms, isotopes, any atom with implicit Hs or a non-zero explicit H count (D-1), and any bond other than single, double, triple or aromatic.
3. Kekulize a copy. A failure gives `UNSUPPORTED_STRUCTURE`.
4. The shared converter: symbols and Z from the atoms in index order; coords as float64 Å from the conformer; `bonds` from the Kekulé bond types (1.0, 2.0, 3.0); `charge` = the sum of formal charges; `formal_charges` (Q-1 A); `atom_map_ids` = the atom map numbers, or `None` when all are 0. `multiplicity` is the molecule property `eta_chemkit_multiplicity` if present, else the sum of radical electrons + 1 (a high-spin reading, stated in the README).
5. Provenance: if the molecule carries `eta_chemkit_provenance` (written by `to_rdkit_mol`), start from it. Then set the adapter keys of 5.4, which take precedence.

**`to_rdkit_mol(asset: ChemicalAsset) -> rdkit.Chem.Mol`**
1. Type check, then `require("rdkit")`.
2. Build an editable molecule: one atom per asset atom, in order, each with no implicit Hs. Set formal charges (Q-1 A: from `formal_charges`; C: all 0), and atom map numbers from `atom_map_ids`.
3. Bonds: order 1.0, 2.0 or 3.0 maps to single, double or triple; 1.5 maps to aromatic; any other order gives `UNSUPPORTED_STRUCTURE`, naming the bond. An asset with no bonds gives a molecule with no bonds; the adapter does not infer bonds.
4. One conformer from `coords`. Sanitize; a failure gives `UNSUPPORTED_STRUCTURE` with RDKit's exception type. Assign stereo from 3D unless every z is exactly 0.0 (a 2D depiction).
5. Molecule properties: `eta_chemkit_charge`, `eta_chemkit_multiplicity`, `eta_chemkit_provenance` (the provenance as sorted-key JSON), and `eta_chemkit_version`.

### 5.4 Provenance and reproducibility (the lead's embedding constraint)
Keys written by the adapter; every value is a string, as `FrozenMap[str, str]` requires:

| Key | Value |
|---|---|
| `adapter` | `rdkit` |
| `adapter_function` | `from_smiles` or `from_rdkit_mol` |
| `rdkit_version` | `rdkit.__version__` |
| `eta_chemkit_version` | `eta_chemkit.__version__` |
| `smiles` | the input string, as given (`from_smiles` only) |
| `coords_kind` | `3d_etkdg`, `2d_depiction` or `rdkit_conformer` |
| `embed_method` | `ETKDGv3` (`3d_etkdg` only) |
| `embed_seed` | the seed, in decimal (`3d_etkdg` only) |
| `embed_threads` | `1` (`3d_etkdg` only) |

**Reproducible.** The same SMILES string, seed, RDKit version and platform give bitwise-identical
coordinates in any process: one thread, a fixed seed, and no wall-clock or hash-seed input. US4 tests this
in the check environment, in one process and across two.

**Not reproducible, and the README says so.**
- Across RDKit versions, and across platforms (the check environment is Linux x86-64 only; macOS is not measured).
- Across SMILES strings that spell the same molecule: atom order follows the string, and so does the embedding.
- Stereocentres the SMILES leaves unspecified: the seed decides them, and they are not flagged.
- `to_rdkit_mol` followed by RDKit's own embedding, which is the caller's business.

The default seed, 61453, is a fixed documented constant, so `from_smiles` is deterministic by default, as
the Living Master Plan's "deterministic foundation library" asks. RDKit's `-1` ("do not seed") is not
accepted.

### 5.5 Tests and suite parts
- **Core, no rdkit: `tests/test_adapters.py`, in part 3.**
  - US1 in a subprocess, with raising `rdkit` and `oin_smiles` fakes on `sys.path`.
  - US2 for every function: rdkit absent, and `import rdkit` raising `ImportError`.
  - The `INVALID_ADAPTER_INPUT` and `INVALID_SMILES` checks that run before the import, proven with rdkit absent.
  - The four codes' order and values.
  - `adapters.__all__` and `__dir__`.
  - Part 3 becomes `tests/test_records.py tests/test_runner_contract.py tests/test_runners.py tests/test_adapters.py`. Budget: under 30 s and 300 MB through the lane (v0.5.0 measured 18.6 s; the new file adds about 2 s of subprocesses).
  - Part 4 is needed only if part 3 measures 30 s or more.
- **Live: `tests/rdkit_check/test_rdkit_adapter.py`, in the check environment only.**
  - It carries the same module guard as `test_rdkit_equivalence.py`: it skips without rdkit, and with `CHEMKIT_REQUIRE_RDKIT_CHECK=1` a missing rdkit fails.
  - It needs neither `ETA_TSOPT_REPO` nor `ETA_RXNCAT_REPO`: its inputs are SMILES typed in the test.
  - It covers US3 to US7 and US10. Part 2 collects it as one more module-level skip (6 skips become 7, passed count unchanged).
  - The check environment's `requirements.txt` is **unchanged**: rdkit 2026.9.2, pillow, numpy 2.5.5, pytest and pydantic are already pinned by hash. A new package there is a stop for the lead.
- **Live run:** `CHEMKIT_REQUIRE_RDKIT_CHECK=1 PYTHONPATH=src python -m pytest -q tests/rdkit_check/test_rdkit_adapter.py` inside the scratch check environment, through the host lane. Wall time and RSS are recorded. It is required at slices 03, 04 and 05.
- **Candidate outputs: none.** No output of this milestone is pinned as a fixture. The live tests check invariants (graph equality, canonical SMILES, `preflight` with no ERROR, bitwise equality across runs), not coordinates. So nothing goes to `tests/candidate_outputs/` and nothing waits for promotion. An embedded geometry is not a checked quantity here.

### 5.6 The OIN seam (what is left for later)
- `_backend.require(name)` is backend-neutral.
- `adapters/__init__.py` has one `_LAZY` map, to which a later mission adds names.
- `MISSING_OPTIONAL_BACKEND`'s hint is built per backend name.
- The `oin = []` extra stays as the handoff laid it out (Q-2).
- Nothing else is designed for OIN. Its function names are the handoff's, and their contract is written only after TJ's go.

### 5.7 Blast radius (measured)
- `python3 .agents/scripts/hyper_ledger.py impact --files src/eta_chemkit/__init__.py,src/eta_chemkit/core/errors.py,pyproject.toml` gives the nodes `core`, `errors` and `eta_chemkit`. Its blast radius is every node but the new one: the error enum is imported everywhere, though adding members changes no existing code path.
- Slice 02 (Q-1 A) touches `asset`, whose dependants are `permutations`, `io_xyz`, all of `geom`, `validators`, `logging` and `runners`. `formal_charges` must therefore be carried through by every function that rebuilds an asset (`permutations.py`'s reindexing, `io_xyz`'s reader, the geom builders, and the runner's output geometry), or dropped by each with a stated reason. Slice 02 lists each constructor call site (`hyper_codegraph.py search --pattern 'ChemicalAsset\('`) and decides each one.
- New ledger node: `adapters` (Module, `member_of: eta_chemkit`, `depends_on: core`), set by `hyper_ledger.py ensure-node` and never by hand.

### 5.8 Open follow-ups from earlier missions (the lead asked to fold them in where they fit)
None fits an adapter milestone, so none is folded in; each stays where it is:
- 0.5.0 (a) and (c): xtb and PySCF tasks, and the 16 kB tail. Both wait on TJ's Q-3 B.
- 0.5.0 (b): geomeTRIC's licence. TJ's.
- 0.5.0 (d): `script_sha256` and charge and multiplicity to `_argv`. Runner internals, for a v0.5.x mission.
- 0.5.0 (e): HACF hook footer case. The HACF kit's, not this project's.
- 0.5.0 (f) and 0.4.0 (e): lore decisions, TJ's.
- 0.4.0 (a): the licence gate cannot read `dist-info/sboms`. This belongs with v0.9.0's licence audit. v0.6.0 adds no package to the project environment, so the gate sees nothing new.
- 0.4.0 (b): ruff. TJ's.
- 0.4.0 (c) and (d): topology_diff and its timing pin. Validator work.

### 5.9 Execution checklist (proposed slices; resolve compiles them)

| # | Slice | Content | Depends on |
|---|---|---|---|
| 01 | `01-adapters-seam` | The four error codes and their five pins; `adapters/__init__.py` and `_backend.py`; `rdkit_adapter.py` with the three functions doing their argument checks and `require("rdkit")`, then raising a placeholder `UNSUPPORTED_STRUCTURE` ("not yet built"); `tests/test_adapters.py` (US1, US2, US9); part 3 grows; the `adapters` ledger node. | none |
| 02 | `02-formal-charges` | (Q-1 A only; dropped on C) `ChemicalAsset.formal_charges`, validator step 10, JSON omission when `None`, each call site decided; US10. | TJ's Q-1 |
| 03 | `03-rdkit-from` | `from_rdkit_mol` and `from_smiles` with the shared converter, embedding, the stereo check and provenance; the live test module (US3, US4, US5, US7). | 01; 02 if Q-1 is A |
| 04 | `04-rdkit-to` | `to_rdkit_mol` and the round trips (US6) in the live module. | 03 |
| 05 | `05-release` | `__version__ = "0.6.0"` with its pin in `tests/test_core_asset.py` (the per-release pin, as in v0.5.0 slice 06); the README (requirements, every limit in 5.4, D-1 to D-3, the OIN deferral, the Q-2 wording); CHANGELOG `[0.6.0]`; the Living Master Plan working copy; parts 1, 2 and 3 and the live module through the lane. | 01, 03, 04 (and 02 if built) |

### 5.10 Contracts and dependencies
- The runtime dependencies are unchanged: `pydantic>=2.6` and `numpy>=2.4.1`. `uv.lock` does not change (Q-2 A). The licence gate is unchanged and must pass unchanged.
- RDKit: BSD-3-Clause; its bundled libraries are allowed only in the test-only check environment (TJ's letter "1", ADR-0020). Tested version 2026.9.2. No version floor is enforced at run time: the adapter records `rdkit_version`, and the README names the tested version.
- No new package anywhere. If the builder finds one is needed, it stops and tells the lead, and the licence is read first.

## 6. Negative Constraints
- **DO NOT** import `rdkit` or `oin_smiles` at module level anywhere under `src/eta_chemkit`, or from `eta_chemkit/__init__.py` or `adapters/__init__.py`.
- **DO NOT** add rdkit to `[project.dependencies]`, to an extra, to `uv.lock` or to the project `.venv` (Q-2 C would need TJ's letter).
- **DO NOT** read, list or search OIN-SMILES or any `oin-*` path; **DO NOT** create `oin_adapter.py` or design its API.
- **DO NOT** read RDKit's source code; only its published documentation, each API cited in the proof.
- **DO NOT** fall back silently: no backend means `MISSING_OPTIONAL_BACKEND`, and an unmappable feature means `UNSUPPORTED_STRUCTURE`, never a dropped isotope, charge site or bond.
- **DO NOT** accept RDKit's unseeded `-1`, and **DO NOT** run the embedding with more than one thread.
- **DO NOT** mutate the caller's `rdkit.Chem.Mol`; work on copies.
- **DO NOT** change the meaning of any existing test; only the five count pins and the version pin move.
- **DO NOT** add packages to `tools/rdkit_check/requirements.txt`, or build or run the check environment inside any repository or in `.venv`.
- **DO NOT** write to `tests/candidate_outputs/` or `tests/fixtures/`.
- **DO NOT** touch `docs/handoff/`, an `Eta_Scripts` folder, or Eta-RxnCat's or Eta-TSOpt's repositories (this milestone needs neither).
- **DO NOT** run anything but CPU work, and only through the host lane.

## 7. Risks & Mitigation

| Risk | Mitigation |
|---|---|
| ETKDG hangs or is slow on large or strained molecules (macrocycles, cages), and the adapter has no in-process timeout. | The README states it. The caller bounds the call (a subprocess or a runner). The live tests use molecules of 40 heavy atoms or fewer. A timeout option waits for a real need. |
| RDKit's documented API changes between versions. | `rdkit_version` is recorded. Only the documented API is used, each call cited in the proof. The tested version is named. An API error is caught and reported as the function's code with the exception type. |
| The stereo check rejects a valid embedding, for example when a symmetric centre's canonical SMILES differs. | The check compares canonical isomeric SMILES of the whole molecule with Hs removed, not per-atom tags. The live set includes meso and symmetric cases. Any false `EMBED_FAILED` found is a stop for the lead. |
| A fake-only core suite misses a conversion bug. | The live module is required at slices 03, 04 and 05 with `CHEMKIT_REQUIRE_RDKIT_CHECK=1`; a skip there is a failure (ADR-0020). |
| Q-1 A touches the v0.1.0 core model, whose blast radius is the whole graph. | It is a separate, droppable slice; every constructor call site is listed and decided; `None` is omitted from JSON so stored records stay byte-identical. |
| The check environment covers Linux x86-64 only. | The README says reproducibility and conversion are measured there only; macOS is covered by nothing until v0.9.0's CI matrix. |
| `from_rdkit_mol` refuses implicit-H molecules, which are most molecules a caller has. | The error's `suggested_fix` names the exact remedy (`Chem.AddHs(mol, addCoords=True)`), and the README shows it. Refusing rather than adding Hs keeps atom indices under the caller's control. |

## 8. Success Metrics
- The handoff's three acceptance checks pass:
  - `import eta_chemkit` works with neither backend installed (US1);
  - every adapter function gives `MISSING_OPTIONAL_BACKEND` without RDKit (US2);
  - mocked (core) and installed (live) tests pass (US3 to US7).
- Parts 1 and 2 pass at their v0.5.0 counts: part 1 604 passed, 1 skipped; part 2 999 passed, with 7 skips instead of 6 (the one new skipped module). Only the count and version pins change.
- Part 3 passes in under 30 s and 300 MB through the lane.
- The live module passes with `CHEMKIT_REQUIRE_RDKIT_CHECK=1` and no skip. Its wall time and RSS are recorded.
- The licence gate passes unchanged, and `uv.lock` is byte-identical to `main`'s (Q-2 A).
- No `oin` file exists, and the README and CHANGELOG state the OIN deferral and every limit in 5.4.
