---
id: OPR.0.7.0.4
slice: 04-lazy-core
mission: release-0.7.0
status: active
stage: wip
verified: "2027-01-01 against scaffold (hyper_scope slice create)"
created: "2027-01-01"
intent: "Make the 12 core names of eta_chemkit/__init__.py lazy through the existing _LAZY seam (Q-2 A) with mission R9's amendments, so import eta_chemkit loads no numpy, pydantic or eta_chemkit.core while every public name resolves to the same object."
depends_on: []
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: compiled
node_id: eta_chemkit
parent: null
hacf_touches: [src/eta_chemkit/__init__.py, tests/test_lazy_exports.py, pyproject.toml]
hacf_oracle: [[timeout, "-s", KILL, "120", /usr/bin/time, "-v", uv, run, pytest, tests/test_geom_transforms.py, tests/test_geom_graph.py, tests/test_zmatrix_ring_scan.py, "-q"], [timeout, "-s", KILL, "120", /usr/bin/time, "-v", uv, run, pytest, tests/test_bond_rules.py, tests/test_bond_rules_tsopt.py, tests/test_core_asset.py, tests/test_core_elements.py, tests/test_element_data_quantities.py, tests/test_formal_charges.py, tests/test_graph_key.py, tests/test_isomorphism.py, tests/test_lazy_exports.py, tests/test_licence_gate.py, tests/test_preflight_valence.py, tests/test_preflight_validator.py, tests/test_scan_fixtures.py, tests/test_topology_diff.py, tests/test_topology_stereo.py, tests/rdkit_check, "-q"], [timeout, "-s", KILL, "120", /usr/bin/time, "-v", uv, run, pytest, tests/test_records.py, tests/test_runner_contract.py, tests/test_runners.py, tests/test_adapters.py, "-q"], [uv, run, python, "-I", tools/licence_gate.py]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Lazy core for `import eta_chemkit`

## Intent

Make the 12 core names of `eta_chemkit/__init__.py` lazy through the existing `_LAZY` seam (Q-2 A) with mission R9's amendments (a lazy `core` submodule entry, cached resolution, a `TYPE_CHECKING` import block), so `import eta_chemkit` loads no numpy, pydantic or `eta_chemkit.core` while every public name resolves to the same object.

## Covers

US3

## 1. The Confidence Mandate

**Score: 9/10.** ADR-0040's `_LAZY` pattern already exists in the file; R9 names every amendment and test; the tests at `tests/test_geom_transforms.py:1196` and `tests/test_bond_rules.py:577` that read `eta_chemkit.core` as an attribute keep working through the `core` entry. The point short of 10 is hidden eager imports: a module that imports `eta_chemkit` and relies on `core` being loaded as a side effect, found only by running parts 1-3; such a failure is a stop for the lead, not a test edit.

## Mini-requirements

1. **`_LAZY`**: the 12 core names map to `"eta_chemkit.core"`; a `"core"` entry resolves the submodule `eta_chemkit.core` itself. `__getattr__` stores each resolved object in `globals()` so later access is a plain global lookup. An unknown name still raises `AttributeError` as today.
2. **`if TYPE_CHECKING:`** block importing every lazy name (core and the existing lazy ones) from its defining module, for type checkers and ruff; no run-time import. (Slice 02 restyles this file later; it adds no ignore the block makes unnecessary.)
3. `__all__`, `__dir__`, eager `__version__` and `from eta_chemkit import X` behave as today.
4. **Tests** in `tests/test_lazy_exports.py` (additions only): in a subprocess, `import eta_chemkit` leaves `numpy`, `pydantic` and `eta_chemkit.core` out of `sys.modules`; each of the 12 names is the identical object to `eta_chemkit.core.<module>.<name>`; `eta_chemkit.core` is reachable as an attribute after a bare `import eta_chemkit`; after first access the name is in `vars(eta_chemkit)`; a top-level model instance pickles and unpickles equal, and `isinstance` holds across `eta_chemkit.ChemicalAsset` and `eta_chemkit.core.asset.ChemicalAsset`.
5. **CHANGELOG note** (draft text for slice 10, in this slice's proof): an import fault in `core` now surfaces at first attribute access, not at `import eta_chemkit`.

## 3. Implementation Plan (Task List)

- [ ] Write the item 4 tests; run through the lane and record which fail.
- [ ] Change `eta_chemkit/__init__.py` (items 1-3).
- [ ] Run parts 1, 2 and 3 through the lane; the licence gate.
- [ ] `hypergraph_updater.py --from-diff`; write the proof with `hyper_spec.py proof`.

**Operating notes.** Every test run goes through the host heavy-job lane under `timeout -s KILL 120 /usr/bin/time -v`. ruff is not installed until slice 01 runs after slice 09 (mission R22), so the pre-commit hook's "ruff not found" skip is expected; slice 02 restyles this slice's files later. Stage explicit paths only. No push.

## 4. The Negative Space (Constraints)

- **DO NOT** change any name in `__all__`, any module under `core/`, or any older test (additions in `tests/test_lazy_exports.py` only).
- **DO NOT** add `py.typed`.
- **DO NOT** add a ruff ignore.
- **DO NOT** use `git commit --no-verify`.

## Proof contract

- [ ] US3: the new tests fail before the change (recorded), then pass: no numpy, pydantic or `eta_chemkit.core` after `import eta_chemkit`; same objects for all 12 names; `eta_chemkit.core` reachable; caching; pickling and `isinstance`.
- [ ] Parts 1, 2 and 3 pass through the lane with their v0.6.0 counts plus the new tests; the licence gate exits 0.
- [ ] The CHANGELOG sentence for slice 10 is in the proof.

## Source material

- `missions/release-0.7.0/SPEC.md` §2 (Q-2 A), R9, §5.9.
- `src/eta_chemkit/__init__.py` (ADR-0040's `_LAZY`), `tests/test_lazy_exports.py`.

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- None (replan R22: the first slice to run; the ruff slices 01-03 now run after slice 09).
