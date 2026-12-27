---
id: OPR.0.1.0.2
slice: 02-core-primitives
mission: release-0.1.0
status: active
stage: wip
verified: "2026-12-27 against scaffold (hyper_scope slice create)"
created: "2026-12-27"
intent: "Build the value-semantics base (FrozenMap, FrozenModel), the registered error taxonomy and the element table that every later core module imports."
depends_on: [OPR.0.1.0.1]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: core
parent: eta_chemkit
hacf_touches: [src/eta_chemkit/core/frozen.py, src/eta_chemkit/core/errors.py, src/eta_chemkit/core/elements.py, tests/test_core_asset.py]
hacf_oracle: [[uv, run, pytest, tests/test_core_asset.py, "-q"]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Core primitives (frozen, errors, elements)

## Intent

Build the value-semantics base (`FrozenMap`, `FrozenModel`), the registered error taxonomy (`ErrorCode`, `ErrorPayload`, `ChemKitError`) and the element table that every later core module imports.

## Covers

US12

## 1. The Confidence Mandate

**Score: 9/10.** Contracts are fixed in mission §5.4 (`frozen.py`, `errors.py`, `elements.py`) and resolutions R2, R3, R7, R8, R15. Remaining verify-at-build points, each pinned by a test: Pydantic integration of `FrozenMap` (validate from any `Mapping`, serialise as a JSON object) and the `model_construct` override (R7 fallback: keep Pydantic's, document it as the unchecked trusted-data constructor, record it; the `model_copy` override is not optional).

## Mini-requirements

1. US12: `FrozenMap` is immutable (`__setitem__`, `__delitem__` absent or raise `TypeError`), copies its input, equals any `Mapping` with the same items, is hashable (hash of sorted items), round-trips through `pickle` and `copy.deepcopy`, and serialises in Pydantic as a plain `dict` / JSON object.
2. US12: `FrozenModel` (`frozen=True, extra="forbid", strict=True`) makes `model_copy(update=...)` re-validate and `model_construct(...)` validate (R7).
3. US12: `ErrorCode` holds the 16 members of mission §5.4 with literal values equal to their names; `ERROR_CODES` is their frozenset; `ErrorPayload` rejects an unknown `error_code` and a misspelt keyword and accepts an `ErrorCode` member or its string.
4. US12: `ChemKitError(payload)` or `ChemKitError(error_code=..., message=..., ...)` builds the payload; `args == (payload,)`; `str(err) == f"[{code}] {message}"`; it subclasses `Exception` and not `ValueError`; it survives `pickle`.
5. `elements.py` maps symbols and Z for 1-118 (IUPAC 2016 names for 113 Nh, 115 Mc, 117 Ts, 118 Og); `symbol_to_z`, `z_to_symbol`, `normalise_symbol` per mission §5.4, raising `INVALID_ELEMENT` for unknowns, `bool`, and Z outside 1-118.

## 3. Implementation Plan (Task List)

- [x] Write `src/eta_chemkit/core/frozen.py`: `FrozenMap` (generic `Mapping`, `__reduce__`, `__hash__`, `__eq__`, `__repr__`, Pydantic core schema via `__get_pydantic_core_schema__`) and `FrozenModel` with the two overrides.
- [x] Write `src/eta_chemkit/core/errors.py` per mission §5.4.
- [x] Write `src/eta_chemkit/core/elements.py`: a literal tuple of 118 symbols, index + 1 = Z, plus the three functions.
- [x] Add a section to `tests/test_core_asset.py` for this slice: FrozenMap semantics; FrozenModel overrides on a tiny test model; every ErrorCode value equals its name; the sorted code list pinned literally; ErrorPayload registry and extra-key rejection; JSON dump has all seven fields; `str(err)` prefix; pickle round trip of `ChemKitError`; `issubclass(ChemKitError, ValueError) is False`; element table length 118, spot checks (H=1, C=6, Cl=17, Og=118), `normalise_symbol("CL") == "Cl"`, `normalise_symbol("6") == "C"`, unknowns and `True` raise `INVALID_ELEMENT`.
- [x] Run the oracle; write the proof.

## 4. The Negative Space (Constraints)

- **DO NOT** use `MappingProxyType` for stored mappings (R2).
- **DO NOT** subclass `ValueError` or `AssertionError` for `ChemKitError` (D-2).
- **DO NOT** use `enum.auto()` for `ErrorCode` values (R15).
- **DO NOT** add masses, radii or any data table beyond symbols and Z (OPEN-2).
- **DO NOT** add codes beyond the 16 listed; later milestones extend the enum.
- **DO NOT** touch `pyproject.toml`, `uv.lock` or `src/eta_chemkit/__init__.py` (exports are slice 05).

## Proof contract

- [x] `uv run pytest tests/test_core_asset.py -q` exit 0, with the count of this slice's tests recorded.
- [x] Tests show `pickle`, `copy.deepcopy`, `hash` and `{x, copy}` one-element for `FrozenMap` and for a `FrozenModel` holding one.
- [x] Tests show `model_copy(update=<invalid>)` raises, and record whether the `model_construct` override held or the R7 fallback was taken.
- [x] Tests pin the sorted 16-code list and `value == name` for every member.
- [x] Tests show `pickle.loads(pickle.dumps(err)).payload == err.payload` and `str(err).startswith("[INVALID_ELEMENT]")`.
- [x] Tests show 118 elements, the IUPAC 2016 symbols for 113/115/117/118, and `INVALID_ELEMENT` for `"Xx"`, `0`, `119`, `True`.

## Source material

- `missions/release-0.1.0/SPEC.md` §5.1 (R2, R3, R7, R8, R15), §5.4 (`frozen.py`, `errors.py`, `elements.py`).
- Master Handoff §2 rule 5 (reserved codes).

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- OPR.0.1.0.1 (the synced environment)
