---
id: OPR.0.1.0.5
slice: 05-xyz-io-and-acceptance
mission: release-0.1.0
status: active
stage: wip
verified: "2026-12-27 against scaffold (hyper_scope slice create)"
created: "2026-12-27"
intent: "Build strict XYZ reading and deterministic, always-readable XYZ writing, export the public API, and run the full acceptance including the lowest-direct dependency check."
depends_on: [OPR.0.1.0.4]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: compiled
node_id: io_xyz
parent: core
hacf_touches: [src/eta_chemkit/core/io_xyz.py, src/eta_chemkit/core/__init__.py, src/eta_chemkit/__init__.py, tests/test_core_asset.py, pyproject.toml, uv.lock]
hacf_oracle: [[uv, run, pytest, "-q"], [uv, run, pytest, tests/test_core_asset.py, "-q"], [uv, run, python, "-I", tools/licence_gate.py]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: XYZ I/O, public exports and acceptance

## Intent

Build strict XYZ reading and deterministic, always-readable XYZ writing, export the public API, and run the milestone's full acceptance including the lowest-direct dependency check.

## Covers

US10, US11

## 1. The Confidence Mandate

**Score: 9/10.** The format is fixed exactly in mission §5.5 and resolutions R4, R5, R6, R9, R11, R12, R17; D-9 as amended by R9; D-14 (inline test inputs). The lowest-direct run (R13) may move the dependency floors; that is a recorded change to `pyproject.toml` and `uv.lock`, not a stop. macOS behaviour is recorded as `unknown` (R-7). No open questions.

## Mini-requirements

1. US10: `read_xyz` / `read_xyz_trajectory` accept text (a `str` holding `\n` or `\r`) or a path (any other `str`, any `os.PathLike`), and parse per mission §5.5: count, comment grammar, atom rows of exactly 4 fields, symbols in any case or as an integer `Z`, `\n` / `\r\n` / `\r` endings, trailing whitespace and trailing blank lines, a first-line BOM, blank lines between trajectory frames.
2. US10: each fault raises its code with message prefix `line <N>: ` (and `offending_atom_indices` for an atom-row fault): count not `\d+`, `0`, or more than the lines remaining; too few or too many rows; a row of not exactly 4 fields; a number outside the R17 grammar; an unknown element (`XYZ_PARSE_ERROR`); `nan`/`inf`/overflow (`NON_FINITE_COORDINATE`); a duplicate or non-integer `charge=`/`multiplicity=` (`XYZ_PARSE_ERROR`, line 2); `multiplicity=0` (`INVALID_MULTIPLICITY`); two frames in `read_xyz` (`XYZ_PARSE_ERROR`); a missing file, a NUL in a path (`IO_ERROR`); invalid UTF-8 (`XYZ_PARSE_ERROR` with the byte offset). No bare `ValueError` or `OSError` escapes.
3. US10: absent `charge=` / `multiplicity=` set `provenance["xyz_charge_source"]` / `["xyz_multiplicity_source"] = "default"` (R6); a non-writer-form comment is kept in `provenance["xyz_comment"]`; a writer-form comment restores `title` and keeps nothing else.
4. US11: `write_xyz` emits mission §5.5's form with sign normalisation after formatting (R4), `\n` endings and a trailing newline; output is byte-identical across runs and across write → read → write for every test asset, including `-0.0`, `-1e-12`, `-4e-11` and `-1e-10` coordinates; asset → text → asset recovers coordinates within `0.5e-10` Å, `charge`, `multiplicity` and `title`.
5. US11: a title with a non-printable character or leading/trailing whitespace, and `decimals` not an `int` in `0..17`, raise `XYZ_WRITE_ERROR`; a title containing `charge=2` round-trips unchanged; with `path`, the file is written UTF-8 via a same-directory temp file and `os.replace`, and the text is returned.
6. Public exports: `eta_chemkit` and `eta_chemkit.core` export `ChemicalAsset`, `Bond`, `IndexPermutation`, `ChemKitError`, `ErrorPayload`, `ErrorCode`, `ERROR_CODES`, `FrozenMap`, `read_xyz`, `read_xyz_trajectory`, `write_xyz`, with `__all__`.
7. Acceptance: the whole suite passes on the locked environment, on Python 3.13 if available (else recorded `unknown`), and in a lowest-direct scratch environment outside the repository, where the licence gate also passes (R13).

## 3. Implementation Plan (Task List)

- [ ] Write `src/eta_chemkit/core/io_xyz.py`: input resolution (R9), line splitting, comment parser (R5), number grammar (R17), frame parser with count-vs-remaining check before building anything (R12), error mapping (R11), writer with sign normalisation (R4), title and `decimals` checks, atomic file write.
- [ ] Docstrings state what XYZ drops (bonds, `atom_map_ids`, provenance other than `title`) and name JSON as the lossless form.
- [ ] Write the exports in `src/eta_chemkit/core/__init__.py` and `src/eta_chemkit/__init__.py`.
- [ ] Add this slice's section to `tests/test_core_asset.py` with inline XYZ strings (water, methane, a 2-frame trajectory with different atom counts and a blank line between frames, each malformed case), using `tmp_path` for file cases.
- [ ] Record, informationally, `import eta_chemkit` time and read time of a generated 1000-frame, 100-atom trajectory (generated in the test or a scratch script, not committed as a file).
- [ ] Run the oracle on the locked environment.
- [ ] In a scratch directory outside the repository: `uv venv`, install the project with `--resolution lowest-direct` plus `pytest`, run the suite and the licence gate; if either fails, raise the failing floor in `pyproject.toml` to the lowest version that passes, re-lock, and record both versions.
- [ ] Try the suite on Python 3.13 in a scratch environment; record pass, fail or `unknown`.
- [ ] Write the proof.

## 4. The Negative Space (Constraints)

- **DO NOT** let `write_xyz` produce text that `read_xyz` rejects or reads differently in symbols, charge, multiplicity or title.
- **DO NOT** let output depend on platform, locale (no `locale`-aware formatting) or the sign of zero.
- **DO NOT** add `write_xyz_trajectory`, an iterator reader, extended XYZ or any other format.
- **DO NOT** put test inputs in files under `tests/` or anything under `tests/fixtures/` (D-14).
- **DO NOT** create the lowest-direct environment inside the repository, or change the locked environment's packages except to raise a failing floor.
- **DO NOT** push, and do not run a privacy scan here (the pre-push gate owns it).

## Proof contract

- [ ] `uv run pytest tests/test_core_asset.py -q` exit 0 with the total count, every US3-US13 case present; `uv run pytest -q` (whole suite) exit 0.
- [ ] One passing test per US10 fault asserting its code and the `line <N>: ` prefix, plus the no-bare-`ValueError`/`OSError` cases (NUL path, invalid UTF-8, `\r`-only text, missing file).
- [ ] Byte-identity tests pass: two writes equal; write → read → write equal for every asset, including the four sub-precision negative coordinates.
- [ ] Round-trip tests pass for charge, multiplicity, title (including `"run charge=2"`), coordinates within `0.5e-10`; the bad-title and bad-`decimals` cases raise `XYZ_WRITE_ERROR`.
- [ ] `uv run python -I tools/licence_gate.py` exit 0 on the locked environment.
- [ ] The lowest-direct run: resolved pydantic and numpy versions, suite and gate exit codes, and any floor change.
- [ ] Python 3.13 result (pass, fail or `unknown`); macOS recorded as `unknown`.
- [ ] Import time, 1000-frame read time recorded.

## Source material

- `missions/release-0.1.0/SPEC.md` §4 (US10, US11), §5.1 (D-9, D-10, D-14, R4, R5, R6, R9, R11, R12, R13, R17), §5.4 (`io_xyz.py`), §5.5, §8.
- `docs/handoff/v0.1.0.md` (acceptance criteria).

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- OPR.0.1.0.4
