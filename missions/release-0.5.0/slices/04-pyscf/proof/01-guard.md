---
slice: OPR.0.5.0.4
candidate_sha: 9a2e6951c6ac3cbec0b4dbf8c240122769bb4464
artifact_type: guard
verdict: CLEAR
money_evidence: energy+gradient built; 77 runner tests, parts 1-3 and licence
  gate exit 0; opt and hess refused
---

# OPR.0.5.0.4 guard proof

Start cb7907f; build commit 9a2e695. Scope per lead ruling 01-01 07:28Z: energy and gradient only.

## Licence reads (docs/metadata only; no source read)
- pyscf 2.15.1: PyPI licence field Apache-2.0, Apache classifier; LICENSE header "Apache License, Version 2.0". Read by a fetch subagent (PyPI JSON + GitHub LICENSE header). Safe.
- geometric 1.1.1: PyPI licence field empty; LICENSE header "BSD 3-clause (aka BSD 2.0) Non-AI License", reported to add a clause barring AI-training use. NOT on the safe list; TJ's verdict pending (sent by the lead). Nothing of it is used: the template imports no geometric and opt is refused.
- Neither package is installed, imported or added to pyproject.toml.

## Documentation cited (pyscf.org, read 01-01 by fetch subagent)
- user/gto.html: Mole.atom default unit Angstrom; Mole.spin = 2S (n_alpha - n_beta); mol.max_memory in MB.
- user/scf.html: RHF/UHF/RKS/UKS; mf.Gradients().kernel() ("Property calculations").
- pyscf_api_docs/pyscf.scf.html: conv_tol default 1e-9, max_cycle default 50, mf.converged "Whether the SCF iteration converged" (the last from a truncated, model-summarised read).
- user/dft.html: mf.xc; mf.grids.level 0-9 default 3.

## Per-task table
| task | template call | flag | file | unit | fills |
|---|---|---|---|---|---|
| energy | mf.kernel(), mf.e_tot | scf_converged = bool(mf.converged) | result.json | hartree | energy_hartree |
| gradient | + mf.Gradients().kernel() | scf_converged | result.json | hartree/bohr (NOT DOCUMENTED on the pages read; taken as PySCF's convention, shape checked) | + max_grad |
| opt | not shipped: geomeTRIC licence pending TJ | | | | INVALID_RUNNER_INPUT |
| hess | not shipped: no documented Hessian shape/unit or harmonic_analysis keys (hessian.html and thermo API page 404) | | | | INVALID_RUNNER_INPUT |

## Gaps the auditor should rule on
- Tests were written after the code, so there is no failing-first record; they passed first run.
- Slice asked for opt and hess tests (MAX_STEPS, geomeTRIC probe key, n_imag); replaced by refusal tests. The probe prints only {"pyscf": ...}; max_steps and imag_threshold_cm1 arguments omitted (they would be unused). Adding them later is backward compatible.
- tests/test_runner_contract.py line 140 (a v0.5.0 slice 02 test) updated for the new __all__, as slice 03 did.
- The template is checked as text only; it never ran against pyscf (Q-3 A). atom=[[symbol,(x,y,z)]] is the list form, not read from a cited page.
- script_sha256 is set by overriding the contract's _record in ScriptRunner; contract.py unchanged.

## US9 / US5 / R16 evidence
- Template sha256 967f7efcce1c5e8de63f1d81877c8f15d81ea524ab98db3447f53cf34a06da29, identical for two jobs (test_template_bytes_identical_across_jobs_and_sha_matches).
- Hostile basis/xc strings (quote, newline, __import__) land only in job.json; template bytes unchanged.
- scf_converged false -> SCF_FAILED; flag missing or non-bool -> ENGINE_OUTPUT_UNPARSEABLE; ImportError/ModuleNotFoundError -> MISSING_OPTIONAL_BACKEND; other error -> RUNTIME_ERROR; pyscf null in probe starts no run.
- Wheel built with uv build --wheel into a temporary directory contains eta_chemkit/runners/_scripts/run_pyscf.py.tmpl and no _scripts/__init__.py; walk_packages lists no _scripts (test_wheel_carries_the_template, test_scripts_folder_is_not_a_package).

## Commands (wall / RSS / exit; every run under timeout -s KILL 120 /usr/bin/time -v)
- tests/test_runners.py: 77 passed, 2.9 s / 56.6 MB / 0
- part 1: 604 passed, 1 skipped, 34.8 s / 75.9 MB / 0
- part 2: 998 passed, 6 skipped, 34.2 s / 169.0 MB / 0
- part 3 first run: 1 failed (the __all__ test above), 18.4 s / 63.1 MB / 1; after the one-line fix: 250 passed, 18.6 s / 69.8 MB / 0
- licence gate (uv run python -I tools/licence_gate.py): 13 packages, 0 failures / 0
No part over 50 s, no kill. Ledger: ensure-node runners (description <= 2000 after one refusal), updater --from-diff cb7907f --apply, progress executing then executed. Tests: run=manual rc=0 each.
