---
slice: OPR.0.3.1.4
candidate_sha: 924f80b
artifact_type: guard
verdict: CLEAR
money_evidence: Red run 30 failed before the rule; live RDKit differential with
  0 edge differences on 563 structures
---

# OPR.0.3.1.4 proof: rdkit_connectivity, proven live against RDKit

Start `4bb8c1310920cf9bff03440b4daf68eeecff4ac1`. Runs by hand under the standing operator grant (row qitem-20270101015541-0f8b92925896c595): `timeout -s KILL 120 /usr/bin/time`, one at a time, none killed. The live module had no measured history; its first run (1.2 s, 80 MB) was plainly a few seconds, as the red run had been.

## Item 0: preconditions
Slice 01 audited PASS `8d1e6fd` (better_enums line `7597e93`). Its licence record's four entries (Eigen, InChI, libRDKithc, libRDKitChemDraw) carry TJ's letter "1" (option A), quoted in `missions/release-0.3.1/NOTES.md` (`4bb8c13`). Its facts record contradicts nothing in §1 or R8 (refinement 1, truncation on the double coordinate, is implemented). The facts record's "Unknown" (does `removeBond` keep adjacency order) is answered by the differential: order-preserving removal gives 0 differences on 19 + 200 + 200 + 60 structures, including the tie and step-A cases that depend on it.

Licence reads this round: Eta-RxnCat `git -C <repo> show bec7fa5:LICENSE` = MIT (TJ), read before its code; RDKit's BSD-3-Clause was confirmed in slice 01 and no RDKit source was read again. No source of Eigen, InChI, libRDKithc or libRDKitChemDraw was read. Check-env additions (pytest, pydantic and 8 dependencies, lead ruling 01-01 03:05Z) are in slice 01's `licence-record.md` addendum: all MIT, PSF-2.0, Apache-2.0 OR BSD-2-Clause or BSD-2-Clause, read from each dist-info METADATA.

## Runs

| Run | Command | Wall | Max RSS | Exit | Result |
|---|---|---|---|---|---|
| red, default | `uv run pytest tests/test_bond_rules.py tests/rdkit_check -q` on unchanged `src/` | 14.2 s | 71 MB | 1 | 30 failed, 60 passed, 4 skipped (the rule is unregistered); module skipped "rdkit check environment not active" |
| red, live | check env, `tests/rdkit_check -q` on unchanged `src/` | few s | | 1 | oracle ran; every `infer_bonds(rule="rdkit_connectivity")` raised unknown rule |
| check env install | `uv venv <scratch>/rdkit-venv --python 3.12 && uv pip install --require-hashes -r tools/rdkit_check/requirements.txt` | 0.27 s | 39 MB | 0 | 13 distributions |
| requirements compile | `uv pip compile --generate-hashes ...` | 0.14 s | 36 MB | 0 | |
| live (first, rule built) | check env `pytest tests/rdkit_check -q -s`, `CHEMKIT_REQUIRE_RDKIT_CHECK=1`, `ETA_TSOPT_REPO`, `ETA_RXNCAT_REPO`, `PYTHONPATH=src` | 1.24 s | 80 MB | 1 | 10 passed, 1 failed: R18 (V, Ra), see below |
| live (final) | same | 1.10 s | 80 MB | 0 | 11 passed, 0 skipped |
| default, targeted | `uv run pytest tests/test_bond_rules.py tests/rdkit_check -q -rs` | 15.3 s | 71 MB | 0 | 90 passed, 4 skipped (module + 3 benches) |
| full suite | `uv run pytest -q` | 50.5 s | 125 MB | 0 | 1307 passed, 7 skipped |
| licence gate | `uv run python -I tools/licence_gate.py` | 0.06 s | 29 MB | 0 | 13 packages, 0 failures; `uv.lock`, `pyproject.toml` unchanged |
| 1e4 atoms | `ETA_CHEMKIT_BENCH=1 uv run pytest tests/test_bond_rules.py -k ten_thousand -q -s` | 3.3 s | 168 MB | 0 | below |

## Live differential (US5), check environment
Platform `Linux-7.0.0-48-generic-x86_64-with-glibc2.43`, machine x86_64, rdkit `2026.09.2` (distribution 2026.9.2), `CHEMKIT_REQUIRE_RDKIT_CHECK=1`, both repository variables set; **0 skipped, 0 edge differences in every set**:

| Set | Structures |
|---|---|
| ChemKit builders | 19 |
| (a) seeded boxes | 200 |
| (b) H clusters (incl. H2 leaving a metal hydride) | 200 |
| (c) `rdkit_connectivity` boundary: 27 pairs x (one float32 step below, at, one above) | 81 |
| (c) cordero and pyykko boundary sets as ordinary inputs | 126 |
| (d) the 5.45 A cap | 4 |
| (e) order lattices (set added by this slice: adjacency order, exact ties, cell boundaries) | 60 |
| R8 synthetic cases | 19 |
| ADR-0016 allow-list, Eta-TSOpt `56a8b81` | 3 |

The boundary set's preconditions are asserted by RDKit itself (`at` bonds, one float32 step above does not). Every one of the 19 hand-derived literals agrees with live RDKit, none re-pinned. Eta-RxnCat structures: none read here (slice 05).

## R18: the rCov cross-check, and the V / Ra finding
Live: `np.float32(rule radius) == np.float32(GetRcovalent(z))` for Z 1-96 holds for 94 elements (Mn, Fe, Co with the l.s. rows). Two differ, for a reason other than spin:

| Z | El | ChemKit (CSV) | RDKit |
|---|---|---|---|
| 23 | V | 1.53 | 1.52 |
| 88 | Ra | 2.21 | 2.20 |

Lead ruling (a), 01-01 03:09Z: re-read the paper first. `cordero2008.pdf` opened by its exact path only, page 5 (journal p. 2836, Table 2), twice: **reading 1: V 1.53, Ra 2.21; reading 2: V 1.53, Ra 2.21.** ChemKit's CSV matches the paper, so it is a divergence, not a typo. The rule keeps the paper's values (ChemKit never takes a value from RDKit) and names V and Ra in the README, the docstring and the `BondRule` citation; the claim is Z 1-96 except V and Ra, for pairs within about 0.01 A of the limit. The test now pins exactly those two differences; any other difference fails. The differential sets contain no V or Ra atom.

## Other checks of the proof contract
- Default suite and gate exit 0; the RDKit module is collected and skipped in the project env with "rdkit check environment not active".
- Scale with this rule raises `INVALID_GEOMETRY_INPUT` (8 values); Z 97-118 raise `MISSING_ELEMENT_DATA` naming every atom before any distance (1e300 coordinates in the test); `BOND_RULES` has exactly three keys; fields, pickle, hash, read-only hold.
- `git diff 4bb8c13 -- uv.lock pyproject.toml` is empty; no module under `src/` imports rdkit (AST test) and `import eta_chemkit` loads none.

## Memory and time (informational), 1e4 atoms, random box, Z 1-36
`cordero_scaled` 1.12 s, tracemalloc peak 90.3 MB, 5231 bonds; `pyykko_scaled` 1.00 s, 90.3 MB, 5437; `rdkit_connectivity` 0.87 s, 3.5 MB, 4658 (ADR-0011 envelope: 1.5 x 0.84 s, 120 MB).

## Ledger
`ensure-node --from-spec` added the oracle to `mapping` (glob `tests/rdkit_check/*` skipped, `_rdkit_rule.py` owned by `geom`); I set the files with `--files` (the 6 recorded entries, plus `tests/oracles/rxncat_perceive_bonds.py` and `tests/rdkit_check/test_rdkit_equivalence.py`; none dropped). Description rewritten (1673 characters; a first 2943-character attempt was refused, ledger unchanged). `hypergraph_updater.py --from-diff 4bb8c13 --apply --slice OPR.0.3.1.4` exit 0: nodes eta_chemkit, geom, mapping dirty; radius adds graph, ring_scan. `unmapped`: mission and slice files, `spec/archive/**`, `spec/compiled/architecture.yml`. No lore stale marks.

## Deviations for the auditor
1. The candidate pair test is per atom over its hash candidates (numpy), not an all-pairs blocked matrix: all-pairs could bond atoms in cells two apart that RDKit never tests.
2. Guard: coordinates beyond about 1.6e7 A (the 32-bit hash key would wrap) raise `INVALID_GEOMETRY_INPUT`.
3. Two slice-03 tests amended for item 9: the key set has three keys; the unknown-rule parameter `"rdkit_connectivity"` is now `"rdkit_connectivity "`.
4. Added sets: (e) order lattices, and the `rdkit_boundary_set`.
5. The check env pins were extended (lead ruling), so `tools/rdkit_check/requirements.txt` and slice 01's licence record changed; README gained two sentences on the rule (slice 05 writes the full "Bond rules" section).
6. The live module is run by `PYTHONPATH=src` in the check env (no editable install).
