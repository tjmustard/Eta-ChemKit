---
id: OPR.0.5.0.6
slice: 06-release
mission: release-0.5.0
status: active
stage: wip
verified: "2027-01-01 against scaffold (hyper_scope slice create)"
created: "2027-01-01"
intent: "Release v0.5.0: lazy top-level export of the new names through a name-to-module _LAZY map (R23), __version__ 0.5.0, the README and CHANGELOG with every limit the mission names, the Living Master Plan working copy, and suite part 3 measured through the lane."
depends_on: [OPR.0.5.0.1, OPR.0.5.0.2, OPR.0.5.0.3, OPR.0.5.0.4]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: eta_chemkit
parent: null
hacf_touches: [src/eta_chemkit/__init__.py, tests/test_lazy_exports.py, README.md, CHANGELOG.md, docs/Living_Master_Plan.md, docs/ROADMAP.md, pyproject.toml, uv.lock, missions/release-0.5.0/NOTES.md]
hacf_oracle: [[uv, run, pytest, "-q"], [uv, run, pytest, tests/test_runners.py, "-q"], [uv, run, python, "-I", tools/licence_gate.py]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Release v0.5.0

## Intent

Release v0.5.0: the seven new names exported lazily through a name-to-module `_LAZY` map (mission R23), `__version__ = "0.5.0"`, the README and CHANGELOG `[0.5.0]` with every limit the mission names, the Living Master Plan working copy, and suite part 3 measured through the lane.

## Covers

US11, US12

## 1. The Confidence Mandate

**Score: 9/10.** Mission R18, R23 and §3 fix the exports, the suite parts and what the documents must say; v0.4.0's release slice is the pattern. The point short of 10 is whether slice 05 ships: the lead decides, and the README and CHANGELOG record whichever way Q-1 went.

## Mini-requirements

1. **Exports** (R23): `_LAZY` in `src/eta_chemkit/__init__.py` becomes a name → module map; the existing seven `validators` names keep resolving to `validators`. The new names are `CalculationRecord`, `append_jsonl` and `read_jsonl` from `eta_chemkit.logging`, and `XtbRunner`, `PyscfRunner`, `MaceRunner` and `UmaRunner` from `eta_chemkit.runners` (the last two only if slice 05 shipped). They are added to `__all__`. `"logging"` and `"runners"` are not in `__all__`. `__version__ = "0.5.0"` (and `pyproject.toml`'s version, if it carries one).
2. **Tests** (`tests/test_lazy_exports.py`, a new test, with the existing `NAMES` loop untouched): after `import eta_chemkit` in a subprocess, none of `eta_chemkit.runners`, `eta_chemkit.logging`, `eta_chemkit.validators`, `eta_chemkit.geom` is in `sys.modules`; each new name resolves to its module's object; `"logging" not in eta_chemkit.__all__`; `eta_chemkit.logging is not logging` after both are imported.
3. **README**: each runner's tasks and arguments, the location precedence (R6), CPU only, ChemKit downloads nothing and the model must be a local file (R5), engine caches are the user's (R8), the fail-closed rule (R3) and "documented, not measured" formats (Q-3 A), every record field that can carry a local path (R10), records as local logs that embed both assets, the unbounded stdout and stderr files (R14), the diff outside the timeout with inferred bonds (R21), `ck-record/1` and the strict reader (R13), the POSIX-only scope, and Q-1's outcome.
4. **CHANGELOG `[0.5.0]`**: Added (the two packages, the runners shipped, the five codes, `PREFLIGHT_FAILED`); Changed (the R2 pins, with their reason); Notes (Popen and the process group in place of the handoff's `subprocess.run`, with the reason from R4; Q-1's outcome; Q-3 A; R5).
5. **Living Master Plan working copy** (`docs/Living_Master_Plan.md`): v0.5.0 marked delivered with the runner contract's decisions, and the open items (Q-3 B, RT-05's override and Q-1 if still open) listed. The handoff copy is not touched.
6. **Suite** (R18): part 1, part 2 (the exact command from slice 01's proof, with the new lazy-export test counted and named) and part 3 (`tests/test_records.py tests/test_runner_contract.py tests/test_runners.py`) each through the lane, with wall time and RSS recorded; part 3 under 30 s and 300 MB. The handoff's `uv run pytest tests/test_runners.py` on its own.
7. **Licence**: `tools/licence_gate.py` exits 0; `git diff <mission base> -- pyproject.toml uv.lock` shows no dependency change. The proof states that v0.5.0 adds no package, so no new bundled SBOM exists to read; follow-up (a) stays with v0.9.0.

## 3. Implementation Plan (Task List)

- [x] The new lazy-export test, failing first (recorded).
- [x] `_LAZY` map, `__all__`, `__version__` (item 1).
- [x] README, CHANGELOG and the Living Master Plan working copy (items 3-5).
- [x] Parts 1-3, the handoff's command and the licence gate through the lane; the dependency diff; ledger (`eta_chemkit`) via `hyper_ledger.py` and `hypergraph_updater.py --from-diff`; proof via `hyper_spec.py proof`.

**Operating notes.** Every test through the host lane. Proof items through `hyper_spec.py proof`. Explicit paths only.

## 4. The Negative Space (Constraints)

- **DO NOT** change the existing `NAMES` loop or any other existing assertion in `tests/test_lazy_exports.py`.
- **DO NOT** edit anything under `docs/handoff/`.
- **DO NOT** export a slice-05 name if the lead dropped slice 05.
- **DO NOT** add a dependency, or put a home path, host name or real model name in the README.
- **DO NOT** push or tag; the release is TJ's.

## Proof contract

- [ ] The new test fails first (recorded); then parts 1, 2 and 3 and `uv run pytest tests/test_runners.py` exit 0 through the lane, with part 3 under 30 s and 300 MB (wall time and RSS recorded).
- [ ] US12: `__version__ == "0.5.0"`; `import eta_chemkit` loads none of `runners`, `logging`, `validators`, `geom`; the new names resolve; `"logging"` is not in `__all__`.
- [ ] US12: the README and CHANGELOG state every item in 3-4, including Q-1's outcome.
- [ ] US11: no test needs an engine; `tools/licence_gate.py` exits 0; `pyproject.toml` and `uv.lock` show no dependency change, and the SBOM note is recorded.

## Source material

- `missions/release-0.5.0/SPEC.md` §3, §8, R2, R3, R5, R6, R8, R10, R13, R14, R18, R21, R23; US11, US12.
- `docs/handoff/v0.5.0.md`; `missions/release-0.4.0/slices/09-release/SPEC.md` (pattern); `src/eta_chemkit/__init__.py`; `tests/test_lazy_exports.py`.

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- OPR.0.5.0.1 to OPR.0.5.0.4. Slice 05 if the lead keeps it (sequencing, not a `depends_on`).
