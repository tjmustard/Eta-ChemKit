---
slice: OPR.0.3.0.5
candidate_sha: d817bb6ea3fbdeb71dcdd9cd35531113d4e700c8
artifact_type: guard
verdict: CLEAR
money_evidence: targeted 406 passed/1 skipped, full 1180 passed/2 skipped,
  licence gate exit 0, wheel and lazy-import checks pass
---

# Build proof, OPR.0.3.0.5 (builder; the audit keeps its own run)

Start 0e0d8ee87461391a923af2ff6d7ef1bb79123498, branch feature/v0.3.0-zmatrix-ring-scan. Every run below went through the host lane (hacf-host.py job run).

## Tests
- chemkit-05-targeted: `uv run pytest -q tests/test_scan_fixtures.py tests/test_core_asset.py -x` -> 406 passed, 1 skipped (the promoted-file test, "awaiting TJ's promotion (Q-1 B)"), exit 0.
- chemkit-05-full: `uv run pytest -q` -> 1180 passed, 2 skipped, exit 0.

## Generator real run (job chemkit-05-gen, `uv run python -I tools/build_scan_fixtures.py --out tests/candidate_outputs/OPR.0.3.0.5 --tsopt-repo <given in the shell>`), stdout, exit 0
```
builders: wrote 19 files
tsopt: kept diels_alder_c6_ts
tsopt: kept pd_oa_arcl_scan_f0
tsopt: dropped pyscf_sn2_ts: SOURCES.yml verdict is none, not own
tsopt: kept sn2_cl_ch3cl_ts
tsopt: 3 kept, 1 dropped
```
- `git check-ignore tests/candidate_outputs/OPR.0.3.0.5/MANIFEST.json` -> exit 0. The output folder was not opened or listed.
- protected_bonds is null for all kept candidates: naming bonds needs a sibling record outside the four-path allow-list, which was not read.

## Release gates (job chemkit-05-gates, exit 0)
- `uv run python -I tools/licence_gate.py` -> exit 0, 13 packages, 0 failures.
- `git diff 741d750 -- pyproject.toml` -> empty (dependencies unchanged); `git diff --stat 741d750 -- uv.lock` -> empty.
- `uv build` exit 0; wheel (21 files) holds eta_chemkit/geom/zmatrix.py, _graph.py, ring_scan.py; no tools/ or tests/.
- `python -I -c "import sys, eta_chemkit; assert not any(m.startswith('eta_chemkit.geom') ...)"` -> exit 0.
- Timings (informational): cyclooctadecane 36-frame dihedral scan 0.007 s; ring_polygon(200) 3-frame dihedral scan 0.007 s.
- `__version__ == "0.3.0"`; CHANGELOG.md has [0.3.0] with the Changed entry for C-3.

## Licence record
- Eta-TSOpt at 56a8b81: MIT, read by `git -C <repo> show 56a8b81:LICENSE` (re-read this round).
- Eta-TSOpt SOURCES.yml verdict `own` for each kept candidate (glob research/cores/** and research/priors/**); pyscf_sn2_ts has no covering entry and was dropped.
- No new package.
