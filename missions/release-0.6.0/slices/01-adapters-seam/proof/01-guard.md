---
slice: OPR.0.6.0.1
candidate_sha: 4642552fd38356e1ab8551efe3a960c595a3fd3b
artifact_type: guard
verdict: CLEAR
money_evidence: part 3 (271) + parts 1, 2 + licence gate exit 0 through the
  lane; four codes, seam, no rdkit
---

# OPR.0.6.0.1 guard proof: adapter seam and four error codes

Start 331c918554f9772081fc753eaee6f82b5c901d5c. Branch feature/v0.6.0-adapters.

## Licence record
No new dependency, no package fetched, `uv.lock` and `pyproject.toml` unchanged. RDKit is not installed in the project environment (`import rdkit` gives ModuleNotFoundError) and none of its source or docs were read: slice 01 makes no RDKit call, so there are no RDKit doc citations yet (slices 03 and 04 cite each call). No `oin_*` file exists or was read.

## What changed
- `src/eta_chemkit/core/errors.py`: four codes appended after `INVALID_RECORD` under `# v0.6.0: adapters`; `len(ErrorCode) == 56`.
- `src/eta_chemkit/adapters/{__init__,_backend,rdkit_adapter}.py` (new). `_backend.require(name)`: ImportError -> MISSING_OPTIONAL_BACKEND "is not installed"; other Exception -> "import raised <type>"; both `from None`; BaseException propagates. `__init__` has the OIN deferral in its docstring, `__all__`, `_LAZY`, `__getattr__`, `__dir__`. `rdkit_adapter` does the argument checks, then `require("rdkit")`, then a placeholder UNSUPPORTED_STRUCTURE "... is not yet built". No third-party import at module level. `eta_chemkit/__init__.py` unchanged.
- `tests/test_adapters.py` (new, 35 tests in part 3).
- Older tests, R1 only (diff below).

## Red then green
- Red (`uv run pytest -q` on part 3 with the new test file and the R1 edits, code absent): 22 failed, 249 passed; 21.55 s / 59.9 MB / exit 1.
- Green: part 3 271 passed.

## Commands (lane: `timeout -s KILL 120 /usr/bin/time -v`; wall / peak RSS / exit) — run=manual rc=0 each
- Part 1 `uv run pytest -q tests/test_geom_transforms.py tests/test_geom_graph.py tests/test_zmatrix_ring_scan.py`: 604 passed, 1 skipped; 31.21 s / 75.5 MB / 0.
- Part 2 `uv run pytest -q <explicit list> tests/rdkit_check`, list = tests/test_bond_rules.py test_bond_rules_tsopt.py test_core_asset.py test_core_elements.py test_element_data_quantities.py test_graph_key.py test_isomorphism.py test_lazy_exports.py test_licence_gate.py test_preflight_valence.py test_preflight_validator.py test_scan_fixtures.py test_topology_diff.py test_topology_stereo.py (each under tests/): 999 passed, 6 skipped; 32.25 s / 170.0 MB / 0.
- Part 3 `uv run pytest -q tests/test_records.py tests/test_runner_contract.py tests/test_runners.py tests/test_adapters.py`: 271 passed; 21.50 s / 60.1 MB / 0 (under 30 s and 300 MB).
- `uv run python -I tools/licence_gate.py`: exit 0; 0.06 s / 28.2 MB.
- Part 2's list excludes part 1's and part 3's files; later slices add `tests/test_formal_charges.py` to part 2 and reuse these lines.

## Ledger
- `hyper_ledger.py ensure-node --from-spec <SPEC> --dimension Module` exit 0: created `adapters`; it skipped the glob touch and the six older-test/errors.py paths owned by other nodes (by design). Then `ensure-node --id adapters --depends-on core --files <the three adapter modules + tests/test_adapters.py>` exit 0. No existing node's `files` changed (ledger diff is the one new node only).
- `hypergraph_updater.py --from-diff 331c918 --apply --slice OPR.0.6.0.1 --json` exit 0: marked adapters, core, errors, geom, logging, validators dirty; radius adds alignment, asset, elements, graph, io_xyz, mapping, permutations, ring_scan, runners, transforms, zmatrix. `unmapped`: only `missions/release-0.6.0/*`, and `spec/archive/*` (untracked, not staged). Lore stale marks: ADR-0036, ADR-0037 (`lore/MAP.md` and `lore_hypergraph.yml` rewritten by the hook, staged). Code graph: stale_index (no backend selected).
- Ledger is tracked: staged.

## Older-test diff (R1 (a)-(c) only)
```
+++ b/tests/test_core_asset.py
+        "INVALID_ADAPTER_INPUT",
+        "INVALID_SMILES",
+        "EMBED_FAILED",
+        "UNSUPPORTED_STRUCTURE",
-    assert len(ErrorCode) == 52
+    assert len(ErrorCode) == 56
+++ b/tests/test_core_elements.py
-    assert len(ErrorCode) == 52
+    assert len(ErrorCode) == 56
+++ b/tests/test_geom_transforms.py
-    assert len(ErrorCode) == 52
+    assert len(ErrorCode) == 56
+++ b/tests/test_preflight_validator.py
-    assert len(ErrorCode) == 52
+    assert len(ErrorCode) == 56
+++ b/tests/test_records.py
-    assert names[-6:] == [
+    assert names[46:52] == [
-    assert len(ErrorCode) == 52
+    assert len(ErrorCode) == 56
```
Five `52 -> 56` pins (test_core_asset.py:202, test_core_elements.py:217, test_geom_transforms.py:1579, test_preflight_validator.py:70, test_records.py:122), four names appended to `_EXPECTED_CODES`, `names[-6:]` -> `names[46:52]`.

## Deviations for the auditor
1. The spec cites `tests/test_records.py:112` for edit (c); the line is 113 (112 is the `names = ...` assignment). The edit is the one R1 (c) names. Noted in mission NOTES.md.
2. Argument-check order in `from_smiles` (spec says "in the order §5.3 gives" without splitting the list): all `INVALID_ADAPTER_INPUT` checks (smiles type, embed_3d, seed type, seed range) run first, then the `INVALID_SMILES` ones (empty, too long, contains `>`). So `from_smiles("", embed_3d="x")` is INVALID_ADAPTER_INPUT. Tested.
3. `from_rdkit_mol` calls `require("rdkit")` then `require("rdkit.Chem")` for the `isinstance(mol, Chem.Mol)` check, so an rdkit without `Chem` reports MISSING_OPTIONAL_BACKEND for the submodule. The `conf_id` existence check and "no conformer" refusal are left for slice 03 (they need the molecule).
4. The suggested_fix text is "install <package> into the same Python environment as eta_chemkit, then import <name> there to check it loads" (spec: "install it into the caller's own environment").
5. The test for the placeholder uses a benign fake `rdkit` package (with `Chem.Mol`) on `sys.path` in a subprocess; no real rdkit anywhere.
6. Hook note: hyper_gate_hook refused one compound shell command mentioning `hyper_lore`; re-ran it as a plain command. No effect on state.
