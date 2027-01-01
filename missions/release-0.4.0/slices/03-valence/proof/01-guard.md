---
slice: OPR.0.4.0.3
candidate_sha: 2818b29de09f4d50fa937081816d30321abff443
artifact_type: guard
verdict: CLEAR
money_evidence: 116 targeted pass; lane p1 604 pass 21.8s, p2 820 pass 15.5s;
  licence gate exit 0
---

# OPR.0.4.0.3 guard proof

Start 7484785. Candidate = the slice commit (auto).

- Tests failing on slice 02 code (preflight.py stashed): `uv run pytest -q tests/test_preflight_valence.py`: 11 failed, 3 passed, exit 1 (the 3 are the table/provenance pin and two checks that are true without the new check).
- Targeted with the code: `uv run pytest -q tests/test_preflight_valence.py tests/test_preflight_validator.py`: 116 passed, exit 0, 0.83 s, 98 MB.
- Lane part 1 (`tests/test_geom_transforms.py tests/test_geom_graph.py tests/test_zmatrix_ring_scan.py`): 604 passed, 1 skipped, exit 0, wall 21.76 s, RSS 75.5 MB.
- Lane part 2 (the other 8 test files incl. tests/test_preflight_valence.py, + tests/rdkit_check): 820 passed, 6 skipped, exit 0, wall 15.48 s, RSS 123.7 MB.
- `uv run python -I tools/licence_gate.py`: exit 0.
- Table pin equals R5's twelve entries; provenance string in the module docstring and PROVENANCE, both asserted.
- Outcomes pinned: B2H6 infer = B WARNING 5 + bridging H WARNING 2, no ERROR (lead clarification of R5, NOTES.md 01-01 04:28Z); B2H6 with explicit bonds = ERROR; glycine zwitterion and NH4+ one WARNING each; congested 1.77 A contact = C ERROR count 5; pentavalent C ERROR organic / WARNING ts_guess; ferrocene organometallic no valence payload; nitro N(=O)=O asset ERROR; metal contacts excluded organometallic, counted organic.
- No new dependency or data; licence check n/a. Every command ran under `timeout -s KILL 120 /usr/bin/time -v`. No ruff on this host.
