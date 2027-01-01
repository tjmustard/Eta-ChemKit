---
id: OPR.0.6.0.5
slice: 05-release
mission: release-0.6.0
status: active
stage: wip
verified: "2027-01-01 against scaffold (hyper_scope slice create)"
created: "2027-01-01"
intent: "Release v0.6.0: version 0.6.0 with its pin, the README and CHANGELOG stating every limit the mission names, the Living Master Plan working copy, and parts 1-3 and the live module passing through the lane."
depends_on: [OPR.0.6.0.1, OPR.0.6.0.2, OPR.0.6.0.3, OPR.0.6.0.4]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: eta_chemkit
parent: null
hacf_touches: [src/eta_chemkit/__init__.py, tests/test_core_asset.py, README.md, CHANGELOG.md, docs/Living_Master_Plan.md, docs/ROADMAP.md, uv.lock, missions/release-0.6.0/NOTES.md]
hacf_oracle: [[uv, run, pytest, "-q"], [uv, run, pytest, tests/test_adapters.py, "-q"], [uv, run, python, "-I", tools/licence_gate.py]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Release v0.6.0

## Intent

Release v0.6.0: `__version__ = "0.6.0"` with its pin, the README and CHANGELOG stating every limit the mission names (Q-2 A's empty extra, §5.4, R6, R10, R11, R15, R18, R19, R25, `ck-record/2`, the OIN deferral), the Living Master Plan working copy, and parts 1-3 and the live module passing through the lane.

## Covers

US8, US9

## 1. The Confidence Mandate

**Score: 9/10.** The content is fixed by mission §5.4, §5.8 item 5 and the R-rows it names; the version pin is the per-release pin (release-0.5.0 slice 06). The point short of 10 is part 3's time with the new module, which is measured; 30 s or more creates part 4 per mission §5.5.

## Mini-requirements

1. **Version**: `__version__ = "0.6.0"` in `src/eta_chemkit/__init__.py` (`pyproject.toml` reads it: `dynamic = ["version"]`); the pin at `tests/test_core_asset.py:1754` moves to `"0.6.0"` (the per-release pin; no other older-test edit). `eta_chemkit/__init__.py`'s `_LAZY` unchanged (D-5). `uv.lock` changes only in ChemKit's own version line, if at all.
2. **README**: how to call the adapter (`from eta_chemkit.adapters import ...`); RDKit comes from the caller's environment and `pip install eta-chemkit[rdkit]` installs nothing (Q-2 A); the tested RDKit version and platform; D-1 with the `Chem.AddHs(mol, addCoords=True)` remedy; D-2 and R9; `formal_charges` and its drops (R6); `graph_key`/`diff_topology` ignore it (R24); `ck-record/2` and that v0.5.0 readers refuse it (R4); every "not reproducible or not preserved" item of §5.4; depiction units (R11); the multiplicity reading (R15); the log state (R18); slow embeddings (R19); only seed and threads changed (R25); the backend is whatever `import rdkit` resolves to; the OIN-SMILES adapter deferred pending TJ's go.
3. **CHANGELOG `[0.6.0]`**: added (the adapters, the four codes, `formal_charges`, `ck-record/2`); changed (`model_copy(update={"charge": ...})` now checks `formal_charges`, R6; `PREFLIGHT_FAILED`'s allowed set grows by four, R22); deferred (OIN-SMILES).
4. **Living Master Plan working copy** (`docs/Living_Master_Plan.md`) and `docs/ROADMAP.md`: v0.6.0 done, OIN deferred. `docs/handoff/` untouched.
5. **Gate runs** through the lane: parts 1, 2 and 3 (recorded counts: part 2 gains `tests/test_formal_charges.py`'s tests and one skip, 7 in all), the live module with `CHEMKIT_REQUIRE_RDKIT_CHECK=1` and 0 skipped, the licence gate; `uv.lock` compared with `main`'s.
6. **Notes**: the mission's open follow-ups go to `missions/release-0.6.0/NOTES.md`.

## 3. Implementation Plan (Task List)

- [x] Version and pin (item 1).
- [x] README and CHANGELOG (items 2-3), checked line by line against mission §5.4 and the R-rows named.
- [x] Living Master Plan working copy (item 4).
- [x] Gate runs (item 5); part 3's wall time and RSS recorded; part 4 only if part 3 measures 30 s or more.
- [x] NOTES; `hypergraph_updater.py --from-diff`; write the proof with `hyper_spec.py proof`.

**Operating notes.** Every run goes through the host heavy-job lane. Stage explicit paths only. No push.

## 4. The Negative Space (Constraints)

- **DO NOT** export the adapter functions from `eta_chemkit` (D-5) or fill the `rdkit` or `oin` extra.
- **DO NOT** touch `docs/handoff/`, or write home paths or host names into the README.
- **DO NOT** edit any older test beyond the version pin.
- **DO NOT** push, tag or publish.

## Proof contract

- [ ] Parts 1, 2 and 3, the live module (`CHEMKIT_REQUIRE_RDKIT_CHECK=1`, 0 skipped) and the licence gate exit 0 through the lane, with counts, part 3's time (under 30 s) and RSS (under 300 MB) recorded; `uv.lock` matches `main`'s except ChemKit's own version.
- [ ] US8: `tests/test_adapters.py` is in part 3 and passes with no rdkit; part 2 shows 7 skips.
- [ ] US9: no `oin` file exists; the README, the CHANGELOG and the package docstring state the deferral.
- [ ] The README and CHANGELOG hold every item of items 2-3 (a checklist in the proof names the line of each).

## Source material

- `missions/release-0.6.0/SPEC.md` §3, §5.4, §5.5, §5.8, §8, and the R-rows named above.
- `README.md`, `CHANGELOG.md`, `docs/Living_Master_Plan.md`, `src/eta_chemkit/__init__.py`, `pyproject.toml`.
- `missions/release-0.5.0/slices/06-release/SPEC.md` (the per-release pattern).

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- OPR.0.6.0.1, OPR.0.6.0.2, OPR.0.6.0.3, OPR.0.6.0.4.
