---
id: OPR.0.4.0.1
slice: 01-validation-core
mission: release-0.4.0
status: active
stage: wip
verified: "2027-01-01 against scaffold (hyper_scope slice create)"
created: "2027-01-01"
intent: "Register the 19 new error codes, fix M3, and create eta_chemkit.validators with ValidationReport, PROFILES and preflight running mission R7's input contract and Tier 1 (construction faults reported, NUCLEAR_CLASH with count-first blocked pairs and the 50-per-code cap, CHARGE_MULTIPLICITY_MISMATCH), with Tier 2 an empty hook gated as R7 step 5 says."
depends_on: []
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: compiled
node_id: validators
parent: eta_chemkit
hacf_touches: [src/eta_chemkit/core/errors.py, src/eta_chemkit/validators/__init__.py, src/eta_chemkit/validators/preflight.py, tests/test_preflight_validator.py, tests/_validator_fixtures.py, tests/test_core_asset.py]
hacf_oracle: [[uv, run, pytest, tests/test_preflight_validator.py, tests/test_core_asset.py, "-q"], [uv, run, python, "-I", tools/licence_gate.py]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Validation core and Tier 1

## Intent

Register the 19 new error codes, fix M3, and create `eta_chemkit.validators` with `ValidationReport`, `PROFILES` and `preflight` running mission R7's input contract and Tier 1 (construction faults reported, `NUCLEAR_CLASH` with count-first blocked pairs and the 50-per-code cap, `CHARGE_MULTIPLICITY_MISMATCH`), with Tier 2 an empty hook gated as R7 step 5 says.

## Covers

US1, US2, US3, US4

## 1. The Confidence Mandate

**Score: 9/10.** The contract is fixed by mission R7, R11, R18 and §5.4, and each check is elementary arithmetic. The point short of 10 is R11's count-first pass on the collapsed 10⁴-atom case: the block size that keeps the peak under the lane's 300 MB is found by measurement, not assumed.

## Mini-requirements

1. **Codes** (`core/errors.py`): add the 19 members of mission §5.1 ("New `ErrorCode` members"), each with a value equal to its name, in one block after `ISOLATED_ATOM`. Amend `tests/test_core_asset.py::test_error_code_list_is_pinned_and_value_equals_name` (28 → 47, `_EXPECTED_CODES` extended); this is R18's first listed coupling, and no other test changes.
2. **M3** (R7): `ChemKitError(x)` with a positional `x` that is not an `ErrorPayload` raises `TypeError("... ErrorPayload ...")`; a test covers a `str`, a `dict` and `None`-with-keywords (unchanged behaviour).
3. **Package**: `src/eta_chemkit/validators/__init__.py` exports `PROFILES`, `ValidationReport` and `preflight` (slices 05 and 06 add their names). `validators` imports `core` and `geom` only. `eta_chemkit/__init__.py` does not import it (R18; slice 09 adds the lazy export).
4. **`ValidationReport`** (FrozenModel) per §5.4. `passed == (len(errors) == 0)` is enforced by a validator. `errors` hold only ERROR payloads, `warnings` only WARNING/INFO ones.
5. **Input contract** (R7 steps 1-3, in that order): every raise listed in R7 with its code and a message naming the argument. The mapping input goes through `ChemicalAsset.model_validate`; every construction `ChemKitError` code listed in R7 is reported as the only error, with `tiers_run == (1,)` and `bond_source=None`; a `pydantic.ValidationError` raises `INVALID_VALIDATION_INPUT`, chained. The `active_bonds` index check raises `INVALID_ATOM_INDEX` after construction, and it is skipped when construction failed. R8's empty-bonds raise lives in slice 02 (it needs `bonds=`).
6. **`NUCLEAR_CLASH`** (US3, R11): row blocks of squared distances compared with `0.25`, counting hits per block and keeping only the pairs that can still be in the first 50 by `(i, j)`; payloads carry `offending_atom_indices=(i, j)`, `measured_value=d` (float), `expected_range=">= 0.50 A"`. Above 50: one `REPORT_TRUNCATED` INFO payload with the omitted count in `measured_value` and the code named in its message. The cap is a module constant `_MAX_PER_CODE = 50`, shared by later checks.
7. **Parity** (US4): `n_e = sum(Z) - charge`; one `CHARGE_MULTIPLICITY_MISMATCH` ERROR when `n_e < 0`, `(n_e - (mult - 1)) % 2 != 0`, or `mult - 1 > n_e`; `measured_value=n_e`, the message gives charge and multiplicity.
8. **Tier gate** (R7 step 5, RT-17): Tier 2 runs unless there was a construction fault or at least one `NUCLEAR_CLASH`. In this slice Tier 2 is a private hook that returns no payloads and sets `bond_source` to the rule name (or `"asset"`; slice 02 owns the graph). `tiers_run` is `(1, 2)` when it ran.
9. **Ordering**: the payloads in `errors` and `warnings` follow §5.4's fixed check order, each code sorted by its indices.
10. **Fixtures**: `tests/_validator_fixtures.py` (new) holds the Tier 1 constructions: H2O (mult 1 and 2), CH3 (mult 2), O2 (mult 3), a 0.35 Å H···H pair, and the collapsed 10⁴-atom point. Construction parameters are chosen by the project (R16), with no citation.
11. **Tests** (`tests/test_preflight_validator.py`, new): every R7 raise and report path, including a mapping with a bad `active_bonds` index and a construction fault (the fault is reported and nothing raises); US3 payload fields and the sort order; the cap at 51 clashing pairs (50 payloads plus `REPORT_TRUNCATED` of 1); the collapsed 10⁴ case (50 plus 49,994,950); the US4 examples; Tier 2 running after a parity-only failure and not after a clash; report immutability and pickle round trip; an AST check that `src/eta_chemkit/validators/` imports neither `rdkit` nor `networkx`.
12. **Ledger**: `python3 .agents/scripts/hyper_ledger.py ensure-node` for `validators` (parent `eta_chemkit`, files `src/eta_chemkit/validators/*.py`, `tests/test_preflight_validator.py`, `tests/_validator_fixtures.py`), and update `errors`; then `hypergraph_updater.py --from-diff` against the current HEAD.

## 3. Implementation Plan (Task List)

- [ ] Write the failing tests (items 10-11) and run them through the lane on the unchanged code; record which fail.
- [ ] Codes, the R18 pin amendment, and M3 (items 1-2).
- [ ] The package, the report, and the R7 contract (items 3-5).
- [ ] The clash pass with its cap, then parity and the tier gate (items 6-9).
- [ ] Measure the collapsed 10⁴ case (time, `tracemalloc` peak) through the lane; run the whole suite and the licence gate through the lane.
- [ ] Ledger and updater (item 12); write the proof with `hyper_spec.py proof`.

**Operating notes.** Run every test and timing through the host heavy-job lane (`hacf-host.py job run`; the standing grant covers measured runs under 60 s and 300 MB). Write each proof item with `python3 .agents/scripts/hyper_spec.py proof`, never by hand: v0.3.1's close lint failed on hand-written proofs. Stage explicit paths only.

## 4. The Negative Space (Constraints)

- **DO NOT** implement any Tier 2 check; slices 02, 03 and 08 own them.
- **DO NOT** let a chemistry fault raise, or let a `pydantic.ValidationError` escape `preflight`.
- **DO NOT** materialise all clashing pairs or all payloads before capping (R11).
- **DO NOT** import `validators` from `eta_chemkit/__init__.py`, `core` or `geom`.
- **DO NOT** amend any v0.3.1 test except the error-code pin (R18).
- **DO NOT** run anything outside the lane, or push.

## Proof contract

- [ ] The new tests fail on the unchanged code (recorded); then `uv run pytest tests/test_preflight_validator.py tests/test_core_asset.py -q`, the whole suite and the licence gate exit 0 through the lane, with counts recorded.
- [ ] `ErrorCode` has 47 members, each value equal to its name, and the only amended v0.3.1 test is the error-code pin (`git diff c42d96b -- tests/` shows it).
- [ ] M3: a non-payload positional argument raises `TypeError`, as the test shows.
- [ ] Every R7 path is asserted with its code. A mapping with both a construction fault and a bad `active_bonds` index reports the fault and raises nothing.
- [ ] US3 and US4 acceptance are asserted. The collapsed 10⁴-atom case returns 50 `NUCLEAR_CLASH` payloads plus `REPORT_TRUNCATED` with 49,994,950, with its time and `tracemalloc` peak recorded, under 60 s and 300 MB.

## Source material

- `missions/release-0.4.0/SPEC.md` §5.1 R7, R11, R16, R18; §5.4; US1-US4.
- `src/eta_chemkit/core/errors.py`, `src/eta_chemkit/core/asset.py`, `src/eta_chemkit/geom/mapping.py` (its blocked pair loop), `tests/test_core_asset.py`.
- `docs/handoff/v0.4.0.md` (Tier 1).

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- none (first slice).
