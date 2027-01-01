---
slice: OPR.0.5.0.3
candidate_sha: be4d7bbe528fb0e49711aeac8cb814d3b6732885
artifact_type: guard
verdict: CLEAR
money_evidence: 30 runner tests + parts 1-3 + licence gate exit 0; opt-only per R3
---

# OPR.0.5.0.3 guard proof: XtbRunner (opt only)

Start 13c9e66.

## Licence record
- xtb (grimme-lab/xtb), release not shown on the page read; LGPL-3.0, read from the repository's COPYING.LESSER page (licence text page only). Run only as an external binary; source never read; no xtb installed or run.
- Documentation read (https://xtb-docs.readthedocs.io/en/latest/, "latest"; news item xtb 6.8.0 dated 2026-11-05, setup.html banner example 6.7.1; the docs name no single version): index, basics, commandline, optimization, hessian, setup, sp, properties, geometry.

## Per-task table (from the docs only)
| task | shipped | success signal | source |
|---|---|---|---|
| opt | yes | `*** GEOMETRY OPTIMIZATION CONVERGED AFTER n ITERATIONS ***`, no NOT_CONVERGED file | basics.html Geometry Optimizations; optimization.html Example 1 |
| energy | no | none documented | commandline.html Runtypes; sp.html (SUMMARY box is a result, not a termination marker; lead ruling) |
| gradient | no | none documented; gradient file layout and units undocumented | commandline.html Runtypes > Gradient |
| hess | no | none documented; `vibspectrum` file undocumented (frequencies only as stdout eigval rows) | hessian.html |
energy/gradient/hess raise INVALID_RUNNER_INPUT with the reason (lead ruling, NOTES.md). opt failure: MAX_STEPS from the documented FAILED line or the NOT_CONVERGED file (optimization.html Convergence problems), no geometry (no last-geometry file documented). SCF_FAILED: no documented SCF-failure text or exit status, never produced. Energy: last `TOTAL ENERGY x Eh` row (optimization.html Example 1). Files: xtbopt.xyz via read_xyz and the contract's order check. Levels: crude sloppy loose normal tight verytight extreme (commandline.html); optimization.html's table says vtight and adds lax: both cited, command-line form pinned.

## Commands (lane; wall / peak RSS / exit)
- Red: `uv run pytest -q tests/test_runners.py` with xtb_runner.py and the export hidden: ImportError at collection; 0.30 s / 65.8 MB / exit 2.
- Green `uv run pytest -q tests/test_runners.py`: 30 passed; 1.43 s / 55.7 MB / exit 0.
- Part 1 (geom_transforms, geom_graph, zmatrix_ring_scan): 604 passed, 1 skipped; 29.76 s / 76.5 MB / exit 0.
- Part 2 (the other 14 pre-v0.5.0 test files + tests/rdkit_check): 998 passed, 6 skipped; 33.55 s / 169.7 MB / exit 0.
- Part 3 (test_records, test_runner_contract, test_runners): 203 passed; 16.98 s / 70.0 MB / exit 0 (after the deviation below; first run: 1 failed).
- `uv run python -I tools/licence_gate.py`: exit 0.
- ledger: ensure-node runners; hypergraph_updater --from-diff --apply; progress executing, executed.
run=manual rc=0 for each (lane by hand, standing grant).

## Deviations for the auditor
1. Scope: opt only, per R3 and the lead's ruling (row sent 07:08Z, agreed 07:09Z). Spec items 4 and 7 for energy, gradient, hess, SCF_FAILED and the -150 cm-1 hess test are not built; the tests instead prove the three raise.
2. tests/test_runner_contract.py line 140 (slice 02's own test) pinned runners.__all__ to two names; updated to include XtbRunner (the slice's hacf_touches names runners/__init__.py). No v0.4.0-or-earlier test changed.
3. `_write_job` stores charge and multiplicity on the runner because the `_argv(path, task)` hook gets no asset; a runner instance is therefore not safe to share across threads.
