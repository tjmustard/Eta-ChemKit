# Eta-ChemKit Master Handoff Specification

## 1. Executive Summary & Mission
Eta-ChemKit (`eta_chemkit`) is a 100% user-owned, permissively licensed (`MIT`), stateless Python foundation library, deterministic CLI (`eta-chem`), and CodeMode execution layer for computational chemistry, cheminformatics, and quantum chemistry job orchestration across the Eta ecosystem.

Mission:
- Eliminate duplicate chemical structure storage, 3D coordinate manipulation (including ring and macrocycle internal-coordinate scans), molecular mapping/overlay, pre/post-optimization validation, calculation logging, and external-engine runner scaffolding across `Eta-RxnCat`, `Eta-TSOpt`, `Eta-OTSLib`, and future Eta repositories.
- Expose three equivalent interfaces over a single core engine:
  1. Python SDK (`eta_chemkit`) for direct agent CodeMode execution and import by downstream Eta packages.
  2. Deterministic CLI (`eta-chem`) emitting structured JSON (`--json`) or human-readable tables, with lazy backend imports for low startup latency.
  3. Lightweight Agent Skill Manifest (`SKILL.md` + compact API reference) for `eta-skills`, enabling agents to compose multi-step workflows inside single Python scripts without MCP server overhead.

## 2. Hard Engineering, Licensing, and Clean-Room Constraints
1. **100% User-Owned Clean-Room Code:** Do NOT copy, port, or derive any code from `Eta_Scripts` due to partial Oregon State University ownership. `Eta_Scripts` is strictly excluded.
2. **Strictly Permissive Licenses:** `eta_chemkit` core and required dependencies must use MIT, Apache-2.0, or BSD-2/3-Clause licenses only. Zero copyleft dependencies (`ASE`, `GPL`, `AGPL`, `LGPL`) are permitted in the package or dependency tree.
3. **External-Runner-Only Engine Boundary:** Never bundle source code, model code, or model weights for `PySCF`, `xTB`, `MACE`, or `UMA` inside `eta_chemkit`. Every external engine is invoked exclusively through runner scripts targeting externally installed executables or Python environments.
4. **No MCP Server or Background Daemon:** All operations execute natively inside local Python environments (`uv` or `micromamba`) on Linux and macOS.
5. **No Silent Optimizer Fallback:** When an external engine (`xTB`, `MACE`, `UMA`, `PySCF`) is absent or fails, return a structured error code (`MISSING_OPTIONAL_BACKEND`, `SCF_FAILED`, `TIMEOUT`, etc.) rather than silently substituting another backend.
6. **Extraction & Audit Order:** (1) `Eta-RxnCat`, (2) `Eta-TSOpt`, (3) `OIN-SMILES` (kept as a separate standalone R&D repo, integrated via optional lazy adapter `[oin]`).

## 3. Repository Directory Tree

    eta-chemkit/
    ├── LICENSE                          # MIT License
    ├── pyproject.toml                   # Lightweight core deps + optional [oin], [rdkit], [cli] extras
    ├── README.md
    ├── docs/
    │   └── handoff/                     # HACF handoff specifications (this suite)
    ├── skills/
    │   └── eta-chemkit/
    │       ├── SKILL.md                 # CodeMode skill manifest for eta-skills
    │       └── API_REFERENCE.md         # Compact deterministic SDK/CLI reference
    ├── src/
    │   └── eta_chemkit/
    │       ├── __init__.py              # Public SDK exports (lazy heavy imports)
    │       ├── core/
    │       │   ├── __init__.py
    │       │   ├── asset.py             # Immutable Pydantic ChemicalAsset & SystemState
    │       │   ├── elements.py          # Atomic numbers, symbols, masses, covalent/vdW radii
    │       │   ├── permutations.py      # Reversible AtomMap & IndexPermutation tracking
    │       │   ├── io_xyz.py            # Deterministic XYZ and multi-frame XYZ reader/writer
    │       │   └── errors.py            # Structured ChemKitError taxonomy
    │       ├── geom/
    │       │   ├── __init__.py
    │       │   ├── transforms.py        # Translation, centroiding, quaternion/Rodrigues rotation
    │       │   ├── alignment.py         # Kabsch/SVD alignment & conserved-core RMSD
    │       │   ├── zmatrix.py           # Clean-room XYZ <-> Z-matrix round-trip converter
    │       │   ├── ring_scan.py         # Cut-bond selector, renumbering, double-ended Z-matrix scans
    │       │   └── mapping.py           # Substructure & conserved-core atom mapping/overlay
    │       ├── validators/
    │       │   ├── __init__.py
    │       │   ├── preflight.py         # Tier 1 physical invariants + Tier 2 profile heuristics
    │       │   └── topology_diff.py     # Three-tier diff (IDENTICAL_INDEXED / EQUIVALENT_RELABELED / CHEMICALLY_CHANGED)
    │       ├── logging/
    │       │   ├── __init__.py
    │       │   └── records.py           # CalculationRecord JSON schema & JSONL writer
    │       ├── runners/
    │       │   ├── __init__.py
    │       │   ├── contract.py          # RunnerContract, scratch lifecycle, timeout & exit codes
    │       │   ├── xtb_runner.py        # External xTB subprocess runner
    │       │   ├── mace_runner.py       # External MACE subprocess runner
    │       │   ├── uma_runner.py        # External UMA/fairchem subprocess runner
    │       │   └── pyscf_runner.py      # External PySCF script builder & subprocess runner
    │       ├── adapters/
    │       │   ├── __init__.py
    │       │   ├── oin_adapter.py       # Lazy optional bridge to standalone OIN-SMILES
    │       │   └── rdkit_adapter.py     # Lazy optional RDKit interop bridge
    │       └── cli/
    │           ├── __init__.py
    │           └── main.py              # Typer CLI (`eta-chem`) with --json output
    └── tests/
        ├── fixtures/                    # Organic, cyclic, macrocycle, organometallic, TS XYZs
        ├── test_core_asset.py
        ├── test_geom_transforms.py
        ├── test_zmatrix_ring_scan.py
        ├── test_preflight_validator.py
        ├── test_topology_diff.py
        ├── test_runners.py
        ├── test_adapters.py
        └── test_cli.py

## 4. Version Roadmap

| Version | Milestone Focus | Primary Deliverable | Spec File |
| :--- | :--- | :--- | :--- |
| `v0.1.0` | Core Foundation & Data Schema | `ChemicalAsset`, `IndexPermutation`, XYZ I/O, `ChemKitError` taxonomy | `v0.1.0.md` |
| `v0.2.0` | Rigid Geometry & Conserved-Core Overlay | Quaternion/Rodrigues rotations, Kabsch/SVD alignment, conserved-core mapping | `v0.2.0.md` |
| `v0.3.0` | Z-Matrix & Ring/Macrocycle Scan Engine | XYZ <-> Z-matrix round-trip, `i,j,k,l -> 1,2,3,4` renumbering, double-ended Z-matrix, ring-closure diagnostics | `v0.3.0.md` |
| `v0.4.0` | Validation & Three-Tier Topology Diff | Pre-flight physical/profile validator + H-swap-aware post-opt topology diff | `v0.4.0.md` |
| `v0.5.0` | Calculation Logging & External Runner Contract | `CalculationRecord`, `RunnerContract`, external `xTB`, `MACE`, `UMA`, `PySCF` runners | `v0.5.0.md` |
| `v0.6.0` | Optional Standalone Adapters | Lazy `OIN-SMILES` and `RDKit` bridges with zero hard coupling | `v0.6.0.md` |
| `v0.7.0` | Deterministic CLI & Agent CodeMode Skill | `eta-chem --json` CLI, lazy imports, `SKILL.md`, `API_REFERENCE.md` | `v0.7.0.md` |
| `v0.9.0` | Verification Harness & Ecosystem Integration Plan | Automated regression suite, license audit, cross-platform CI matrix | `v0.9.0.md` |
| `v0.9.1` | `Eta-RxnCat` Audit & Migration | Deduplication map and migration of `Eta-RxnCat` to `eta_chemkit` | `v0.9.1.md` |
| `v0.9.2` | `Eta-TSOpt` Audit & Migration | Deduplication map and migration of `Eta-TSOpt` to `eta_chemkit` | `v0.9.2.md` |
| `v1.0.0` | Production Release | Frozen v1 API/JSON schemas, verified downstream integration, MIT release | `v1.0.0.md` |

## 5. Living Master Plan Template
Maintain `Eta-ChemKit_Living_Master_Plan.md` using these exact top-level headings in order:
1. Project Objectives
2. Current Hypotheses & Architecture
3. Actionable Steps
4. Known Constraints & Open Questions
5. The Graveyard
6. Custom Commands
7. Change Log
