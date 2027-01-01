---
slice: OPR.0.5.0.3
candidate_sha: 680118f2bcd95394d15cb1e842e2afd07b524974
artifact_type: guard
verdict: CLEAR
money_evidence: U1 and L1 fixed; 31 runner tests, parts 1-3 and licence gate exit 0
---

# OPR.0.5.0.3 guard proof, iteration 2

Start of iteration 6c0dff3. Fixes audit FAIL 1/5.
- U1: `_parse` now takes the last line containing `TOTAL ENERGY` and requires that line to parse; an earlier good row is never a fallback. New test: a good row followed by `| TOTAL ENERGY  -9.9x Eh |` gives RUNTIME_ERROR / ENGINE_OUTPUT_UNPARSEABLE, energy None.
- L1: XtbRunner's class docstring documents the per-instance charge and multiplicity, sequential reuse safe, no concurrent use of one instance. Contract unchanged.

Commands (wall / RSS / exit), run=manual rc=0 each:
- tests/test_runners.py: 31 passed, 1.57 s / 56.3 MB / 0
- part 1: 604 passed, 1 skipped, 28.92 s / 76.4 MB / 0
- part 2: 998 passed, 6 skipped, 32.86 s / 169.0 MB / 0
- part 3: 204 passed, 17.01 s / 58.8 MB / 0
- licence gate: 0.07 s / 28.7 MB / 0
No part over 50 s, no kill. Updater --from-diff 6c0dff3, progress executing then executed.
