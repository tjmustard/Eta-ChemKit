---
id: OPR.0.5.0.5
slice: 05-mace-uma
mission: release-0.5.0
status: closed-deferred
stage: wip
verified: "2027-01-01 against scaffold (hyper_scope slice create)"
created: "2027-01-01"
intent: "After TJ's Q-1 answer is relayed by the lead, build MaceRunner and UmaRunner on slice 04's helper with a local model file and no download (R5), CPU and offline switches forced, eV and force units converted (R12), energy and gradient, plus opt through ASE's BFGS only under Q-1 A."
depends_on: [OPR.0.5.0.4]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: compiled
node_id: runners
parent: eta_chemkit
hacf_touches: [src/eta_chemkit/runners/mace_runner.py, src/eta_chemkit/runners/uma_runner.py, src/eta_chemkit/runners/_scripts/run_mace.py.tmpl, src/eta_chemkit/runners/_scripts/run_uma.py.tmpl, src/eta_chemkit/runners/__init__.py, tests/_fake_engines.py, tests/test_runners.py]
hacf_oracle: [[uv, run, pytest, tests/test_runners.py, tests/test_runner_contract.py, "-q"], [uv, run, python, "-I", tools/licence_gate.py]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
closed-on: 2027-01-01
---

# MiniPRD: MACE and UMA runners (droppable, waits on Q-1)

## Intent

After TJ's Q-1 answer reaches the builder through the lead, build `MaceRunner` and `UmaRunner` on slice 04's script-runner helper. They take a caller-given local model file and no download (R5), force CPU and set the offline switches in the child, convert eV and −force in eV/Å to hartree and hartree/bohr (R12), and support `energy` and `gradient`, plus `opt` through ASE's `BFGS` only under Q-1 A.

## Covers

US10

## 1. The Confidence Mandate

**Score: 9/10.** Mission R3, R5, R12, R15, R16, R24 and D-11 fix the arguments, the offline rule, the units and the representability limits. Q-1 A and B differ only in whether `opt` is in `_supported_tasks`, so one spec serves both. The point short of 10 is documentation-only API calls (Q-3 A), made safe by R3. **Start gate:** this slice does not start until the lead relays TJ's Q-1 answer. Under C the lead drops it, and nothing depends on it.

## Mini-requirements

1. **Q-1 switch.** Under A, the tasks are `("energy", "gradient", "opt")`. Under B, they are `("energy", "gradient")`, `opt` raises `INVALID_RUNNER_INPUT` (D-11), and the `opt` items below are struck in the proof with the lead's relay quoted. `hess` raises `INVALID_RUNNER_INPUT` in both.
2. **Licence first.** Read the licence fields and LICENSE files of mace-torch, fairchem-core and ASE only, and record them. ASE is never installed, imported or depended on by ChemKit; the templates name it at run time in the user's environment only, as Q-1 permits. Record separately that model checkpoints carry their own licences, which ChemKit neither ships nor endorses (R24). Then read only the documentation: MACE's and fairchem's calculator and local-file loading pages, UMA's `omol` task and its charge and spin mapping, the offline switches, and ASE's `Atoms`, calculator and `BFGS` pages (A only), citing each page and version.
3. **`MaceRunner(*, python=None, model, max_steps: int = 200, fmax_ev_per_angstrom: float = 0.05, **contract)`** and **`UmaRunner(*, python=None, model, task_name: str = "omol", max_steps: int = 200, fmax_ev_per_angstrom: float = 0.05, **contract)`**: `model` is required and must be an existing regular file (R5), else `INVALID_RUNNER_INPUT`; `settings["model"]` is its basename and `settings["model_sha256"]` its sha256; R6 with `ETA_CHEMKIT_MACE_PYTHON` / `ETA_CHEMKIT_UMA_PYTHON`. MACE raises for `charge != 0` or `multiplicity != 1` (D-11). UMA maps charge and spin into `atoms.info` exactly as fairchem documents, pinned and cited.
4. **Child environment** (R5, R8 hook): `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, plus each engine's documented offline switch; `CUDA_VISIBLE_DEVICES=""`; the templates pass `device="cpu"`.
5. **Templates** `run_mace.py.tmpl` and `run_uma.py.tmpl` (R16, fixed bytes, job only through `job.json`): they load the model from the absolute path in the job with the documented local loader, compute energy (eV) and forces (eV/Å), and for `opt` (A) run `BFGS(fmax, steps=max_steps)` and write `opt_converged`, the final or last geometry. Energy-only engines have no SCF, so `scf_converged` is not applicable; the success signal is a completed `result.json` with the required values (R3), and the caught-exception table is slice 04's. Conversion happens in the runner (R12, `_units.py`), not in the template.
6. **Probes** (R9 form): `find_spec` and `metadata.version` for `mace` (MACE) or `fairchem.core` (UMA), plus `ase` when `opt` is supported.
7. **Tests** (`tests/test_runners.py`, MACE/UMA part, fakes per R17; no real model name anywhere): a missing model file raises; the model's basename and sha256 in `settings`; the offline variables and `CUDA_VISIBLE_DEVICES` seen by the fake (it writes what it sees of those names only); eV → hartree and −force → gradient conversions checked against `_units.py`; MACE's charge/multiplicity raise; UMA's documented mapping for a doublet; `energy`/`gradient` `CONVERGED`; a result missing forces → `ENGINE_OUTPUT_UNPARSEABLE`; `opt` `CONVERGED` and `MAX_STEPS` (A) or the `opt` raise (B); the handoff's missing-executable and timeout checks for both engines.

## 3. Implementation Plan (Task List)

- [ ] Confirm the lead's Q-1 relay (A or B) and quote it in the proof.
- [ ] Licence reads, then the docs; the per-task table with citations into the proof.
- [ ] Fakes and failing tests; record which fail through the lane.
- [ ] Templates and runners (items 3-6).
- [ ] Parts 1-3 and the licence gate through the lane; ledger via `hyper_ledger.py` and `hypergraph_updater.py --from-diff`; proof via `hyper_spec.py proof`.

**Operating notes.** Every test through the host lane. Proof items through `hyper_spec.py proof`. Explicit paths only.

## 4. The Negative Space (Constraints)

- **DO NOT** start before the lead relays TJ's Q-1 answer.
- **DO NOT** install, import or depend on ASE, mace-torch or fairchem in ChemKit or its tests; read none of their source, model code or weights.
- **DO NOT** accept a model name that is not an existing local file, give `model` a default, or let the child download anything.
- **DO NOT** pass any `device` but `"cpu"`.
- **DO NOT** change `_script_runner.py`'s behaviour for PySCF; a needed change is a note to the lead.
- **DO NOT** put a real model name, a model file or a home path in a test or fixture.

## Proof contract

- [ ] The lead's Q-1 relay is quoted; the licence records (package and model kept apart) and the cited documentation pages are in the proof.
- [ ] The new tests fail first (recorded); then `uv run pytest tests/test_runners.py -q`, parts 1-3 and the licence gate exit 0 through the lane.
- [ ] US10: CPU forced, the model a local file with its sha256, the offline switches set, eV and −force converted with `_units.py`'s constants.
- [ ] The handoff's missing-executable and timeout checks pass for MACE and UMA; each status the table names is hit by a fake.

## Source material

- `missions/release-0.5.0/SPEC.md` R3, R5, R6, R8, R12, R15, R16, R24; D-9, D-11; US10; §2 (Q-1).
- MACE, fairchem (UMA) and ASE public documentation (cited) and licence statements.
- Slice 04's `_script_runner.py`.

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- OPR.0.5.0.4 (`_script_runner.py`). No slice depends on this one.
