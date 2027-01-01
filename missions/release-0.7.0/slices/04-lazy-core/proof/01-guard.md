---
slice: OPR.0.7.0.4
candidate_sha: 1bc22c3120a70176fe8f98a02c32940a2e21f068
artifact_type: guard
verdict: CLEAR
money_evidence: new tests red 3/9 then 9/9; parts 1-3 and gate exit 0; mutation A and B fail
---

# Proof: OPR.0.7.0.4 lazy core (guard)

Start 89cbd8f58e47fa1f39a010f69960f66173d2eda8. Branch feature/v0.7.0-cli.

## Change
- `src/eta_chemkit/__init__.py`: 12 core names and a `core` entry in `_LAZY`; `__getattr__` caches in `globals()`; module-level `if TYPE_CHECKING:` block with every lazy name. `__all__`, `__dir__`, eager `__version__` unchanged.
- `tests/test_lazy_exports.py`: six tests added (additions only).
- `tests/test_preflight_validator.py`: one approved edit (lead ruling, row qitem-20270101103625-7dffac3d, NOTES 10:37Z): the AST walk in `test_core_geom_and_top_level_do_not_import_validators` skips an exact module-level `if TYPE_CHECKING:` / `if typing.TYPE_CHECKING:` with no `else`; intent comment kept.

## US3: red then green
- Red, before the change: `uv run pytest -q tests/test_lazy_exports.py` -> 3 failed, 6 passed, 1.81 s, 44.0 MB, exit 1 (bare import loads numpy/pydantic/core; core not lazy attribute; caching). One of my tests had a loop-order bug (core checked after covalent_radius bound it); fixed in the test.
- Green: 9 passed, 1.46 s, 43.6 MB, exit 0.

## Lane (each `timeout -s KILL 120 /usr/bin/time -v`, one at a time; final runs after the approved edit)
- part 1: 604 passed, 1 skipped, 22.77 s, 76.6 MB, exit 0
- part 2: first run 1 failed, 1047 passed, 7 skipped, 29.87 s, 170 MB, exit 1 (the AST test, the stop); after the edit 1048 passed, 7 skipped, 29.67 s, 170.1 MB, exit 0
- part 3: 271 passed, 21.35 s, 59.5 MB, exit 0 (includes the ck-record/1 and /2 round trips in test_records.py)
- `uv run python -I tools/licence_gate.py`: exit 0 (no dependency added)
- RDKit scratch env (`uv venv --python 3.12` then `uv pip install --require-hashes -r tools/rdkit_check/requirements.txt`, 0.00 s / 0.28 s, exit 0 each; `CHEMKIT_REQUIRE_RDKIT_CHECK=1`, PYTHONPATH=src, ETA_TSOPT_REPO and ETA_RXNCAT_REPO set to the read-only sibling repos): `tests/rdkit_check` 263 passed, 1.69 s, 96.2 MB, exit 0. Direct check in that env: a bare `import eta_chemkit` loads no rdkit, numpy or eta_chemkit.core; `adapters.from_smiles("CC")` then returns a ChemicalAsset (8 atoms) and rdkit is imported lazily. tests/test_adapters.py is not run there (its subprocess tests use `-I`, which drops PYTHONPATH); it passed in part 3 in the project env.

## Mutation (the ruling's proof), on `__init__.py` with the restored file passing after each
- A: an eager `from eta_chemkit.validators import graph_key` appended at module level -> the test FAILS (1 failed).
- B: `else:` branch holding the same import added to the `if TYPE_CHECKING:` block -> the test FAILS (1 failed).
- Restored: 1 passed.

## Licence
No new dependency, no third-party code read. The RDKit env is the pinned, already-approved test-only scratch env (0.3.1).

## CHANGELOG sentence for slice 10 (draft)
An import fault in `eta_chemkit.core` now surfaces at first attribute access, not at `import eta_chemkit`.

## Ledger
`ensure-node eta_chemkit`: no change. `hypergraph_updater.py --from-diff 89cbd8f --apply --slice OPR.0.7.0.4`: ran; code graph index stale (not blocking); lore marked stale ADR-0042, ADR-0044 to ADR-0047.
