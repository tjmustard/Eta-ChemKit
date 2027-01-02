# Roadmap

## Built

- v0.1.0: Core Foundation & Data Schema
- v0.2.0: Rigid Geometry & Conserved-Core Overlay
  - Cordero B. et al., *Dalton Trans.* **2008**, 2832–2838, [doi:10.1039/b801115j](https://doi.org/10.1039/b801115j)
- v0.3.0: Z-Matrix & Ring/Macrocycle Scan Engine
- v0.3.1: Selectable Bond Rule for `infer_bonds`
- v0.4.0: Validation & Three-Tier Topology Diff (the van der Waals clash warning is deferred)
- v0.5.0: Calculation Logging & External Runner Contract (xtb `opt` and PySCF `energy`; MACE and UMA are deferred)
- v0.6.0: Optional Standalone Adapters (the RDKit adapter and `formal_charges`; OIN-SMILES is deferred, on hold)
- v0.7.0: Deterministic CLI & Agent CodeMode Skill (`eta-chem` behind the `[cli]` extra; `run` covers xtb `opt` and PySCF `energy`; macOS unverified)
- v0.7.1: Point release: `bool` in `settings` keeps its type on the Pydantic floor (the v0.7.0 known issue, fixed)

## Planned

- v0.8.0: Runner update (PySCF `opt` through geomeTRIC, MACE and UMA through ASE, the van der Waals clash check with Alvarez 2013 radii)
- v0.9.0: Verification Harness & Ecosystem Integration Plan
- v0.9.1: Eta-RxnCat Audit & Migration
- v0.9.2: Eta-TSOpt Audit & Migration
- v1.0.0: Production Release

Rebuild the banner at each major version.
