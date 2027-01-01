---
id: OPR.0.3.1.3
slice: 03-bond-rule-api
mission: release-0.3.1
status: active
stage: wip
verified: "2027-01-01 against scaffold (hyper_scope slice create)"
created: "2027-01-01"
intent: "Add BondRule, the read-only BOND_RULES registry and infer_bonds(asset, scale=None, *, rule='cordero_scaled') to eta_chemkit.geom, with cordero_scaled proven bit-identical to v0.3.0 by a frozen oracle and pyykko_scaled proven equal to Eta-TSOpt's _graph by an attributed oracle."
depends_on: [OPR.0.3.1.2]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: compiled
node_id: mapping
parent: geom
hacf_touches: [src/eta_chemkit/geom/mapping.py, src/eta_chemkit/geom/__init__.py, tests/test_bond_rules.py, tests/test_bond_rules_tsopt.py, tests/_bond_sets.py, tests/oracles/chemkit_v030_infer_bonds.py, tests/oracles/tsopt_covalent_graph.py, tests/test_geom_transforms.py]
hacf_oracle: [[uv, run, pytest, tests/test_bond_rules.py, tests/test_bond_rules_tsopt.py, tests/test_geom_transforms.py, "-q"], [uv, run, python, "-I", tools/licence_gate.py]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Bond rule API with cordero_scaled and pyykko_scaled

## Intent

Add `BondRule`, the read-only `BOND_RULES` registry and `infer_bonds(asset, scale=None, *, rule="cordero_scaled")` to `eta_chemkit.geom`, with `cordero_scaled` proven bit-identical to v0.3.0 by a frozen oracle and `pyykko_scaled` proven equal to Eta-TSOpt's `_graph` by an attributed oracle (mission R4, R5, R7, R9).

## Covers

US1, US4, US6, US7

## 1. The Confidence Mandate

**Score: 9/10.** Both rules are one comparison each, whose form and arithmetic order R4 and R9 fix, and both oracles are verbatim code at pinned commits. The point short of 10: the R9 boundary pair needs an ulp search, which the test asserts as a precondition rather than assuming.

## Mini-requirements

1. **Oracles.**
   - `tests/oracles/chemkit_v030_infer_bonds.py`: v0.3.0's `infer_bonds` body from `git show 4274c03:src/eta_chemkit/geom/mapping.py`, made standalone (same arithmetic, same block size; it takes a radius callable), with a header naming the commit.
   - `tests/oracles/tsopt_covalent_graph.py`: a verbatim copy of `_graph`/`covalent_graph` from eta-tsopt `56a8b81:src/eta_tsopt/library/matcher.py`, using slice 02's `tests/oracles/tsopt_radii.py`, with the header of slice 02 item 1.
2. **Sets.** `tests/_bond_sets.py` implements mission R5 (a), (c) and (d) with the golden-ratio formula and no RNG. The H-cluster set (b) is added here too, since slice 04 needs it. Each generator is pure and returns `ChemicalAsset`s; a test pins the first structure of each set (atom count, first coordinate).
3. **`BondRule`** (FrozenModel, ADR-0002), fields per US7, with `hydrogen_pass` `"none"` and `precision` `"float64"` for both rules here. **`BOND_RULES`**: a read-only mapping (`types.MappingProxyType` or the project's `FrozenMap`) with `cordero_scaled` (cordero2008, factor 1.20, R4's form) and `pyykko_scaled` (pyykko2009, factor 1.30, R9's form), each with its `citation` (ADR-0011; Eta-TSOpt `56a8b81` `covalent_graph`).
4. **`infer_bonds(asset, scale=None, *, rule="cordero_scaled")`**:
   - `rule` is checked first: a non-`str` or an unknown name raises `INVALID_GEOMETRY_INPUT` listing the keys (US6);
   - `scale=None` means the rule's factor, and a given `scale` is checked by `as_real_scalar(positive=True)`, as today;
   - radii come from `covalent_radius(z, source=rule.radius_source, variant=rule.metal_variant)` with ADR-0011's missing-atom error before any distance;
   - `cordero_scaled` runs v0.3.0's loop with unchanged arithmetic; `pyykko_scaled` runs R9's blocked per-axis sqrt form; both use `_BOND_BLOCK_ROWS`;
   - the docstring states each rule's form and citation.
5. **Exports** (R7): `eta_chemkit.geom.__all__` gains `BondRule` and `BOND_RULES` (length 26), the R6 amendment of `test_geom_package_exports_and_is_not_imported_by_the_top_level`. The top level is unchanged.
6. **Tests** (`tests/test_bond_rules.py`, new):
   - R4: the v0.3.0 oracle equals `infer_bonds(a)`, `infer_bonds(a, s)` and `rule="cordero_scaled"` on every builder structure, set (a), the boundary set for every element pair in the builders, and every `scale` used in v0.3.0 tests;
   - US4: the TSOpt oracle equals `rule="pyykko_scaled"` on every builder structure and sets (a), (c) and (d);
   - the R9 `np.linalg.norm` bit-for-bit test and the boundary pair;
   - every US6 error with its code and message fragments;
   - US7 (fields, read-only mapping, pickle round trip, hash);
   - a test that no module under `src/` imports `rdkit` (AST scan of `src/eta_chemkit/**/*.py`) and that `import eta_chemkit` in a subprocess leaves `rdkit` out of `sys.modules`.
7. **ADR-0016 allow-list** (gated, R2/R3): `tests/test_bond_rules_tsopt.py` reads the four allow-listed structures at `56a8b81` from `ETA_TSOPT_REPO` (git argument list, `-c core.fsmonitor=false`, blob oids pinned in the module) and compares `pyykko_scaled` with the TSOpt oracle. Unset: skip with a reason; unset with `CHEMKIT_REQUIRE_RDKIT_CHECK=1`: fail; set with a missing commit or a wrong oid: fail. Run it once with the variable set through the lane, and record "ran, 4 structures" (or the candidates R1(a) of release-0.3.0 drops, with reasons).
8. **Memory and time**: the 1e4-atom run per rule, time and `tracemalloc` peak in the proof (informational).
9. **Ledger**: update the `mapping` node description through `hyper_ledger.py`; `hypergraph_updater.py` on the changed files.

## 3. Implementation Plan (Task List)

- [ ] Oracles and sets (items 1-2), with pins.
- [ ] Failing tests (items 6-7) through the lane on the unchanged code; record which fail.
- [ ] `BondRule`, `BOND_RULES`, `infer_bonds(rule=)` (items 3-4); exports (item 5).
- [ ] Oracle, whole suite and licence gate through the lane; the gated TSOpt run with the variable set.
- [ ] Memory and time run; ledger; proof.

## 4. The Negative Space (Constraints)

- **DO NOT** change the arithmetic or order of the `cordero_scaled` path, or add `rule` to `build_graph`, scans or builders.
- **DO NOT** register `rdkit_connectivity` (slice 04).
- **DO NOT** export a geom name from the top level.
- **DO NOT** amend any v0.3.0 test beyond R6's geom export test; any other change is a stop for the lead.
- **DO NOT** commit any Eta-TSOpt coordinates; read them at test time only.
- **DO NOT** run anything outside the host heavy-job lane, or push.

## Proof contract

- [ ] The new tests fail on the unchanged code through the lane (recorded); then `uv run pytest tests/test_bond_rules.py -q`, `uv run pytest -q` and the licence gate exit 0 through the lane; counts recorded.
- [ ] The v0.3.0 oracle equals the default and `cordero_scaled` on every R4 set, with zero differing `Bond` tuples; the count of structures and boundary pairs is recorded.
- [ ] The TSOpt oracle equals `pyykko_scaled` on every builder structure and R5 set, and on the ADR-0016 structures with `ETA_TSOPT_REPO` set (job name, count and 0 skipped recorded).
- [ ] The R9 norm test and the boundary pair pass; every US6 error and the US7 properties are asserted.
- [ ] `git diff 4274c03 -- tests/` shows only R6's geom export change among v0.3.0 tests; no module under `src/` imports rdkit.

## Source material

- `missions/release-0.3.1/SPEC.md` §5.1 R2-R7, R9, §5.4; US1, US4, US6, US7.
- `src/eta_chemkit/geom/mapping.py`, `src/eta_chemkit/geom/__init__.py`, `tests/_geometry_builders.py`, `tests/test_geom_transforms.py`.
- eta-tsopt `56a8b81`: `src/eta_tsopt/library/matcher.py` and the ADR-0016 allow-list (release-0.3.0 R1(a)).
- ADR-0002, ADR-0011, ADR-0016 (context, PROPOSED).

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- OPR.0.3.1.2 (the `source=`/`variant=` lookup and the TSOpt radii oracle).
