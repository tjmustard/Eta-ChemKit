---
slice: OPR.0.5.0.4
candidate_sha: bbaac69d600a4fbe16301512860e8cc81d8729d0
artifact_type: guard
verdict: CLEAR
money_evidence: gradient withheld, energy only; 76 runner tests, parts 1-3 and
  licence gate exit 0
---

# OPR.0.5.0.4 guard proof, iteration 2

Start of iteration 52edc64; build commit bbaac69d600a4fbe16301512860e8cc81d8729d0. Fixes audit FAIL 1/5 (U1): gradient is withheld like hess.
- PyscfRunner runs energy only; gradient, hess, opt raise INVALID_RUNNER_INPUT with a documentation (gradient, hess) or licence (opt) message. The gradient tests became refusal tests; the missing-shape test and the max_grad test are gone with the task.
- Template gradient branch removed; a test asserts the template text holds no "gradient" and no "geometric". New script_sha256: 81af9c2cb459dacf19f09a9744854ba990c5635da73b871e9237f8e6c3695d58 (was in proof 01).
- Module docstring: per-task table now energy ships; gradient, hess, opt refuse, each with its reason; the "Documentation gap" paragraph and its "documented, not measured" record claim are dropped. Template comment now cites gto.html's nested-list Mole.atom form and the unit attribute, not a default.
- Ledger runners description updated; updater --from-diff 52edc64; progress executing then executed.

Commands (wall / RSS / exit), run=manual rc=0 each, under timeout -s KILL 120 /usr/bin/time -v:
- tests/test_runners.py: 76 passed, 3.0 s / 0
- part 1: 604 passed, 1 skipped, 32.6 s / 76.2 MB / 0
- part 2: 998 passed, 6 skipped, 30.8 s / 169.6 MB / 0
- part 3: 249 passed, 18.0 s / 59.2 MB / 0
- licence gate: 13 packages, 0 failures, 0.06 s / 28.9 MB / 0
No part over 50 s, no kill. The wheel test (uv build --wheel) is inside test_runners and passes.
