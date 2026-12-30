---
id: OPR.0.2.0.1
slice: 01-errors-and-input-rules
mission: release-0.2.0
status: active
stage: wip
verified: "2026-12-29 against scaffold (hyper_scope slice create)"
created: "2026-12-29"
intent: "Register the six v0.2.0 error codes, fix C-1 without changing what read_xyz accepts, and build geom/_checks.py, the one index rule, input rule and numeric guard every geom function uses."
depends_on: []
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: core
parent: eta_chemkit
hacf_touches: [src/eta_chemkit/core/errors.py, src/eta_chemkit/core/elements.py, src/eta_chemkit/geom/__init__.py, src/eta_chemkit/geom/_checks.py, tests/test_core_asset.py, tests/test_core_elements.py, tests/test_geom_transforms.py]
hacf_oracle: [[uv, run, pytest, tests/test_core_asset.py, tests/test_core_elements.py, tests/test_geom_transforms.py, "-q"]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Error codes, C-1 and the shared geom input rules

## Intent

Register the six v0.2.0 error codes, fix C-1 in `normalise_symbol` without changing what `read_xyz` accepts, and build `geom/_checks.py`: the one index rule, input rule and numeric guard every later `geom` function uses.

## Covers

US8

## 1. The Confidence Mandate

**Score: 9/10.** Every rule is written out below (mission R7, R10, R12, R13, R14a). No data is needed. The remaining risk is only that a later slice finds a case these helpers do not cover; it then extends `_checks.py` under the same rules, it does not add a local variant.

## Mini-requirements

1. US8: `ErrorCode` (in `src/eta_chemkit/core/errors.py`) gains, appended with literal values equal to their names: `INVALID_ATOM_INDEX`, `INVALID_GEOMETRY_INPUT`, `DEGENERATE_GEOMETRY`, `MISSING_ELEMENT_DATA`, `CORE_MISMATCH`, `INVALID_ELEMENT_DATA`. The enum then has 22 members; the pinned sorted code list in `tests/test_core_asset.py` is updated to exactly those 22.
2. US8 (C-1): `normalise_symbol` strips surrounding whitespace; if the result is non-empty ASCII digits, it strips leading zeros (an all-zero string becomes `"0"`), and if more than three digits remain it raises `INVALID_ELEMENT` before calling `int()`. Pinned: `normalise_symbol('1'*5000)` and `normalise_symbol('0'*5000 + '1'*5000)` raise `INVALID_ELEMENT`; `normalise_symbol('0006') == 'C'`; `normalise_symbol('6') == 'C'`; `normalise_symbol('0')` and `normalise_symbol('000')` raise `INVALID_ELEMENT` (Z 0); `read_xyz` of a one-atom file whose symbol column is `0006` gives an asset with symbol `C`.
3. **Index rule** — `_checks.check_indices(indices, n, *, name, allow_none=True) -> tuple[int, ...] | None`: an index is a Python `int` or a numpy integer, never `bool` or `numpy.bool_`; `0 <= i < n` (`-1` is rejected, not wrapped); no repeats; an explicitly given sequence must be non-empty; `None` returns `None` (all atoms). Each violation raises `ChemKitError` `INVALID_ATOM_INDEX` with `offending_atom_indices` set to the offending values where they are integers. Checks run in this order: type, range, repeats, emptiness. A single-index helper `check_index(i, n, *, name)` applies the same type and range rule, and `check_distinct(*indices)` raises `INVALID_ATOM_INDEX` on a repeat among measure indices.
4. **Input rule** — `_checks.as_real_array(x, shape, *, name) -> np.ndarray` (a new `float64` array, never a view of the caller's data): `numpy.asarray(x)`; dtype kind must be `i`, `u` or `f` (so `bool`, complex, object, string arrays are rejected); shape exactly `shape`, where `shape` may give `-1` for "any `n >= 1`" (an `(0, 3)` coordinate array is rejected); every value finite. `_checks.as_nonzero_direction(x, size, *, name)` applies `as_real_array`, then divides by the largest absolute component before taking the norm, and rejects the input unless that component is finite and `> 0` (so `(1e-200, 0, 0, 0)` and `(1e200, 0, 0, 0)` normalise cleanly, and `(0, 0, 0)` is rejected); it returns the unit vector. `_checks.as_real_scalar(x, *, name, positive=False)`: an `int`, `float`, numpy integer or numpy floating value, not `bool` or `numpy.bool_`, finite, and `> 0` when `positive`. `_checks.as_asset(x, *, name)`: rejects anything that is not a `ChemicalAsset`. Every violation raises `INVALID_GEOMETRY_INPUT` with a message naming the argument.
5. **Numeric guard** — `_checks.numeric_guard()`: a context manager that enters `numpy.errstate(all="raise")` and converts a `FloatingPointError` raised inside it to `ChemKitError` `INVALID_GEOMETRY_INPUT` ("numeric overflow or invalid operation"); `_checks.require_finite(arr, *, name)` raises the same code (never `NON_FINITE_COORDINATE`) when a computed result is not finite.
6. **Check order (documented in the `_checks.py` module docstring, used by slices 02-05):** (1) asset or coordinate arguments, in signature order; (2) each index argument in signature order (type, range, repeats, emptiness); (3) other array and scalar arguments, in signature order; (4) cross-argument lengths (`LENGTH_MISMATCH`); (5) pair count; (6) `CORE_MISMATCH`; (7) element data (`MISSING_ELEMENT_DATA`); (8) numeric degeneracy.
7. `src/eta_chemkit/geom/__init__.py` exists with a module docstring and an empty `__all__` (slices 02-05 add exports). `import eta_chemkit` does not import `eta_chemkit.geom`.

## 3. Implementation Plan (Task List)

- [x] Append the six codes to `ErrorCode`; update the pinned 22-code list in `tests/test_core_asset.py`.
- [x] Fix `normalise_symbol` per mini-requirement 2.
- [x] Create `tests/test_core_elements.py` with `pytestmark = pytest.mark.filterwarnings("error")` and the C-1 tests (direct and through `read_xyz`).
- [x] Write `src/eta_chemkit/geom/__init__.py` and `src/eta_chemkit/geom/_checks.py` per mini-requirements 3-7.
- [x] Create `tests/test_geom_transforms.py` with `pytestmark = pytest.mark.filterwarnings("error")` and a section for `_checks`: each index fault (`True`, `numpy.bool_(True)`, `1.0`, `-1`, `n`, a repeat, `[]`), each array fault (`bool` array, complex, object `[Decimal(1), 0, 0]`, string, wrong shape, `(0, 3)`, `nan`, `inf`), the tiny and huge direction vectors (normalised, unit length within `1e-15`), the zero vector, each scalar fault (`True`, `nan`, `inf`, `"1"`, `0` with `positive=True`), the guard converting an overflow (`numpy.float64(1e308) * 10` inside it) to `INVALID_GEOMETRY_INPUT`, a non-asset to `as_asset`, and a returned array that is not a view of the input.
- [x] Record the ledger nodes `frozen`, `errors`, `elements` (Atomic, `--parent core`) with `hyper_ledger.py ensure-node`, with files and edges `errors → frozen`, `elements → errors`, `asset → elements`, `io_xyz → elements` (C-2); then run `hypergraph_updater.py` as the execute skill says.
- [x] Run the oracle and the whole suite; write the proof.

## 4. The Negative Space (Constraints)

- **DO NOT** add element data, `covalent_radius`, or any CSV (slice 04).
- **DO NOT** add codes beyond the six listed, or reuse `NON_FINITE_COORDINATE` for computed overflow.
- **DO NOT** change `normalise_symbol`'s result for any input v0.1.0 accepted (leading zeros included).
- **DO NOT** add a global `filterwarnings` to `pyproject.toml`; scope it per test file.
- **DO NOT** export anything from top-level `eta_chemkit` or `eta_chemkit.core` in this slice.
- **DO NOT** copy code from Eta-RxnCat or Eta-TSOpt without naming repository, path and commit in the commit message and module header.
- **DO NOT** add a dependency, touch `pyproject.toml` or `uv.lock`, edit `docs/handoff/`, or push.

## Proof contract

- [ ] `uv run pytest tests/test_core_asset.py tests/test_core_elements.py tests/test_geom_transforms.py -q` exits 0, and `uv run pytest -q` exits 0; counts recorded.
- [ ] A test pins the sorted 22-code list and `value == name` for every member.
- [ ] Tests show C-1 fixed (`'1'*5000` → `INVALID_ELEMENT`) and `'0006'` → `C`, directly and through `read_xyz`.
- [ ] Tests show every index, array, direction, scalar and guard case of the task list raising the named code, and no warning escaping.
- [ ] `python3 .agents/scripts/hyper_ledger.py show` lists `frozen`, `errors`, `elements` with the C-2 edges.

## Source material

- `missions/release-0.2.0/SPEC.md` §5.1 R7, R10, R12, R13, R14a; §5.2.
- `src/eta_chemkit/core/errors.py`, `elements.py`, `io_xyz.py` (lines 29, 175-187); `tests/test_core_asset.py` (the pinned code list).
- `missions/release-0.1.0/NOTES.md` (C-1, C-2 as recorded).

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- None within this mission; builds on the audited v0.1.0 code. The builder cuts `feature/v0.2.0-rigid-geometry` at this slice (lead's note).
