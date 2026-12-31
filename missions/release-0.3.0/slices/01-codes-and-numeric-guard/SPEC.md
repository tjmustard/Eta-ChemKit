---
id: OPR.0.3.0.1
slice: 01-codes-and-numeric-guard
mission: release-0.3.0
status: active
stage: wip
verified: "2026-12-30 against scaffold (hyper_scope slice create)"
created: "2026-12-30"
intent: "Add v0.3.0's six error codes and fix C-3 at its root: numeric_guard stops trapping underflow and the measures use scaled norms, so a sub-MIN_ARM_LENGTH arm raises DEGENERATE_GEOMETRY even when its components underflow."
depends_on: []
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: errors
parent: core
hacf_touches: [src/eta_chemkit/core/errors.py, src/eta_chemkit/geom/_checks.py, src/eta_chemkit/geom/transforms.py, tests/test_core_asset.py, tests/test_geom_transforms.py]
hacf_oracle: [[uv, run, pytest, tests/test_core_asset.py, tests/test_core_elements.py, tests/test_geom_transforms.py, "-q"]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Six error codes and the underflow-safe numeric guard (C-3)

## Intent

Add v0.3.0's six error codes and fix C-3 at its root: `numeric_guard` stops trapping underflow and the measures use scaled norms, so a sub-`MIN_ARM_LENGTH` arm raises `DEGENERATE_GEOMETRY` even when its components underflow, with every v0.2.0 test unchanged.

## Covers

US10

## 1. The Confidence Mandate

**Score: 9/10.** Both changes are small and fully specified (mission R11, R13). The only behaviour change is for inputs whose arithmetic underflows; the unchanged v0.2.0 suite is the proof that nothing else moved.

## Mini-requirements

1. US10 (mission R13): append to `ErrorCode` in `src/eta_chemkit/core/errors.py`, under a `# v0.3.0` comment, in this order: `INVALID_ZMATRIX`, `NO_CUTTABLE_BOND`, `INVALID_SCAN_DEFINITION`, `RING_CLOSURE_STRAIN`, `CUT_BOND_FALLBACK`, `ISOLATED_ATOM`, each value equal to its name. `len(ErrorCode) == 28`; the pinned list in `tests/test_core_asset.py` is extended to match (the test that today asserts 22).
2. US10 (mission R11): `numeric_guard()` in `src/eta_chemkit/geom/_checks.py` uses `np.errstate(over="raise", invalid="raise", divide="raise", under="ignore")`; its docstring says underflow is not a fault. A `FloatingPointError` still becomes `INVALID_GEOMETRY_INPUT` ("numeric overflow or invalid operation").
3. US10: a private helper `_scaled_norm(u)` in `geom/transforms.py` returns `m · ‖u/m‖` with `m = max|u|`, and `0.0` when `m == 0`. `measure_distance` returns `_scaled_norm(x_j − x_i)`; `measure_angle` and `measure_dihedral` compute every arm length with it before the `< MIN_ARM_LENGTH` test. The dihedral sine test keeps v0.2.0's formula (`‖b1 × b2‖ / (‖b1‖‖b2‖)` and the same for `b2, b3`), computed on arms each divided by its own scaled norm. No other formula, constant or message changes.
4. US10 pins (new tests in `tests/test_geom_transforms.py`): with atoms `p0=(0,0,0)`, `p1=(1e-160,0,0)`, `p2=(0,1e-160,0)`, `p3=(1e-160,1e-160,0)` (plus any carbon atoms the asset needs to be valid; symbols `C`): `measure_angle(p1,p0,p2)` and `measure_dihedral(p1,p0,p2,p3)` raise `DEGENERATE_GEOMETRY`; `measure_distance(p0,p1)` returns `1e-160` within relative `1e-12`, with no error and no warning. Overflow (v0.2.0's `translate` by `(1e308,0,0)` on an atom at `1e308`) still raises `INVALID_GEOMETRY_INPUT`.
5. Every existing test in `tests/test_core_asset.py`, `tests/test_core_elements.py`, `tests/test_geom_transforms.py` and `tests/test_licence_gate.py` passes with no edit other than the two pinned counts of item 1 and the new tests.

## 3. Implementation Plan (Task List)

- [x] Add the six codes to `core/errors.py`; update the pinned code list and count.
- [x] Change `numeric_guard` to ignore underflow only.
- [x] Add `_scaled_norm` to `transforms.py` and use it in the three measures as item 3 says.
- [x] Add the US10 pin tests.
- [x] Record the ledger change for `errors`, `transforms` and `geom` (`hypergraph_updater.py` per the execute skill); no new node.
- [x] Run the oracle through the host heavy-job lane; write the proof, including the unchanged-test evidence (the count of v0.2.0 tests before and after).

## 4. The Negative Space (Constraints)

- **DO NOT** silence overflow, invalid or divide faults, or add a global warning filter.
- **DO NOT** change `MIN_ARM_LENGTH`, `DIHEDRAL_MIN_SIN`, any measure formula beyond the norms, or any error message text.
- **DO NOT** edit any existing assertion except the two pinned counts.
- **DO NOT** add a dependency, touch `pyproject.toml` or `uv.lock`, edit `docs/handoff/`, or push.
- **DO NOT** run tests outside the host heavy-job lane.

## Proof contract

- [x] `uv run pytest -q` exits 0 through the host lane; counts recorded, and the v0.2.0 test count is unchanged apart from the new tests.
- [x] Tests pin `len(ErrorCode) == 28` and the six names and values.
- [x] Tests show the 1e-160 angle and dihedral raising `DEGENERATE_GEOMETRY`, the 1e-160 distance returned within relative `1e-12`, and overflow still raising `INVALID_GEOMETRY_INPUT`.

## Source material

- `missions/release-0.3.0/SPEC.md` §5.1 R11, R13; US10.
- `missions/release-0.2.0/NOTES.md` (the C-3 spec-conflict entry).
- `src/eta_chemkit/geom/_checks.py` (`numeric_guard`), `src/eta_chemkit/geom/transforms.py` (measures), `src/eta_chemkit/core/errors.py`.

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- None (first slice; base is v0.2.0 at `741d750`).
