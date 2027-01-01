---
slice: OPR.0.4.0.4
candidate_sha: 2b195f7fe160e38255125c4aa5876f4d6a7deef8
artifact_type: guard
verdict: CLEAR
money_evidence: 276 targeted pass; lane p1 604 pass 24.2s, p2 829 pass 16.1s;
  licence gate exit 0
---

# OPR.0.4.0.4 guard proof

Start 11a80bb. Candidate = the slice commit (auto).

- Red on unchanged code: `uv run pytest -q tests/test_element_data_quantities.py`: 1 failed, 7 errors, 1 passed, exit 1 (the pass is the covalent-at-3.4 test: the old single range already rejects it; the rest need `_RULES`/`_QuantityRule`).
- Targeted with the code: `uv run pytest -q tests/test_element_data_quantities.py tests/test_core_elements.py tests/test_bond_rules.py`: 276 passed, 3 skipped, exit 0, 13.4 s.
- Lane part 1 (`tests/test_geom_transforms.py tests/test_geom_graph.py tests/test_zmatrix_ring_scan.py`): 604 passed, 1 skipped, exit 0, wall 24.15 s, RSS 75.3 MB.
- Lane part 2 (the other 9 test files incl. tests/test_element_data_quantities.py, + tests/rdkit_check): 829 passed, 6 skipped, exit 0, wall 16.05 s, RSS 123.4 MB. (A first attempt exited 4 on a zsh word-splitting mistake of mine, not a product fault; rerun from a file list.)
- `uv run python -I tools/licence_gate.py`: exit 0.
- Synthetic vdW row at 3.4 A loads under the injected test rule; covalent row at 3.4 A fails with line 2; second default, missing Z 2, no default, unregistered pair, unit and range all raise INVALID_ELEMENT_DATA naming line or (quantity, source, z).
- Covalent checksum pinned (sha256 8462da81...f34e91, 217 variant rows, 214 defaults) from the c42d96b parse; `git diff 11a80bb` on tests/test_core_elements.py, tests/test_bond_rules.py and core/data/ is empty. Against c42d96b, test_core_elements.py differs by the one len(ErrorCode) 28 -> 47 line authorised by the lead ruling in NOTES.md (slice 01); the proof-contract line "empty vs c42d96b" holds for test_bond_rules.py and data/ only. For the auditor to rule on.
- No vdW value typed; no new dependency or data; licence check n/a. Every command ran under `timeout -s KILL 120 /usr/bin/time -v`. No ruff on this host.
