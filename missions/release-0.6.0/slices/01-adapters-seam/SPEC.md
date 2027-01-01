---
id: OPR.0.6.0.1
slice: 01-adapters-seam
mission: release-0.6.0
status: active
stage: wip
verified: "2027-01-01 against scaffold (hyper_scope slice create)"
created: "2027-01-01"
intent: "Append the four adapter error codes with mission R1's exact older-test edits and create eta_chemkit.adapters (lazy exports, the backend-neutral _backend.require, and rdkit_adapter.py whose three functions check their arguments and require rdkit), proven with no rdkit installed."
depends_on: []
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: compiled
node_id: adapters
parent: eta_chemkit
hacf_touches: [src/eta_chemkit/core/errors.py, "src/eta_chemkit/adapters/*.py", tests/test_adapters.py, tests/test_core_asset.py, tests/test_core_elements.py, tests/test_geom_transforms.py, tests/test_preflight_validator.py, tests/test_records.py]
hacf_oracle: [[uv, run, pytest, tests/test_adapters.py, tests/test_records.py, tests/test_core_asset.py, tests/test_core_elements.py, tests/test_geom_transforms.py, tests/test_preflight_validator.py, "-q"], [uv, run, python, "-I", tools/licence_gate.py]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Adapter seam and error codes

## Intent

Append the four adapter error codes with mission R1's exact older-test edits, and create `eta_chemkit.adapters` (lazy exports, the backend-neutral `_backend.require`, and `rdkit_adapter.py` whose three functions check their arguments and require rdkit), proven with no rdkit installed.

## Covers

US1, US2, US9

## 1. The Confidence Mandate

**Score: 9/10.** Mission §5.2, §5.3 (argument checks only), R1, R14b, R21 and R22 fix every code, edit and test, and the older-test lines are located (`tests/test_core_asset.py:143,202`, `tests/test_core_elements.py:217`, `tests/test_geom_transforms.py:1579`, `tests/test_preflight_validator.py:70`, `tests/test_records.py:112,122`). No RDKit behaviour is involved. The point short of 10 is subprocess timing in part 3 (about 2 s expected); it is measured.

## Mini-requirements

1. **Codes** (`src/eta_chemkit/core/errors.py`): append `INVALID_ADAPTER_INPUT`, `INVALID_SMILES`, `EMBED_FAILED`, `UNSUPPORTED_STRUCTURE` after `INVALID_RECORD`, under `# v0.6.0: adapters`, each value equal to its name. `len(ErrorCode) == 56`.
2. **Older tests** (mission R1, and only these): (a) the five `len(ErrorCode) == 52` pins become `56`; (b) the four names are appended to `_EXPECTED_CODES`; (c) `names[-6:]` at `tests/test_records.py:112` becomes `names[46:52]`, selecting the same six names.
3. **`adapters/_backend.py`**: `require(name: str) -> ModuleType` imports `name` (or a submodule such as `rdkit.Chem`) with `importlib.import_module`, caches nothing, and maps failures per R14b: `ImportError` → `MISSING_OPTIONAL_BACKEND` "not installed"; any other `Exception` → `MISSING_OPTIONAL_BACKEND` "import raised <type>"; both `from None`; no path or exception text in the message; `suggested_fix` built from the backend name (install it into the caller's own environment). `BaseException` subclasses propagate.
4. **`adapters/__init__.py`**: a docstring stating the OIN-SMILES adapter is deferred pending TJ's go; `__all__ = ["from_rdkit_mol", "from_smiles", "to_rdkit_mol"]`; a `_LAZY` name-to-module map with module `__getattr__` and `__dir__` (the release-0.4.0 R18 pattern). It imports no third-party module.
5. **`adapters/rdkit_adapter.py`**: the three signatures of mission §5.3. Each does its ChemKit-side argument checks (`INVALID_ADAPTER_INPUT`, and `INVALID_SMILES` for empty, longer than 100,000 characters, or containing `>`) in the order §5.3 gives, calls `require("rdkit")`, then raises a placeholder `UNSUPPORTED_STRUCTURE` ("not yet built"). `from_rdkit_mol` checks `mol`'s type after `require`, and `conf_id`'s type before. No module-level third-party import. SMILES in messages is capped at 200 characters plus its length (R19).
6. **`eta_chemkit/__init__.py`** is not changed (D-5).
7. **Tests** (`tests/test_adapters.py`, new, part 3): US1 as the mission states it (subprocess, raising `rdkit` and `oin_smiles` fakes on `sys.path`, the submodule import and the lazy attribute read, neither in `sys.modules`); US2 in subprocesses for each function and each failure mode (forced absence with `sys.modules["rdkit"] = None`, an `ImportError` fake, a `RuntimeError` fake), asserting code, `suggested_fix`, the type in the message, no fake path or exception text in it, and `__cause__ is None` and `__suppress_context__`; every pre-import argument check with rdkit absent; the four codes' names, order and values; `__all__`, `dir()`; R22 (the four are in `PREFLIGHT_FAILED`'s allowed set); no `oin_adapter` module exists (US9).
8. **Part 3** becomes `tests/test_records.py tests/test_runner_contract.py tests/test_runners.py tests/test_adapters.py`; the proof records the exact part 2 and part 3 command lines that later slices reuse.

## 3. Implementation Plan (Task List)

- [ ] Write `tests/test_adapters.py` and R1's three edits first; run through the lane and record which fail.
- [ ] Append the four codes (item 1).
- [ ] `_backend.py`, then `adapters/__init__.py`, then `rdkit_adapter.py`'s checks (items 3-5).
- [ ] Run parts 1, 2 and 3 and the licence gate through the lane; record part 3's wall time and RSS.
- [ ] `hyper_ledger.py ensure-node` for `adapters` (Module, `member_of: eta_chemkit`, `depends_on: core`); `hypergraph_updater.py --from-diff`; write the proof with `hyper_spec.py proof`.

**Operating notes.** Every test runs through the host heavy-job lane (CPU, under 60 s and 300 MB per run). Stage explicit paths only.

## 4. The Negative Space (Constraints)

- **DO NOT** edit any older test beyond R1 (a), (b), (c). Any other edit is a stop for the lead.
- **DO NOT** import rdkit or `oin_smiles` at module level, or add anything to `eta_chemkit/__init__.py`'s `_LAZY`.
- **DO NOT** create `oin_adapter.py` or any `oin_*` file, or read OIN-SMILES.
- **DO NOT** install rdkit anywhere or depend on its presence: the core tests force absence.
- **DO NOT** add a dependency or change `uv.lock`.

## Proof contract

- [ ] The new tests fail before the code exists (recorded); then part 3 (with `tests/test_adapters.py`), parts 1 and 2 and the licence gate exit 0 through the lane; part 3's wall time is under 30 s and RSS under 300 MB, recorded.
- [ ] US1: with raising `rdkit` and `oin_smiles` fakes, `import eta_chemkit`, `import eta_chemkit.adapters`, `import eta_chemkit.adapters.rdkit_adapter` and `eta_chemkit.adapters.from_smiles` succeed, and neither name is in `sys.modules`.
- [ ] US2: each function, under forced absence, an `ImportError` fake and a non-ImportError fake, raises `MISSING_OPTIONAL_BACKEND` with the install hint, the exception type and no path or exception text, and no chained exception.
- [ ] US9: no `oin_adapter` module exists; the package docstring states the deferral; `_backend.require` takes the backend name.
- [ ] `len(ErrorCode) == 56`; the only older-test changes are R1 (a)-(c) (the diff is in the proof); the `adapters` ledger node exists.

## Source material

- `missions/release-0.6.0/SPEC.md` §5.2, §5.3, §5.5, §5.6, R1, R14, R19, R21, R22.
- `docs/handoff/v0.6.0.md` (the adapter layout and acceptance; read-only).
- `src/eta_chemkit/core/errors.py`, `src/eta_chemkit/__init__.py` (the `_LAZY` pattern), `src/eta_chemkit/logging/records.py` (the computed `PREFLIGHT_FAILED` set).
- The five pinned test files and `tests/test_records.py:112`.

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- None (first slice).
