---
id: OPR.0.5.0.3
slice: 03-xtb
mission: release-0.5.0
status: active
stage: wip
verified: "2027-01-01 against scaffold (hyper_scope slice create)"
created: "2027-01-01"
intent: "Build XtbRunner for energy, gradient, opt and hess with the argv pinned per mission R20 and a parser that needs xtb's documented positive success signal per task (R3), from xtb's documentation only, proven with fakes."
depends_on: [OPR.0.5.0.2]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: compiled
node_id: runners
parent: eta_chemkit
hacf_touches: [src/eta_chemkit/runners/xtb_runner.py, src/eta_chemkit/runners/__init__.py, tests/_fake_engines.py, tests/test_runners.py]
hacf_oracle: [[uv, run, pytest, tests/test_runners.py, tests/test_runner_contract.py, "-q"], [uv, run, python, "-I", tools/licence_gate.py]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: The xtb runner

## Intent

Build `XtbRunner` on the contract for `energy`, `gradient`, `opt` and `hess`, with the argv pinned per mission R20, and a parser that reads the documented files and output and needs xtb's documented positive success signal per task (R3). Every marker comes from xtb's documentation only, cited, and is proven with fakes.

## Covers

US3, US5, US8

## 1. The Confidence Mandate

**Score: 9/10.** The argv, the arguments, the location rules and the fail-closed rule are fixed by mission R3, R6, R7, R15 and R20. The point short of 10 is that the markers and file formats come from documentation, not a measured run (Q-3 A). R3 turns any mismatch with a real xtb version into `ENGINE_OUTPUT_UNPARSEABLE`, never a wrong `CONVERGED`. If the documentation gives no positive success signal for a task, that task raises `INVALID_RUNNER_INPUT` and the gap goes to the lead (R3); it is not built on an absence of failure lines.

## Mini-requirements

1. **Licence first.** Read xtb's licence statement (the repository's LICENSE / COPYING.LESSER page or the conda-forge recipe's licence field only): LGPL-3.0, so it is run only as an external binary, and its source is never read. Record package, version, licence and how it was read in the proof. Then read only xtb's documentation (the xtb documentation site's pages on the command line, the output files, optimisation and the Hessian), recording each page's URL and the documented version.
2. **`XtbRunner(*, executable=None, gfn: int = 2, opt_level: str = "normal", **contract)`**: `engine="xtb"`; R6's precedence with `ETA_CHEMKIT_XTB` and `PATH`; R15's `gfn` and `opt_level` checks (the level set pinned from the docs); `settings` keys `gfn` (int), `opt_level` (str), plus the contract's.
3. **Job and argv** (R20): `write_xyz(asset)` to `<scratch>/input.xyz`; `[exe, "input.xyz", "--gfn", str(gfn), "--chrg", str(charge), "--uhf", str(multiplicity - 1), flag]` with `--sp`, `--grad`, `--opt <opt_level>`, `--hess`. The probe is `[exe, "--version"]`; the version is parsed from its documented banner, or `None` with a WARNING.
4. **A per-task table** in the module docstring and the proof: success signal, final-state failure evidence (SCF non-convergence; the optimiser's step limit), files read, units, fields filled. It is built from the cited docs. The energy is the final summary's total energy (hartree). `gradient`: the documented `gradient` file's last block, converted to `max_grad` per R12. `opt`: `xtbopt.xyz` read with `read_xyz` for R19's `output_asset`; for `MAX_STEPS`, the documented last-geometry file if the docs name one, else no `output_asset`. `hess`: the documented `vibspectrum` file, with signed frequencies and R12's threshold band.
5. **Parser** returns the contract's `Outcome`. Failure evidence is read only from the final state (a file that exists only on failure, or the documented terminal message), never from a per-step warning.
6. **Fakes** (`tests/_fake_engines.py` extended): fake xtb scripts that print the banner and write the documented files with values the project chose, one per case. No captured xtb output, and nothing copied from Eta-RxnCat or Eta-TSOpt.
7. **Tests** (`tests/test_runners.py`, new, xtb part): the exact argv per task, with charge and multiplicity mapped (a cation doublet: `--chrg 1 --uhf 1`); each task's `CONVERGED` with the values read; `SCF_FAILED` and `MAX_STEPS` from final-state evidence, and a transient per-step SCF warning in a run that ends with the success signal giving `CONVERGED`; exit 0 with the success signal missing, and exit 0 with a missing file, each `ENGINE_OUTPUT_UNPARSEABLE`; a non-zero exit with no failure evidence is `RUNTIME_ERROR`; `n_imag_freqs` with one mode at −150 cm⁻¹ and six near-zero modes is 1; the handoff's missing-executable and timeout acceptance checks for xtb; R15's `gfn`/`opt_level` raises.

## 3. Implementation Plan (Task List)

- [ ] Licence read, then the docs; write the per-task table with citations into the proof first.
- [ ] Fakes and failing tests; record which fail through the lane.
- [ ] `XtbRunner`: arguments, job, argv and probe (items 2-3).
- [ ] Parser and per-task outcomes (items 4-5).
- [ ] Parts 1-3 and the licence gate through the lane; ledger (`runners`) via `hyper_ledger.py` and `hypergraph_updater.py --from-diff`; proof via `hyper_spec.py proof`.

**Operating notes.** Every test through the host lane. Proof items through `hyper_spec.py proof`. Explicit paths only.

## 4. The Negative Space (Constraints)

- **DO NOT** read xtb's source or copy any real xtb output into a fake or fixture; documentation only, cited.
- **DO NOT** install or run a real xtb.
- **DO NOT** classify `CONVERGED` without the documented success signal, or match a failure line outside the final state.
- **DO NOT** change the contract's behaviour; a needed change is a note to the lead.
- **DO NOT** read Eta-RxnCat or Eta-TSOpt beyond how they call xtb (read-only, attributed), and copy none of their engine captures.

## Proof contract

- [ ] xtb's licence record and the cited documentation pages (URL and version) are in the proof, with the per-task table.
- [ ] The new tests fail first (recorded); then `uv run pytest tests/test_runners.py -q`, parts 1-3 and the licence gate exit 0 through the lane.
- [ ] US8: each task's argv is exact, and its values come from the documented files.
- [ ] US5 and US3: every status the table names is hit by a fake; no fake without the success signal is `CONVERGED`; the missing-executable and timeout checks pass for xtb.

## Source material

- `missions/release-0.5.0/SPEC.md` R3, R6, R7, R12, R15, R19, R20; US3, US5, US8.
- xtb's public documentation (cited in the proof); xtb's licence statement.
- Slice 02's `contract.py` and `tests/_fake_engines.py`.

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- OPR.0.5.0.2 (the contract, the fakes' helper and the records).
