---
id: OPR.0.3.1.2
slice: 02-element-data
mission: release-0.3.1
status: active
stage: wip
verified: "2027-01-01 against scaffold (hyper_scope slice create)"
created: "2027-01-01"
intent: "Add the pyykko2009 covalent-radius column (Eta-TSOpt's transcription, attributed) and the Cordero 2008 low-spin rows for Mn, Fe and Co, with covalent_radius(source=, variant=) under one lazy, per-source-checked parse that keeps every default call unchanged, and refresh the lore anchors."
depends_on: []
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: elements
parent: core
hacf_touches: [src/eta_chemkit/core/elements.py, src/eta_chemkit/core/data/element_data.csv, src/eta_chemkit/core/__init__.py, tests/test_core_elements.py, tests/oracles/__init__.py, tests/oracles/tsopt_radii.py, SOURCES.yml, lore_hypergraph.yml, lore/MAP.md, lore/CANON.md]
hacf_oracle: [[uv, run, pytest, tests/test_core_elements.py, "-q"], [uv, run, python, "-I", tools/licence_gate.py]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Element data: Pyykkö column, Cordero low-spin rows, source and variant lookup

## Intent

Add the `pyykko2009` covalent-radius column (Eta-TSOpt's transcription, attributed) and the Cordero 2008 low-spin rows for Mn, Fe and Co. Extend `covalent_radius` with `source=` and `variant=` under one lazy, per-source-checked parse, keeping every default call unchanged (mission R6, R10, R11), and refresh the lore anchors (R16).

## Covers

US2, US3

## 1. The Confidence Mandate

**Score: 9/10.** The CSV layout was designed for exactly these rows (release-0.2.0 R1, ADR-0010). The lookup matrix and error codes are fixed by R10, and the Pyykkö values come from TJ's MIT code at a pinned commit. The point short of 10: the Cordero l.s. values are typed from the PDF, a manual step that only a second reading checks (item 3).

## Mini-requirements

1. **TSOpt radii oracle.** `tests/oracles/tsopt_radii.py` holds a verbatim copy of `_RADII_PM` and of the code that turns it into Å (the expression TSOpt's `_graph` uses) from eta-tsopt `56a8b81:src/eta_tsopt/coords/constants.py` and `library/matcher.py`. It reads them through `git -C $ETA_TSOPT_REPO show` while writing it, never at test time. The header names the repository (`https://github.com/tjmustard/Eta-TSOpt`), the paths, the commit and MIT. `tests/oracles/__init__.py` is added if needed.
2. **Pyykkö rows.** 118 rows `z,symbol,covalent_radius,pyykko2009,,true,<pm/100 as a decimal>,angstrom,"eta-tsopt src/eta_tsopt/coords/constants.py @56a8b81, _RADII_PM[Z-1]; Pyykkö & Atsumi 2009"`, appended after the Cordero rows in Z order. Every value must lie in `_RADIUS_RANGE (0.2, 2.7)`; if one does not, stop and report to the lead.
3. **Cordero l.s. rows.** Mn, Fe and Co, `variant` `l.s.`, `is_default=false`, the value typed from Table 2 of the PDF opened only at the two exact paths of the v0.2.0 GO answer, locator `Table 2, p. 2836, row <El> l.s.`. Read the three values a second time from the PDF, separately from the typing, and record both readings in the proof.
4. **`ELEMENT_DATA_SOURCES["pyykko2009"]`** per R11. Confirm the DOI from the article's landing page or header only (never a data table) and record how.
5. **Loader** (`_parse_element_data`, cached, lazy; ADR-0008). It parses into `{(source, z, variant): value}` plus the default per `(source, z)`. Completeness is checked per source (`cordero2008` Z 1-96, `pyykko2009` Z 1-118, exactly one default per `(source, z)`). Every `INVALID_ELEMENT_DATA` names its line or, for completeness, the source and the missing Z (L2). `import eta_chemkit` still reads no file.
6. **`covalent_radius(element, *, source="cordero2008", variant=None)`** follows R10's matrix exactly, with no new error code (`ERROR_CODES` stays 28). The docstring states the matrix and the sources.
7. **Tests** (`tests/test_core_elements.py`):
   - the R6 amendments, and no other v0.3.0 test changed;
   - all 118 Pyykkö values equal the oracle's computed doubles;
   - the l.s. values and that the defaults are unchanged (`covalent_radius("Fe") == 1.52`);
   - every cell of R10's matrix, asserted with its error code and message fragments;
   - a damaged CSV per fault, with the line or source named;
   - the wheel test (release-0.2.0 R15) extended to call `covalent_radius(118, source="pyykko2009")` from the built wheel.
8. **`SOURCES.yml`**: re-check the `element_data.csv` entry for the new `git_oid`. Provenance names both sources and DOIs, verdict `own` ("facts, with citation"); `checked.how` cites OPEN-2 (row `qitem-20261229212849-3c05bbd1cf9d81ff`), the plan of record (row `qitem-20261230203757-bd219e83c5458d97`) and Eta-TSOpt `56a8b81` (MIT, TJ) for the Pyykkö transcription. The data guard passes.
9. **Lore anchor refresh (R16)**, as its own commit before the element-data commit: run `python3 .agents/scripts/hyper_lore.py index`; check that every moved anchor names a ledger component or a file that `git ls-files` lists at HEAD; commit only the files the script changed. Approve or reject nothing. If a move names something that does not exist, revert and report to the lead.
10. **Ledger**: update the `elements` node description through `hyper_ledger.py` if it states the Cordero-only contract; run `hypergraph_updater.py` on the changed files.

## 3. Implementation Plan (Task List)

- [x] Lore anchor refresh (item 9); own commit.
- [x] Write the radii oracle (item 1).
- [x] Write the failing tests (items 7, R6 amendments) and run them through the lane on the unchanged code; record which fail.
- [x] Add the Pyykkö and l.s. rows (items 2-3) and the source text (item 4).
- [x] Loader and `covalent_radius` (items 5-6).
- [x] Run the oracle, then the whole suite and the licence gate, through the lane.
- [x] `SOURCES.yml`, ledger, proof.

## 4. The Negative Space (Constraints)

- **DO NOT** change the CSV header, any existing Cordero row, or the default behaviour of `covalent_radius(z)`.
- **DO NOT** add an error code, or widen `_RADIUS_RANGE`.
- **DO NOT** touch `geom/mapping.py` or `infer_bonds` (slice 03).
- **DO NOT** amend any v0.3.0 test beyond R6's element-data list.
- **DO NOT** open the Cordero PDFs except at the two exact GO paths, or list or search `~/Documents`; open no Pyykkö data table.
- **DO NOT** read eta-tsopt paths other than the two named files; `git -C <repo> show` only.
- **DO NOT** run anything outside the host heavy-job lane, or push.

## Proof contract

- [ ] The new tests fail on the unchanged code through the lane (job name and failures recorded), then `uv run pytest tests/test_core_elements.py -q`, `uv run pytest -q` and the licence gate exit 0 through the lane; counts recorded.
- [ ] All 118 Pyykkö values equal the TSOpt oracle's computed doubles; the oracle's header names repository, paths, commit and MIT.
- [ ] The Mn, Fe, Co l.s. values are recorded with two independent readings and their locators; the defaults are unchanged.
- [ ] Every cell of R10's lookup matrix is asserted, and `ERROR_CODES` still has 28 codes.
- [ ] `SOURCES.yml` is re-checked and the data guard passes; the lore anchor commit changes only the files the script wrote, and every moved anchor exists at HEAD.

## Source material

- `missions/release-0.3.1/SPEC.md` §5.1 R6, R10, R11, R16; US2, US3.
- `src/eta_chemkit/core/elements.py`, `src/eta_chemkit/core/data/element_data.csv`, `tests/test_core_elements.py`, `SOURCES.yml`.
- eta-tsopt `56a8b81`: `src/eta_tsopt/coords/constants.py`, `src/eta_tsopt/library/matcher.py` (MIT, TJ).
- ADR-0008, ADR-0010 (context, PROPOSED).

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- None.
