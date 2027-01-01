---
id: OPR.0.5.0.4
slice: 04-pyscf
mission: release-0.5.0
status: active
stage: wip
verified: "2027-01-01 against scaffold (hyper_scope slice create)"
created: "2027-01-01"
intent: "Build the shared script-runner helper, the fixed non-importable run_pyscf.py.tmpl and PyscfRunner for energy, gradient, opt and hess, run isolated with -I, fed only through job.json, and CONVERGED only on explicit scf_converged and opt_converged flags."
depends_on: [OPR.0.5.0.2]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: runners
parent: eta_chemkit
hacf_touches: [src/eta_chemkit/runners/pyscf_runner.py, src/eta_chemkit/runners/_script_runner.py, src/eta_chemkit/runners/_scripts/run_pyscf.py.tmpl, src/eta_chemkit/runners/__init__.py, pyproject.toml, tests/_fake_engines.py, tests/test_runners.py]
hacf_oracle: [[uv, run, pytest, tests/test_runners.py, tests/test_runner_contract.py, "-q"], [uv, run, python, "-I", tools/licence_gate.py]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: The PySCF runner and the script-runner helper

## Intent

Build the shared script-runner helper, the fixed `run_pyscf.py.tmpl` shipped as non-importable package data (R16), and `PyscfRunner` for `energy`, `gradient`, `opt` (geomeTRIC in the user's environment) and `hess`. It runs isolated with `-I` (R9), passes every caller value only through `job.json`, and needs the explicit `scf_converged` and `opt_converged` flags for `CONVERGED` (R3).

## Covers

US5, US9

## 1. The Confidence Mandate

**Score: 9/10.** Mission R3, R9, R12, R14, R15 and R16 fix the probe, the argv, the job contract, the flags, the units and the pinned numerical settings. The template is ChemKit's own MIT text, written from PySCF's and geomeTRIC's documentation only. The point short of 10 is that the template never runs against a real PySCF in this mission (Q-3 A), so its API calls are the documentation's claim. A wrong call surfaces as a caught exception, `RUNTIME_ERROR`, never a wrong `CONVERGED`.

## Mini-requirements

1. **Licence first.** Read pyscf's and geomeTRIC's licence fields and LICENSE files only (expected Apache-2.0 and BSD-3-Clause; any other answer stops the slice and goes to the lead). Record package, version, licence and how it was read. Then read only their documentation (SCF, DFT, gradients, `geomopt.geometric_solver`, the Hessian and `thermo.harmonic_analysis`), citing each page and version.
2. **Helper** `src/eta_chemkit/runners/_script_runner.py`: a `RunnerContract` subclass base for Python engines. It handles `python=` with R6's environment variable and no `PATH` or `sys.executable` fallback; copies `_scripts/run_<engine>.py.tmpl` into scratch as `run_<engine>.py` with `importlib.resources`, recording `script_sha256`; writes `job.json` (sorted keys, UTF-8); runs `[python, "-I", "run_<engine>.py"]`; reads `result.json`; maps the template's caught-exception record to R3 (`ImportError`/`ModuleNotFoundError` of the engine → `failure="IMPORT"`; the not-converged type the docs name → `MAX_STEPS`; any other → exit 2 → `RUNTIME_ERROR`); and checks each applicable flag. Slice 05 reuses it unchanged.
3. **Template** `src/eta_chemkit/runners/_scripts/run_pyscf.py.tmpl`, with no `__init__.py` in `_scripts/` (R16): it reads only `job.json`; builds the molecule in Å with `charge` and `spin = multiplicity - 1`; uses RHF/RKS for `spin == 0` and UHF/UKS otherwise; sets `conv_tol`, `max_cycle`, `grids.level` (DFT) and `max_memory` from the job; `device` is not applicable. `energy` writes the energy and `scf_converged = bool(mf.converged)`. `gradient` also writes the gradient in hartree/bohr. `opt` runs geomeTRIC through PySCF's documented solver with `max_steps`, and writes `opt_converged`, the final geometry (as `opt.xyz` in scratch) and, when stopped at the step limit, the last geometry. `hess` writes the signed frequencies in cm⁻¹ (imaginary as negative) from the documented harmonic analysis. Every exception is caught into `{"error": {"type", "message"}}` with exit 2. It imports nothing from scratch and prints no environment.
4. **`PyscfRunner(*, python=None, method: str = "HF", basis: str = "def2-svp", xc: str | None = None, max_steps: int = 100, conv_tol: float = 1e-9, max_cycle: int = 100, grid_level: int = 3, max_memory_mb: int = 4000, imag_threshold_cm1: float = 10.0, **contract)`**, with R15's checks (`xc` required for `"DFT"` and forbidden for `"HF"`); every value typed into `settings`.
5. **Probe** (R9): `[python, "-I", "-c", <fixed text>]` printing one JSON line `{"pyscf": ..., "geometric": ...}` from `importlib.util.find_spec` and `importlib.metadata.version`; `opt` with `geometric` null → `MISSING_OPTIONAL_BACKEND` before the engine starts, with the hint naming geomeTRIC.
6. **Fakes**: a fake environment whose "python" is a `/bin/sh` wrapper (R17) that answers the probe and, for the run, writes a canned `result.json` per case. No fake imports pyscf.
7. **Tests** (`tests/test_runners.py`, PySCF part): the template bytes are identical for two different jobs and `script_sha256` matches; hostile basis, xc and `run_id`-adjacent strings (`"`, a newline, `__import__('os')`) reach only `job.json` and the template text is unchanged; the argv is `[python, "-I", "run_pyscf.py"]`; each task's `CONVERGED`; `scf_converged: false` → `SCF_FAILED`; `opt_converged: false` with a last geometry → `MAX_STEPS` with `output_asset` and a diff; a caught `ImportError` → `MISSING_OPTIONAL_BACKEND`; any other caught error → `RUNTIME_ERROR`; exit 0 with a flag missing → `ENGINE_OUTPUT_UNPARSEABLE`; `opt` with no geomeTRIC starts no engine; R15's raises; the wheel built with `uv build` into a temporary directory contains `eta_chemkit/runners/_scripts/run_pyscf.py.tmpl`, and `pkgutil.walk_packages` over `eta_chemkit` does not list `_scripts`.

## 3. Implementation Plan (Task List)

- [x] Licence reads, then the docs; the per-task table (template call, flag, file, unit, field) with citations into the proof first.
- [x] Fakes and failing tests; record which fail through the lane.
- [x] `_script_runner.py` (item 2), then the template (item 3).
- [x] `PyscfRunner` and its probe (items 4-5).
- [x] Parts 1-3 and the licence gate through the lane; the wheel check; ledger via `hyper_ledger.py` and `hypergraph_updater.py --from-diff`; proof via `hyper_spec.py proof`.

**Operating notes.** Every test and the wheel build through the host lane. Proof items through `hyper_spec.py proof`. Explicit paths only.

## 4. The Negative Space (Constraints)

- **DO NOT** read PySCF's or geomeTRIC's source; documentation only, cited.
- **DO NOT** interpolate any caller value into the template, or vary its bytes per job.
- **DO NOT** ship the template as an importable `.py` module, or add `__init__.py` to `_scripts/`.
- **DO NOT** install or import pyscf or geometric anywhere in ChemKit or its tests, or add either to `pyproject.toml`.
- **DO NOT** fall back to `sys.executable` or search `PATH` for the Python.

## Proof contract

- [ ] pyscf's and geomeTRIC's licence records and the cited documentation pages are in the proof, with the per-task table.
- [ ] The new tests fail first (recorded); then `uv run pytest tests/test_runners.py -q`, parts 1-3 and the licence gate exit 0 through the lane.
- [ ] US9: the template is byte-identical across jobs with its sha256 recorded; hostile strings run no code; `scf_converged: false` is `SCF_FAILED`.
- [ ] US5: each status the table names is hit by a fake; no fake without its flags is `CONVERGED`; `opt` without geomeTRIC is `MISSING_OPTIONAL_BACKEND` with no engine started.
- [ ] R16: the wheel carries the template, and it is not an importable module.

## Source material

- `missions/release-0.5.0/SPEC.md` R3, R6, R9, R12, R14, R15, R16, R17, R19; US5, US9.
- PySCF and geomeTRIC public documentation (cited in the proof) and their licence statements.
- Slice 02's `contract.py` and `tests/_fake_engines.py`.

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- OPR.0.5.0.2 (the contract). Slice 05 reuses this slice's `_script_runner.py`; a replan of this slice moves slice 05 with it.
