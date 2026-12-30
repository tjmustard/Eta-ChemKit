---
id: OPR.0.2.0.4
slice: 04-covalent-radii-data
mission: release-0.2.0
status: active
stage: wip
verified: "2026-12-29 against scaffold (hyper_scope slice create)"
created: "2026-12-29"
intent: "Type Cordero 2008 Table 2 covalent radii for Z 1-96 into a variant-keyed, cited CSV, register it in SOURCES.yml, and add a lazily loaded, validated covalent_radius; gated on the F3 answer from TJ."
depends_on: [OPR.0.2.0.1, OPR.0.2.0.3]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: elements
parent: core
hacf_touches: [src/eta_chemkit/core/data/element_data.csv, src/eta_chemkit/core/elements.py, src/eta_chemkit/core/__init__.py, SOURCES.yml, pyproject.toml, tests/test_core_elements.py]
hacf_oracle: [[uv, run, pytest, tests/test_core_elements.py, "-q"], [python3, ".agents/scripts/hyper_data.py", validate]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Cordero 2008 covalent radii data and loader

## Intent

Type Cordero et al. 2008 Table 2 covalent radii for Z 1-96 into a variant-keyed, cited CSV, register it in `SOURCES.yml`, and add a lazily loaded, validated `covalent_radius` to `core/elements.py`.

## Covers

US5

## 1. The Confidence Mandate

**Score: 9/10.** The layout, the validation, the provenance entry and the two-read check are fixed below (mission R1, R4, R8, R9, R15). **Precondition (hard): this slice may not start until the run record's `## Answers` carries TJ's answer to F3** (the EU database-right question, row `qitem-20261229215559-120f8b53073c8179`). Do not decide it and do not ask it again. If the answer is A, build as written. If it is B (a partial element list) or C (hold the data), stop: the lead sends this slice and slice 05 back to resolve for the expected replan (mission §5.3). Rows to type are settled by TJ (OPEN-3 "A"): Csp3 for C, h.s. (high spin) for Mn, Fe and Co, one row per element.

## Mini-requirements

1. US5, the file: `src/eta_chemkit/core/data/element_data.csv`, UTF-8, `\n` line endings, final newline, header exactly `z,symbol,quantity,source,variant,is_default,value,unit,locator`, then 96 rows in Z order, one per Z 1-96: `quantity` = `covalent_radius`, `source` = `cordero2008`, `variant` = `Csp3` for C, `h.s.` for Mn, Fe, Co and empty for every other element, `is_default` = `true`, `value` exactly as printed in Table 2 (two decimals, no rounding or conversion), `unit` = `angstrom`, `locator` naming the Table 2 row (for example `"Table 2, p. 2835, row Csp3"`; "Table 2 (Contd.)" rows say so). No e.s.d., no `n`, no other column or row. A later variant (Csp2, an l.s. row) or source (`pyykko2009`) will be new rows with this header; that is the layout's purpose (R1).
2. US5, data entry (mission R9): the builder types each value from Table 2 of Cordero et al. 2008 in TJ's local PDF, opened **only** by the exact path given in the run record, and records in the proof which reading method it used (the rendered page, or the PDF's text layer) and nothing of the paper's text. The Wikidata cross-check (CC0) is a one-off network read by the builder: the proof names the Wikidata property used and whether its statements cite Cordero 2008; only if they do is it recorded as a check (mismatch count, each resolved by following the paper), otherwise it is recorded as informational; if Wikidata cannot be reached the proof says `unknown`. The auditor re-reads all 96 values by the other method and records per-row agreement as a count.
3. US5, the loader (mission R8): `covalent_radius(element: str | int) -> float` in `src/eta_chemkit/core/elements.py`. It accepts a canonical symbol or a Python `int` Z (`bool` → `INVALID_ELEMENT`; an unknown symbol or Z outside 1-118 → `INVALID_ELEMENT`; Z 97-118 → `MISSING_ELEMENT_DATA`). It returns the `is_default=true` value for `(covalent_radius, cordero2008)` as a `float`. A source registry constant in `elements.py` maps `cordero2008` to the full citation (Cordero, B.; Gómez, V.; Platero-Prats, A. E.; Revés, M.; Echeverría, J.; Cremades, E.; Barragán, F.; Alvarez, S. "Covalent radii revisited", *Dalton Trans.* 2008, 2832-2838) and the DOI `10.1039/b801115j`; the builder checks the author list against the paper's header.
4. US5, lazy and validated: the file is read through `importlib.resources` by one cached private loader on the first call, never at import. The loader raises `INVALID_ELEMENT_DATA`, naming the line and the fault, for: an absent or unreadable file; a header other than the exact one; a row with the wrong field count; a duplicate `(z, quantity, source, variant)`; a `(z, quantity, source)` group without exactly one `is_default=true`; `is_default` not `true`/`false`; a symbol not equal to `SYMBOLS[z-1]`; a value not finite or outside `[0.2, 2.7]` Å; a unit not `angstrom`; an empty locator; a source id not in the registry; any Z in 1-96 missing a default `(covalent_radius, cordero2008)` row.
5. US5, wheel (mission R15): a test in the default suite runs `uv build --wheel --offline --out-dir <tmp_path>` (never `dist/`), then a subprocess `sys.executable -I -c` that inserts the built wheel first on `sys.path`, imports `eta_chemkit.core.elements`, asserts its `__file__` is inside the wheel, and checks `covalent_radius(6)` equals the CSV's C value. It is skipped only when `uv` is not on `PATH`, with that reason. If hatchling does not include the CSV in the wheel by default, the builder adds the minimal `[tool.hatch.build]` include to `pyproject.toml` and records why.
6. US5, provenance (mission R4): `SOURCES.yml` gains one entry: `path: src/eta_chemkit/core/data/element_data.csv`, `git_oid:` the blob id of the file as committed, `verdict: own` (unless TJ's F3 answer names another verdict), `doi: 10.1039/b801115j`, `provenance: "facts, with citation: covalent radii typed from Table 2 of Cordero et al. 2008 (Dalton Trans. 2832-2838)"`, `checked: {by: <builder seat>, on: <date>, how: "TJ's rulings: OPEN-2 row qitem-20261229212849-3c05bbd1cf9d81ff, OPEN-3 row qitem-20261229214916-59b65040a9cb6ec7, F3 row qitem-20261229215559-120f8b53073c8179"}`. No `attribution` key. `python3 .agents/scripts/hyper_data.py validate --index` exits 0 with the file staged. Any CSV edit updates `git_oid` in the same commit. If `own` fails validation, stop and report; never choose another verdict.
7. `covalent_radius` is exported from `eta_chemkit.core` (added to its `__all__`); `import eta_chemkit` does not read the file (a subprocess test shows the loader's cache is empty after `import eta_chemkit`).

## 3. Implementation Plan (Task List)

- [x] Confirm TJ's F3 answer is in the run record's `## Answers`; if not, stop and tell the lead. If it is B or C, stop for the replan.
- [x] Open the PDF by its exact run-record path; type the 96 rows into the CSV; record the reading method.
- [x] Run the Wikidata cross-check per mini-requirement 2; record the property, whether it cites Cordero 2008, and mismatches with their resolution.
- [x] Write the registry, the cached loader and `covalent_radius` in `elements.py`; export from `core/__init__.py`.
- [x] Add to `tests/test_core_elements.py`: a spot check of each Z 1-96 against the CSV's own row (type and range), the exact C, Mn, Fe, Co rows' variant labels, Z 97/118 → `MISSING_ELEMENT_DATA`, `True`/`"Xx"`/`0`/`119` → `INVALID_ELEMENT`, each malformed-file case through the private parser on synthetic text (and an absent resource) → `INVALID_ELEMENT_DATA`, the no-read-at-import subprocess test, the wheel test.
- [x] Add the `SOURCES.yml` entry; stage; run `hyper_data.py validate --index`.
- [x] Record the `elements` node's new files (the CSV) with `hyper_ledger.py ensure-node --id elements --files ...`; run `hypergraph_updater.py`.
- [x] Run the oracle, the whole suite and the licence gate; write the proof.

## 4. The Negative Space (Constraints)

- **DO NOT** start before TJ's F3 answer is in the run record.
- **DO NOT** ship any number not typed from Cordero 2008 Table 2 (no Wikidata, Pyykkö, RDKit, Eta-TSOpt's table, memory or interpolation), any Z 97-118 radius, any variant row other than TJ's defaults, or the e.s.d. or `n` columns.
- **DO NOT** commit either PDF; copy text or layout from the paper; or put a PDF path, a page image, extracted paper text or any home path in the CSV, a tracked file, the proof or NOTES. The proof records counts, methods and the Wikidata property, not transcripts.
- **DO NOT** list, search or glob the folder holding the PDFs or any `~` or `~/Documents` tree; open the files only by the exact run-record paths. Do not open the supplement; it is not the source of the table.
- **DO NOT** read the CSV at import time, or reach the network from the package or the tests.
- **DO NOT** pick a `SOURCES.yml` verdict other than `own` (or TJ's named one) on your own.
- **DO NOT** add a dependency, edit `docs/handoff/`, or push.

## Proof contract

- [x] `uv run pytest tests/test_core_elements.py -q` exits 0 and `uv run pytest -q` exits 0; counts recorded.
- [x] The CSV has the exact header and 96 rows; the builder's reading method is recorded; the Wikidata property, its citation status and the mismatch count are recorded (or `unknown`).
- [x] Tests show every malformed-file case raising `INVALID_ELEMENT_DATA`, Z 97-118 raising `MISSING_ELEMENT_DATA`, and no read at import.
- [x] The wheel test passes (wheel path in `tmp_path`, `__file__` inside the wheel).
- [x] `python3 .agents/scripts/hyper_data.py validate --index` exits 0 with the new entry, and its `git_oid` equals `git hash-object` of the CSV.
- [x] `uv run python -I tools/licence_gate.py` exits 0; `uv.lock` unchanged.

## Source material

- `missions/release-0.2.0/SPEC.md` §2 (TJ's settled answers, quoted), §5.1 R1, R3, R4, R8, R9, R15.
- The run record's `## Answers` (F3, OPEN-2, OPEN-3, and the PDF's exact path; that path never goes into a tracked file).
- Cordero et al. 2008, doi `10.1039/b801115j`, Table 2 (journal p. 2835 and its continuation).
- `.agents/scripts/hyper_data.py` (`validate`; path entries need `git_oid`, non-`unknown` verdicts need `checked{by,on,how}`).
- `src/eta_chemkit/core/elements.py` (`SYMBOLS`, `normalise_symbol`).

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- OPR.0.2.0.1 (the `MISSING_ELEMENT_DATA` and `INVALID_ELEMENT_DATA` codes, C-1 in `elements.py`).
- OPR.0.2.0.3 (ordering only: the data slice runs after every data-free slice, so an F3 replan touches nothing already built).
