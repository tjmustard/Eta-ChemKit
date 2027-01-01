---
slice: OPR.0.3.1.2
candidate_sha: d79d519
artifact_type: guard
verdict: CLEAR
money_evidence: "Targeted run: uv run pytest tests/test_core_elements.py -q exit 0, 177 passed"
---

# OPR.0.3.1.2 proof: element data (Pyykko column, Cordero low-spin rows, source and variant lookup)

Start `29e42cd`. Lore anchor commit `d889727` (own commit, before this slice's work).

## Runs (by hand under the standing operator grant, row qitem-20270101015541-0f8b92925896c595)

Each run: `timeout -s KILL 120 /usr/bin/time -v <cmd>`, one at a time, my queued tickets stopped first.

| Run | Command | Wall | Max RSS | Exit | Result |
|---|---|---|---|---|---|
| red (unchanged source) | `PYTHONPATH=<HEAD src copy> .venv/bin/python -m pytest tests/test_core_elements.py -q` | 0.90 s | 54 MB | 1 | 24 failed, 153 passed (list below) |
| targeted | `uv run pytest tests/test_core_elements.py -q` | 0.79 s | 54 MB | 0 | 177 passed |
| full | `uv run pytest -q` | 36.97 s | 121 MB | 0 | 1213 passed, 2 skipped |
| licence gate | `uv run python -I tools/licence_gate.py` | 0.06 s | 28 MB | 0 | 13 packages, 0 failures |

One earlier red run used a wrong path for the source copy (a script typo), so it ran the new code: exit 0, 177 passed, 1.10 s, 53 MB. It is not counted as the red run; the red run above is the corrected one.

Red failures on the unchanged source (24): `test_csv_has_exact_header_and_the_two_source_groups_in_z_order`,
`test_variant_labels_are_exactly_the_agreed_rows`, `test_pyykko_values_equal_the_tsopt_oracle_for_all_118`,
`test_cordero_low_spin_rows_and_unchanged_defaults`, `test_lookup_matrix_errors` (10 cells), `test_lookup_matrix_successes_and_no_new_error_code`,
`test_malformed_data_is_invalid_element_data[pyykko_gap]`, `test_faults_name_their_line_or_source_and_z` (6 cases),
`test_a_registered_source_without_a_range_is_invalid_element_data`.

## Pyykko column

118 rows, values copied from Eta-TSOpt `56a8b81` (`src/eta_tsopt/coords/constants.py` `_RADII_PM`, read by `git show`), written as pm/100. Oracle `tests/oracles/tsopt_radii.py` (header: repository, paths, commit, MIT); `test_pyykko_values_equal_the_tsopt_oracle_for_all_118` passes. Range of values 0.32-2.32, inside 0.2-2.7. DOI 10.1002/chem.200800987 confirmed from Crossref header metadata (title, authors, Chem. Eur. J. 15(1), 186-197); the Wiley landing page refused the fetch (403). No data table opened.

## Cordero low-spin rows (Table 2, p. 2836, PDF opened only at the GO path)

| Element | Reading 1 (page image) | Reading 2 (`pdftotext -layout`, page 5) | Row |
|---|---|---|---|
| Mn l.s. | 1.39 | 1.39 | `25,Mn,...,l.s.,false,1.39` |
| Fe l.s. | 1.32 | 1.32 | `26,Fe,...,l.s.,false,1.32` |
| Co l.s. | 1.26 | 1.26 | `27,Co,...,l.s.,false,1.26` |

Defaults unchanged (`covalent_radius("Fe") == 1.52`, Mn 1.61, Co 1.50), asserted in `test_cordero_low_spin_rows_and_unchanged_defaults`. The h.s. values in the same reading match the existing rows.

## Lookup matrix

Every cell of R10 is asserted in `test_lookup_matrix_errors` / `test_lookup_matrix_successes_and_no_new_error_code`, with error code and message fragments; `len(ErrorCode) == 28`, `_RADIUS_RANGE` unchanged.

## SOURCES.yml, ledger

`hyper_data.py validate`: ok (2 entries); new `git_oid` for `element_data.csv`. Ledger: `elements` description updated; `hypergraph_updater.py --from-diff 29e42cd --apply --slice OPR.0.3.1.2` exit 0; nodes `core`, `elements` dirty, radius alignment, asset, geom, graph, io_xyz, mapping, permutations, ring_scan, transforms, zmatrix. `ensure-node --from-spec` added to `elements` the touches `tests/oracles/__init__.py`, `tests/oracles/tsopt_radii.py`, `SOURCES.yml`, `lore_hypergraph.yml`, `lore/MAP.md`; I then reset `files` with `--files` to the two original entries plus the oracle files and `SOURCES.yml` (dropped the two lore files). Lore stale marks from the updater (kept): ADR-0001, 0002, 0003, 0005, 0006, 0007, 0009, 0019, 0021, 0022.
