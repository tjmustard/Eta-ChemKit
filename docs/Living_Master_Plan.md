# Eta-ChemKit Living Master Plan

## Project Objectives
- Build `Eta-ChemKit` (`eta_chemkit`), a 100% user-owned, shared, deterministic foundation library, CLI (`eta-chem`), and CodeMode execution layer for computational chemistry, cheminformatics, and quantum chemistry job orchestration across the Eta ecosystem.
- Eliminate duplicate chemical structure storage, 3D coordinate manipulation (including ring/macrocycle internal-coordinate scans), molecular mapping/overlay, pre/post-optimization validation, calculation logging, and external-engine runner scaffolding across Eta repositories (`Eta-RxnCat`, `Eta-TSOpt`, and future projects).
- Serve as the single source of truth that downstream Eta repos depend on and request new shared primitives from, rather than reimplementing ad-hoc geometry or validation code locally.
- Keep heavy standalone research repositories like `OIN-SMILES` separate for independent R&D, exposing them through optional lazy-loaded adapters in `eta_chemkit` without forcing their heavy backends onto downstream consumers.

## Current Hypotheses & Architecture
- **Stateless Three-Interface Architecture:** Expose three equivalent interfaces over a shared core engine:
  1. Python SDK (`eta_chemkit`) for direct agent CodeMode script execution and import by other Eta repos.
  2. Deterministic CLI (`eta-chem`) emitting structured JSON (`--json`) or human-readable tables, with lazy backend imports for low startup latency.
  3. Agent Skill Manifest (`SKILL.md` + `API_REFERENCE.md`) for `eta-skills`, enabling agents to compose multi-step workflows in single Python scripts rather than chatty tool-call loops.
- **Core + Optional Adapters Hub Topology (Decided):** `eta_chemkit` core holds canonical `ChemicalAsset` / `SystemState` models, reversible atom-index permutation tracking, 3D rigid transforms, internal-coordinate ring/macrocycle scan builders, molecular mapping/overlay, pre-flight and post-opt topology validation, standardized calculation logging, and external runner harnesses.
- **External-Runner-Only Engine Boundary (Decided):** Never integrate code, model code, or weights for `PySCF`, `xTB`, `MACE`, or `UMA` into `eta_chemkit`. Every external engine is invoked exclusively through runner scripts calling externally installed binaries/environments.
- **In-Ring Scan Strategy (Decided):** Support bond stretch/contract, angle expand/contract, and dihedral scans inside rings and macrocycles via temporary ring break + rebond metadata tracking, reversible atom renumbering (`i,j,k,l -> 1,2,3,4` and back), and double-ended/bidirectional Z-matrix construction rooted at the target internal coordinate, emitting explicit ring-closure strain/distance diagnostics.
- **Three-Tier Post-Optimization Topology Diff (Decided):** Distinguish `IDENTICAL_INDEXED`, `EQUIVALENT_RELABELED` (e.g., harmless equivalent hydrogen swaps on methyl/cyclopentane groups, returning the `old_idx -> new_idx` permutation map as info/warning), and `CHEMICALLY_CHANGED` (broken/formed bonds, rearrangements, stereochemical inversion).
- **Standardized `RunnerContract` & `CalculationRecord` (Decided):** All external engine runners share one Pydantic input/output envelope (scratch dir lifecycle, timeout, exit-code classification, provenance capture, energy/convergence/mode logging) and fail loudly with `MISSING_OPTIONAL_BACKEND` rather than silently falling back.

## Actionable Steps
- [x] `v0.1.0`: Scaffold repository, `pyproject.toml`, `ChemicalAsset`, `IndexPermutation`, XYZ I/O, and `ChemKitError` taxonomy. (Audited PASS; `SystemState` deferred, see Known Constraints.)
- [x] `v0.2.0`: Implement rigid transforms, Kabsch/SVD alignment, and conserved-core molecular mapping/overlay. (Built, five slices audited PASS, mission `release-0.2.0`; unreleased, not pushed. Also adds bond inference and Cordero 2008 covalent radii.)
- [x] `v0.3.0`: Implement XYZ <-> Z-matrix round-tripping, reversible renumbering, and double-ended Z-matrix ring/macrocycle scan engine. (Built, five slices audited PASS, mission `release-0.3.0`, one replan (STORY-0001); unreleased, not pushed. Scan fixture candidates from Eta-TSOpt (commit `56a8b81`) await TJ's promotion.)
- [x] `v0.4.0`: Implement two-tier pre-flight validator and three-tier post-optimization topology diff. (Built, slices 01-07 and 09 audited PASS, mission `release-0.4.0`; slice 07 (stereo inversion) is in, slice 08 (van der Waals clash warning) is out and deferred until TJ approves a radius source; unreleased, not pushed.)
- [x] `v0.5.0`: Implement `CalculationRecord` logging, `RunnerContract`, and external runners for `xTB`, `MACE`, `UMA`, and `PySCF`. (Built, slices 01-04 audited PASS, slice 06 the release, mission `release-0.5.0`; unreleased, not pushed. Shipped: `CalculationRecord` and the strict JSONL log, `RunnerContract`, `XtbRunner` (`opt` only) and `PyscfRunner` (`energy` only). **Unmet:** MACE and UMA (slice 05 ruled out, deferred pending TJ's ASE decision, Q-1) and the other xtb and PySCF tasks, which have no documented success signal or unit; geomeTRIC's licence awaits TJ.)
- [ ] `v0.6.0`: Implement optional lazy adapters for `OIN-SMILES` and `RDKit`.
- [ ] `v0.7.0`: Implement `eta-chem` CLI (`--json`) and `eta-skills` CodeMode manifest.
- [ ] `v0.9.0`: Run full verification harness, license audit, and Linux/macOS CI matrix.
- [ ] `v0.9.1`: Audit and migrate `Eta-RxnCat` to import shared primitives from `eta_chemkit`.
- [ ] `v0.9.2`: Audit and migrate `Eta-TSOpt` to import shared primitives from `eta_chemkit`.
- [ ] `v1.0.0`: Tag production release with frozen SDK/CLI/JSON contracts.

## Known Constraints & Open Questions
- **IP & Ownership Constraint (Hard):** `eta_chemkit` must be 100% user-owned. Do not build from or copy code out of `Eta_Scripts` due to partial Oregon State University ownership.
- **License Constraint (Hard):** Strictly permissive open-source licenses (MIT, Apache-2.0, BSD-2/3-Clause). Zero copyleft dependencies in `eta_chemkit` (explicitly excluding ASE or GPL/LGPL libraries).
- **External Engine Constraint (Hard):** Do not bundle code, models, or weights for `xTB`, `MACE`, `UMA`, or `PySCF`. All are called exclusively via runner scripts targeting externally installed environments.
- **Runtime Constraint (Hard):** No MCP server runtime or background daemon. Must execute natively in local Python environments (`uv`/`micromamba`) on Linux and macOS.
- **Extraction Order (Decided):** (1) `Eta-RxnCat`, (2) `Eta-TSOpt`, (3) `OIN-SMILES`.
- **Open Question 1:** Final exact CLI flag naming conventions across `Eta-RxnCat` and `Eta-TSOpt` during `v0.9.1` and `v0.9.2` audits.
- **Decided in v0.5.0 (runner contract):** fail closed: `CONVERGED` only on an engine's documented positive success signal per task, and a task without one is refused (`INVALID_RUNNER_INPUT`), never guessed; the engine runs under `Popen` in its own process group, killed on every exit path, with scratch removed only after (not the handoff's `subprocess.run`); a pre-flight gate with a `PREFLIGHT_FAILED` status that starts no process; engine location by argument, then environment variable, then `PATH` (xtb only), never `sys.executable`; ChemKit downloads nothing and uses the CPU only; records are local logs under schema `ck-record/1` with a strict reader; the runners are "documented, not measured" (Q-3 A).
- **Open items (v0.5.0), all TJ's:** **Q-1**, ASE in the user's MACE/UMA environment (A: `energy`, `gradient`, `opt`; B: `energy` and `gradient` only; C: drop), which decides slice 05 and becomes a v0.5.1 mission; **geomeTRIC's licence** (a BSD-3 variant with a non-AI clause), which gates PySCF `opt`; **Q-3 B**, a throwaway real-engine check, which would verify the parsers and could restore xtb `energy`, `gradient` and `hess` and PySCF `gradient` and `hess`, and settles the 16 kB tail limit; **RT-05's override** (local model file, offline); the **ruff letter**; and **v0.4.0 Q-1**, the van der Waals radius source.
- **Deferred: `SystemState` (decided 2026-12-28):** Not in `v0.1.0`. No milestone up to `v0.5.0` defines its fields, so it waits for the first milestone that needs it. It stays named in the Core hub topology above.
- **Open Question 2 (OPEN-2, for `v0.2.0`): answered in part.** TJ chose Route A (answer "ChemKit: A", 2026-12-30): the Cordero 2008 covalent radii, Z 1-96, are typed in as the project's own data, each row cited to Table 2 (*Dalton Trans.* 2008, doi 10.1039/b801115j), "facts, with citation", registered in `SOURCES.yml`. Still open: element masses and van der Waals radii.

## The Graveyard
- **Monolithic Wrapper Architecture (Discarded 2026-12-27):** Initial concept framed `eta_chemkit` purely as an outer wrapper pulling `OIN-SMILES`, `Eta_Scripts`, and `Eta-RxnCat` together. Discarded because it leaves duplicate geometry/structure code scattered across Eta repos and creates tight coupling to heavy R&D dependencies. Replaced with the shared foundation core + external-runner hub topology.
- **`Eta_Scripts` as Extraction Baseline / Upstream Source (Discarded 2026-12-27):** Excluded completely because `Eta_Scripts` has partial Oregon State University ownership and `eta_chemkit` must be 100% user-owned clean-room code.

## Custom Commands
- *No custom commands defined yet.*

## Change Log
- **2026-11-25:** Initialized Living Master Plan for `Eta-ChemKit`, scoped v1 objectives, added architectural critique, and recorded initial open questions.
- **2026-12-27 (v2):** Pivoted architecture to a shared core foundation library + optional extras hub topology; locked v1 engines (`PySCF`, `xTB`, `MACE`/`UMA`); logged circular-dependency and `xTB` LGPL subprocess guardrails.
- **2026-12-27 (v3):** Locked external-runner-only boundary; excluded `Eta_Scripts` due to partial OSU ownership; set extraction order to (1) `Eta-RxnCat`, (2) `Eta-TSOpt`, (3) `OIN-SMILES`.
- **2026-12-27 (v4):** Expanded core scope to include ring/macrocycle internal-coordinate scans, molecular mapping/overlay, three-tier post-opt topology diffing (handling equivalent H-swaps), and standardized calculation logging.
- **2026-12-27 (v5):** Packaged complete HACF handoff suite (`v0.1.0` through `v1.0.0` plus `v0.9.x` migration milestones).
- **2026-12-28 (working copy):** `v0.1.0` closed (mission `release-0.1.0`, five slices audited PASS). `SystemState` deferred. The numpy floor is `>=2.4.1`, not the `>=1.26` planned in the mission SPEC: earlier numpy releases declare only an ambiguous licence classifier.
- **2026-12-30 (working copy):** `v0.2.0` built and audited (mission `release-0.2.0`, five slices PASS; `eta_chemkit.geom`, covalent radii, bond inference). OPEN-2 answered in part: covalent radii are TJ's Route A (own data, cited). Masses and vdW radii remain open. Nothing pushed; no version tagged.
- **2026-12-31 (working copy):** `v0.3.0` built and audited (mission `release-0.3.0`, five slices PASS; Z-matrix round trip, ring-scan builders and scans, fewest-cut selector, six error codes). One replan (STORY-0001). Known limitation: the fewest-cut search is slow on very large single ring blocks. Nothing pushed; no version tagged.
- **2027-01-01 (working copy):** `v0.3.1` built and audited (mission `release-0.3.1`): `infer_bonds` gains the selectable bond rules `cordero_scaled` (default), `pyykko_scaled` (Eta-TSOpt) and `rdkit_connectivity` (Eta-RxnCat, proven live against RDKit in a test-only check environment). The selectable bond rule shipped; the handoff suite has no v0.3.x entry. Nothing pushed; no version tagged.
- **2027-01-01 (working copy):** `v0.4.0` built (mission `release-0.4.0`): `eta_chemkit.validators` with `preflight`, `diff_topology` (three tiers, stereo inversion) and `graph_key`, 19 new error codes, lazy top-level exports. Slice 08 (van der Waals clash) deferred: the handoff's van der Waals clause is unmet until TJ approves a source. T-1 (methyl reading) and T-2 (heavy atoms never move at equal element order) are TJ's to confirm. Nothing pushed; no version tagged.
- **2027-01-01 (working copy):** `v0.5.0` built (mission `release-0.5.0`): `eta_chemkit.logging` (`CalculationRecord`, JSONL) and `eta_chemkit.runners` (`RunnerContract`, `XtbRunner` `opt`, `PyscfRunner` `energy`), five new error codes (52), lazy top-level exports, and a v0.4.0 fix (`FrozenMap` int keys from JSON). MACE and UMA are deferred, and no engine has been run. Nothing pushed; no version tagged.
