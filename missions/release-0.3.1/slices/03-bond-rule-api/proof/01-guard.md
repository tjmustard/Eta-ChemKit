---
slice: OPR.0.3.1.3
candidate_sha: ce40aa7
artifact_type: guard
verdict: CLEAR
money_evidence: Run uv run pytest tests/test_bond_rules.py
  tests/test_geom_transforms.py -q exit 0, 253 passed, 3 skipped
---

# OPR.0.3.1.3 proof: bond rule API (cordero_scaled, pyykko_scaled)

Start `1d7051f`. All runs by hand under the standing operator grant (row qitem-20270101015541-0f8b92925896c595): `timeout -s KILL 120 /usr/bin/time -v <cmd>`, one at a time, none killed.

| Run | Command | Wall | Max RSS | Exit | Result |
|---|---|---|---|---|---|
| red, new module | `PYTHONPATH=<HEAD src copy> .venv/bin/python -m pytest tests/test_bond_rules.py tests/test_geom_transforms.py -q` | 0.35 s | 72 MB | 2 | collection error: `BOND_RULES` not importable from `eta_chemkit.geom` |
| red, export test | same with `tests/test_geom_transforms.py` only | 0.37 s | 68 MB | 1 | `test_geom_package_exports_and_is_not_imported_by_the_top_level` fails |
| new tests + transforms (pins filled) | `uv run pytest tests/test_bond_rules.py tests/test_geom_transforms.py -q` | 13.69 s | 73 MB | 0 | 253 passed, 3 skipped |
| gated TSOpt run | `ETA_TSOPT_REPO=<clone> uv run pytest tests/test_bond_rules_tsopt.py -q -rs -s` | 0.29 s | 53 MB | 0 | 6 passed, 0 skipped; "ran, 3 structures, dropped: ['pyscf_sn2_ts']" |
| full suite (first) | `uv run pytest -q` | 49.56 s | 122 MB | 1 | 1 failed: `test_ring_scan_reexports_the_selector_and_names_are_exported` (asserted `len(geom.__all__) == 24`) |
| full suite (after that 24 to 26 amendment) | `uv run pytest -q` | 45.96 s | 123 MB | 0 | 1272 passed, 5 skipped |
| licence gate | `uv run python -I tools/licence_gate.py` | 0.05 s | 28 MB | 0 | 13 packages, 0 failures |
| 1e4 atoms per rule | `ETA_CHEMKIT_BENCH=1 uv run pytest tests/test_bond_rules.py -q -s -k ten_thousand` | 2.07 s | 164 MB | 0 | below |

A pre-fill run of the new module (pins still placeholders) exited 1 with 5 pin failures and two wrong assertions of mine (a count bound, and 1e308 under pyykko); fixed, not counted.

1e4 atoms (informational, random box, Z 1-36): `cordero_scaled` 0.98 s, tracemalloc peak 90.3 MB, 5231 bonds; `pyykko_scaled` 0.83 s, 90.3 MB, 5437 bonds.

## Proof contract

- **Red.** The two red rows above: the new module does not import on the unchanged source (`BOND_RULES` missing), and the export test fails on it.
- **R4.** `test_cordero_scaled_equals_the_v030_oracle_on_every_set_and_scale`: 549 structures (19 builders, 200 seeded boxes, 200 H clusters, 63 cordero boundary, 63 pyykko boundary, 4 cap), each compared on the whole `Bond` tuple against the v0.3.0 oracle for `infer_bonds(a)`, `(a, None)`, `rule="cordero_scaled"`, `(a, 1.20)` and the scales 1.20, 1.0, 0.5, 2.5, 12.0: 0 differing. Boundary set: 21 element pairs present in the builders (6 elements), three lengths each (one ulp below the limit, at it, one ulp above); precondition asserted.
- **US4 / R9.** `test_pyykko_scaled_equals_the_tsopt_oracle_on_every_set`: the same 549 structures, 0 edge differences; the bit-for-bit norm test and the boundary pairs (21 pairs: bond at and below the limit, not one ulp beyond, by TSOpt's own norm too) pass. ADR-0016 structures: 3 read at `56a8b81`, 0 skipped; the fourth candidate (`pyscf_sn2_ts`) is dropped because Eta-TSOpt's `SOURCES.yml` has no covering entry (release-0.3.0 slice 05 found the same). Blob oids pinned in the module; missing commit, wrong oid and missing path fail (tested on a throwaway repository).
- **US6 / US7.** Every error and the registry properties are asserted (`test_an_unknown_rule_name...`, `test_a_rule_that_is_not_a_str...`, scale faults under both rules, the validation order, missing radii naming every atom, field set, read-only mapping, pickle round trip, hash).
- **R1 / R8.** AST scan: no module under `src/eta_chemkit` imports `rdkit`; a subprocess import leaves it out of `sys.modules`.
- **Other tests.** `git diff 1d7051f -- tests/` for v0.3.0 tests shows three amendments, listed as deviations: the R6 geom export test (two names, 24 to 26), `None` removed from `test_infer_bonds_scale_faults`, and `24` to `26` in `test_ring_scan_reexports_the_selector_and_names_are_exported`.

## Ledger

`hyper_ledger.py ensure-node --from-spec` added the slice's test files to `mapping`; the description is rewritten (1857 characters). `hypergraph_updater.py --from-diff 1d7051f --apply --slice OPR.0.3.1.3` exit 0: nodes core, geom, mapping, ring_scan, zmatrix dirty; radius adds graph. No lore stale marks.
