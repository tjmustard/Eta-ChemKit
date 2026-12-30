`infer_bonds` bonds an atom pair when its distance is at most `scale * (r_i + r_j)`, where `r` is the Cordero 2008 covalent radius, `scale` defaults to 1.20, and every inferred bond has order 1.0. The pair test runs in blocks of 256 rows with per-axis accumulation, so the result is exact and memory stays bounded (1e4 atoms: 0.84 s, 90 MB peak). Bond orders, charges and valence are not inferred; the rule is a distance cut, not a chemistry model.

**Why:** the rule is the only bond-inference rule the release ships, and it was decided in slice OPR.0.2.0.5 (SPEC) and recorded in CHANGELOG `[0.2.0]` and the README, but no lore node held it. Proposed by the scribe; approval is the person's (`/hyper-lore-approve`).

**How to apply:** callers that need bond orders or a different cut pass `scale` or post-process the returned `Bond` tuple; they do not change the default rule without a new decision.
