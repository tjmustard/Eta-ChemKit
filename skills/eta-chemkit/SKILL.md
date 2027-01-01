---
name: eta-chemkit
description: Use Eta-ChemKit, a small Python SDK for molecular structures (XYZ files), to validate a geometry before an expensive calculation, align two structures, compare their bonding, scan a dihedral, convert between XYZ and Z-matrix, or run xtb or PySCF through one checked contract. Use it when a task involves atom coordinates, bond graphs or chemistry pre-flight checks. Write one Python script that imports eta_chemkit; do not chain shell calls.
---

# Eta-ChemKit

Deterministic structure tools for computational chemistry agents: a frozen `ChemicalAsset` model, XYZ I/O, geometry
(align, measure, scan, Z-matrix), pre-flight validation, bonding diff, and runners for external engines.

## How to use it

Write **one Python script that imports `eta_chemkit`** and prints the result as JSON. Do not chain `eta-chem` calls in
the shell: each call re-reads the files and loses the objects between steps. The exact names and signatures are in
`API_REFERENCE.md` (generated from the live API; never edit it).

## Import map

- `eta_chemkit`: `read_xyz`, `write_xyz`, `ChemicalAsset`, `preflight`, `diff_topology`, `graph_key`,
  `XtbRunner`, `PyscfRunner`, `CalculationRecord`, `ChemKitError`, `ErrorPayload`, `ERROR_CODES`.
- `eta_chemkit.geom`: `kabsch_align`, `infer_bonds`, `measure_distance`, `measure_angle`, `measure_dihedral`,
  `scan_dihedral`, `scan_bond`, `scan_angle`, `xyz_to_zmatrix`, `zmatrix_to_xyz`, `BOND_RULES`.
- `eta_chemkit.validators`: `preflight`, `diff_topology`, `PROFILES`, `TIERS`.
- `eta_chemkit.runners`, `eta_chemkit.logging`: `XtbRunner`, `PyscfRunner`, `TASKS`; `append_jsonl`, `read_jsonl`.
- `eta_chemkit.adapters`: `from_smiles`, `from_rdkit_mol`, `to_rdkit_mol` (need RDKit).

## Rules

- **Indices are 0-based** everywhere (atoms, bonds, dihedral atoms).
- **Faults raise `ChemKitError`**; its `.payload` is an `ErrorPayload` (`error_code`, `message`, `suggested_fix`).
  Catch it and print `payload.model_dump(mode="json")`. A chemistry problem is not a fault: `preflight` returns a
  `ValidationReport` and `diff_topology` a `TopologyDiffResult`.
- **Engines are external and never auto-installed.** xtb and PySCF must already exist on the machine (pass
  `executable=` or `python=` to the runner). A missing engine gives a `CalculationRecord` with status
  `MISSING_OPTIONAL_BACKEND`, never a silent fall back to another engine.
- **Models are frozen values.** Use `model_dump(mode="json")` to print them.

## Scans

`scan_dihedral(asset, atoms, targets, mode=...)` and `eta-chem scan dihedral --mode double|single` share one meaning
(default `double`): `double`: side A (atoms on i's side) rotates by -Δ/2 and side B by +Δ/2; `single`: only
side B rotates by Δ. This is the SDK's `mode`, not the double-ended Z-matrix builder.

## The command line: `eta-chem`

The same operations exist as `eta-chem validate | diff | align | scan dihedral | zmat convert | run`, for a person at a
terminal. It needs `pip install 'eta-chemkit[cli]'`; without it the command exits 3 with `MISSING_OPTIONAL_BACKEND`.
`run` covers `xtb` `opt` and `pyscf` `energy` only; `mace` and `uma` are refused until v0.8.0, and so is `pyscf`
`opt`. Exit codes for `run`: **exit 1** means the engine ran or could not be started, so read `record.status` and
`record.errors` (this includes an absent xtb or pyscf); **exit 3** with `MISSING_OPTIONAL_BACKEND` means no runner
exists (`mace`, `uma`). Other exits: 0 success, 2 usage error, 3 a `ChemKitError` or input fault, 4 a requested
write failed. Every command takes `--json`.

## Runnable example

Read two XYZ files, check the first, align the second onto it and compare their bonding:

<!-- runnable-example -->
```python
import json
import sys

from eta_chemkit import diff_topology, preflight, read_xyz
from eta_chemkit.geom import kabsch_align

before = read_xyz(sys.argv[1])
after = read_xyz(sys.argv[2])

report = preflight(before)
aligned, alignment = kabsch_align(after, before)
diff = diff_topology(before, aligned)

print(
    json.dumps(
        {
            "preflight": report.model_dump(mode="json"),
            "alignment": alignment.model_dump(mode="json"),
            "diff": diff.model_dump(mode="json"),
        },
        indent=2,
    )
)
```
