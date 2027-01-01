---
id: OPR.0.4.0.9
slice: 09-release
mission: release-0.4.0
status: active
stage: wip
verified: "2027-01-01 against scaffold (hyper_scope slice create)"
created: "2027-01-01"
intent: "Release v0.4.0: lazy top-level re-export of the seven validators names through a module __getattr__ with __version__ 0.4.0 (mission R18), the README with every limit, the CHANGELOG [0.4.0] entry stating R6's reinterpretation and R4's rule with T-1 and T-2 named, the Living Master Plan working-copy line, and ruff as a licence-checked dev dependency (R17)."
depends_on: [OPR.0.4.0.1, OPR.0.4.0.2, OPR.0.4.0.3, OPR.0.4.0.4, OPR.0.4.0.5, OPR.0.4.0.6, OPR.0.4.0.7]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: compiled
node_id: eta_chemkit
parent: null
hacf_touches: [src/eta_chemkit/__init__.py, tests/test_core_asset.py, tests/test_lazy_exports.py, README.md, CHANGELOG.md, docs/Living_Master_Plan.md, docs/ROADMAP.md, pyproject.toml, uv.lock, missions/release-0.4.0/NOTES.md]
hacf_oracle: [[uv, run, pytest, "-q"], [uv, run, pytest, tests/test_preflight_validator.py, tests/test_topology_diff.py, "-q"], [uv, run, python, "-I", tools/licence_gate.py]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Release v0.4.0

## Intent

Release v0.4.0. Add the lazy top-level re-export of the seven validators names through a module `__getattr__` (mission R18), so `import eta_chemkit` still does not import `geom`, and set `__version__ = "0.4.0"`. Add the README sections with every limit, the CHANGELOG `[0.4.0]` entry stating R6's reinterpretation and R4's rule with T-1/T-2 named, and the Living Master Plan working-copy line. Add ruff as a dev dependency, licence first (R17). Slice 07 ships if audited. Slice 08 ships if the lead keeps it, and the README records which.

## Covers

none: release packaging (R17, R18, documentation); every user story is delivered and proven by slices 01-08, and this slice only re-exports and documents them.

## 1. The Confidence Mandate

**Score: 9/10.** R18 fixes the export mechanism and the one test amendment. R6, R4, R5, R9, R12, R13, R3 and R8 fix what the documents must say, and R17 fixes ruff's licence procedure. The point short of 10 is ruff's bundled third-party notice. Its crates are unknown until read, and any entry outside the safe list stops the slice for TJ's letter (R17).

## Mini-requirements

1. **Preconditions.** Slices 01-07 are audited PASS, or slice 07 is dropped by the lead. The lead has ruled 08 in (audited PASS) or out. This slice does not depend on 08, and it proceeds whichever way 08 goes. If 07 is dropped, the release proceeds without it.
2. **Lazy exports** (R18) in `src/eta_chemkit/__init__.py`:
   - The top-level `__all__` gains `PROFILES`, `ValidationReport`, `preflight`, `diff_topology`, `TopologyDiffResult`, `TIERS` and `graph_key`.
   - A module `__getattr__(name)` imports `eta_chemkit.validators` on first access to one of those names and returns the attribute. Any other name raises `AttributeError` as usual. `__dir__` lists `__all__`.
   - No eager import of `validators` or `geom` is added, and `eta_chemkit.core.__all__` is unchanged.
   - `__version__ = "0.4.0"` (the hatch dynamic version).
3. **Test amendment** (R18, the only v0.3.1 test change): `tests/test_core_asset.py::test_public_exports_match_on_both_levels`.
   - `core.__all__` is compared with the old twelve names.
   - `eta_chemkit.__all__` is compared with the old twelve plus the seven.
   - `__version__ == "0.4.0"`.
   - `test_geom_transforms.py::test_geom_package_exports_and_is_not_imported_by_the_top_level` stays unchanged and passes.
   - A new test asserts in a subprocess that `import eta_chemkit` leaves `eta_chemkit.geom` and `eta_chemkit.validators` out of `sys.modules`, that each of the seven names resolves to the `validators` object (`is`), and that an unknown name raises `AttributeError`.
   - Any other v0.3.1 test that changes is a stop, reported to the lead.
   - The installed-metadata version test (M9) passes after the environment resyncs, with no edit.
4. **README** (`README.md`):
   - A v0.4.0 feature section listing the seven public names, the behaviour (two tiers, the three profiles, the three diff tiers, `graph_key`'s `ck1:` format, `bonds`/`rule`/`scale`), and when each new code is emitted, including `VDW_CLASH` and `STEREO_INVERTED` if their slices are dropped.
   - The tuple-vs-list deviation (§5.4).
   - Reordering `after` with `result.permutation` (R16).
   - **Limits:**
     - R12: H-transfer TS guesses need a caller `active_bond_range` such as `(1.10, 2.60)`.
     - R13: the inferred M–L edge flicker, the 1.77 Å C···C note, and `bonds="asset"` for organometallics.
     - R9: the key is of the chosen graph, so inferred and supplied bonds may give different keys.
     - R5: draw nitro charge-separated under `bonds="asset"`. The valence table's provenance string.
     - R6: the methyl reinterpretation, T-1.
     - R4: heavy atoms never move at equal element order, T-2.
     - R3: if 07 is dropped, "inversion is not detected".
     - US15: if 08 is dropped, the handoff's vdW clause is unmet.
   - Status, Roadmap (v0.4.0 to Built) and References (McKay & Piperno 2014, and the vdW source if 08 ships).
5. **CHANGELOG** `[0.4.0] - <release date>`: Added, Changed (M3's `TypeError`, the `(quantity, source)` loader), Notes stating R6's reinterpretation and R4's rule plainly with T-1 and T-2 named as TJ's to confirm, Known limitations (as item 4), and Data licence (`python3 .agents/scripts/hyper_data.py release-lines` output).
6. **Living Master Plan**: in the working copy `docs/Living_Master_Plan.md`, tick the `v0.4.0` line with a parenthetical in the v0.3.0 line's style (slices audited, mission `release-0.4.0`, 07/08 in or out, unreleased and not pushed). `docs/handoff/` is never touched.
7. **ruff** (R17), in this order:
   - Resolve its version without installing. Read its `License-Expression`/`License` field and its LICENSE file, including the bundled third-party notice for the crates in its wheel, before anything else.
   - Record package, version, licence and how each was read in the proof.
   - Any notice entry outside the safe list stops the slice, and the lead asks TJ by letter.
   - Then add it to `[dependency-groups] dev`, relock, and run the licence gate with an unchanged allow-list.
   - Run `ruff check` on the files this mission touched and fix what it reports. Reports in other files go to `missions/release-0.4.0/NOTES.md`.

## 3. Implementation Plan (Task List)

- [ ] Confirm the preconditions (item 1) from the ledger and the slice proofs.
- [ ] Failing tests: the R18 amendment and the new lazy-export test (item 3) through the lane; record which fail.
- [ ] Lazy `__getattr__`, `__all__` and `__version__` (item 2).
- [ ] ruff licence first, then the dependency, the lock, the gate and `ruff check` (item 7). Stop on a non-safe notice entry.
- [ ] README, CHANGELOG and the Living Master Plan (items 4-6).
- [ ] The whole suite, the handoff's acceptance command and the licence gate through the lane; ledger update (`eta_chemkit`) via `hyper_ledger.py` and `hypergraph_updater.py --from-diff`; write the proof with `hyper_spec.py proof`.

**Operating notes.** Run every test and timing through the host heavy-job lane (`hacf-host.py job run`; the standing grant covers measured runs under 60 s and 300 MB). Write each proof item with `python3 .agents/scripts/hyper_spec.py proof`, never by hand: v0.3.1's close lint failed on hand-written proofs. Stage explicit paths only.

## 4. The Negative Space (Constraints)

- **DO NOT** import `validators` or `geom` eagerly at `import eta_chemkit`, or add names to `eta_chemkit.core.__all__` (R18).
- **DO NOT** amend any v0.3.1 test but `test_public_exports_match_on_both_levels`.
- **DO NOT** read ruff's code before its licence and bundled notice are confirmed safe, or widen the licence gate's allow-list.
- **DO NOT** edit `docs/handoff/`, put home paths or hostnames in tracked files, tag, push or publish (TJ's go only).
- **DO NOT** wait on slice 08, or describe a dropped slice's feature as shipped.
- **DO NOT** run anything outside the lane.

## Proof contract

- [ ] The amended and new tests fail before the change (recorded); then `uv run pytest -q` (whole suite), `uv run pytest tests/test_preflight_validator.py tests/test_topology_diff.py -q` (the handoff's acceptance command) and the licence gate exit 0 through the lane. `git diff c42d96b -- tests/` shows only R18's two amendments to v0.3.1 tests.
- [ ] A subprocess shows `eta_chemkit.geom` and `eta_chemkit.validators` absent after `import eta_chemkit`. The seven names resolve lazily, and `eta_chemkit.__version__ == "0.4.0"`.
- [ ] ruff's licence record (version, licence field, LICENSE, the bundled notice's entries, how read) is in the proof. The gate's allow-list is unchanged, and `ruff check` on the mission's files exits 0.
- [ ] The README, CHANGELOG `[0.4.0]` and Living Master Plan lines exist with every item-4 limit, R6 and R4 with T-1 and T-2, and 07/08 recorded as in or out.

## Source material

- `missions/release-0.4.0/SPEC.md` §3, §5.1 R3-R6, R9, R12, R13, R16-R18; §5.3 item 9; §5.4; §8.
- `src/eta_chemkit/__init__.py`, `tests/test_core_asset.py`, `tests/test_geom_transforms.py`, `README.md`, `CHANGELOG.md`, `docs/Living_Master_Plan.md`, `pyproject.toml`, `tools/licence_gate.py`, `docs/handoff/v0.4.0.md` (read only).

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- OPR.0.4.0.1 through OPR.0.4.0.7 (07 may be dropped by the lead; then the release proceeds without it). Not OPR.0.4.0.8: the lead rules it in or out.
