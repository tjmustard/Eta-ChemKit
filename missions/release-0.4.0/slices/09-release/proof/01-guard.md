---
slice: OPR.0.4.0.9
candidate_sha: 57a98127b052e39dd0678d8331030f2359c93ce9
artifact_type: guard
verdict: CLEAR
money_evidence: red 3 failed; lane p1 604 pass 26.4s, p2 998 pass 32.4s;
  acceptance 131 pass; licence gate exit 0; ruff 0.17.8 MIT, ruff check exit 0
---

# OPR.0.4.0.9 guard proof

Start 6ad3d47. Two commits: the style commit 70717b7 (lead ruling D, row qitem-20270101053720), then the slice commit (candidate = auto). HACF 0.6.20.

**Red (item 3).** `tests/test_lazy_exports.py` (2 tests, new) and the amended `tests/test_core_asset.py::test_public_exports_match_on_both_levels`, run on the slice 07 tree before the change: 3 failed, 379 passed, exit 1, 1.85 s wall, 119.5 MB RSS (`uv run pytest -q tests/test_lazy_exports.py tests/test_core_asset.py`).

**ruff licence record (R17), read before the dependency was added.**
- Package `ruff`, version 0.17.8 (latest on PyPI, resolved without installing).
- PyPI metadata (`info.license_expression`): `MIT`. Wheel `ruff-0.17.8-...manylinux...x86_64.whl` downloaded into a scratch dir, and only its two licence files read (no code): `METADATA` gives `License-Expression: MIT`, `License-File: LICENSE`; `ruff-0.17.8.dist-info/licenses/LICENSE` (20,798 bytes) is the MIT licence ("Copyright (c) 2022 Charles Marsh, 2025-2026 Astral Software Inc., 2026 OpenAI") followed by the notice for the externally maintained libraries it derives from. That notice lists 16 entries, each MIT or the Expat licence: autoflake, autotyping, Flake8, flake8-eradicate, flake8-pyi, flake8-simplify, isort, pygrep-hooks, pycodestyle (Expat), pydocstyle, Pyflakes, Pyright, pyupgrade, rome/tools, RustPython, and rust-analyzer/text-size. No entry is outside the safe list. The wheel carries no separate Rust-crate notice file; the LICENSE file is the only third-party notice in it.
- Added to `[dependency-groups] dev` as `ruff`; `uv lock` added `ruff v0.17.8` (uv.lock +31/-1); `uv run python -I tools/licence_gate.py` exit 0, 14 packages, 0 failures, the ruff row `installed expression MIT pass`; the gate's allow-list in `pyproject.toml` is unchanged (`git diff` shows no `allowed` line).

**Tests through the lane** (each `timeout -s KILL 120 /usr/bin/time -v`, one after the other):
- Lane part 1 (`tests/test_geom_transforms.py tests/test_geom_graph.py tests/test_zmatrix_ring_scan.py`): 604 passed, 1 skipped, exit 0, 26.43 s wall, 75.4 MB RSS.
- Lane part 2 (every other `tests/test_*.py` by explicit path, incl. `tests/test_lazy_exports.py`, + `tests/rdkit_check`): 998 passed, 6 skipped, exit 0, 32.37 s wall, 168.0 MB RSS. Both parts are under the 50 s line.
- Acceptance command `uv run pytest tests/test_preflight_validator.py tests/test_topology_diff.py -q`: 131 passed, exit 0, 2.86 s.
- Licence gate `uv run python -I tools/licence_gate.py`: exit 0.
- The installed-metadata version test (M9) passes after `uv sync --reinstall-package eta-chemkit` (the editable install records its version at install time), with no edit.
- `uv run ruff check src tests tools`: `All checks passed!` (exit 0); `ruff format --check src tests tools`: 51 files already formatted.

**Style commit 70717b7 (lead ruling D, widened to (1)).** `ruff format`, `ruff check --fix` and 8 hand edits over the 44 changed `.py` files; ast.dump compared per file with runs of consecutive imports sorted: identical for 43 of 50 files, and the 7 that differ differ only by the named edits (sorted `__all__` in `geom/__init__.py` and `tests/_validator_fixtures.py`; `pairwise` in `geom/_graph.py` and `tests/test_zmatrix_ring_scan.py`; `_head` in `validators/_isomorphism.py`; `_asset`/`_graph` x4 in `tests/test_geom_graph.py`; `min()` and a merged `if` in `tools/build_scan_fixtures.py`). Suite before: part 1 604 passed 1 skipped (27.18 s, 75.3 MB), part 2 996 passed 6 skipped (28.43 s, 169.4 MB); after: 604/1 (24.96 s, 88.0 MB) and 996/6 (29.55 s, 170.3 MB); the commit message says "four" of the renamed names and "seven hand edits", which is wrong: it is five renames (`head`, `asset` x3, `graph`) and eight hand edits in all. `git diff c42d96b -- tests/` therefore shows that commit's whole-file restyle of v0.3.1 tests (authorised by the lead's ruling) on top of the R18 amendments below.

**Slice changes.**
- `src/eta_chemkit/__init__.py`: `__version__ = "0.4.0"`, the seven names in `__all__`, `_LAZY`, a module `__getattr__` that imports `eta_chemkit.validators` on first access and raises `AttributeError` for any other name, and `__dir__` returning `sorted(__all__)`. `eta_chemkit.core.__all__` is unchanged.
- `tests/test_core_asset.py::test_public_exports_match_on_both_levels`: `core.__all__` against the old 12, `eta_chemkit.__all__` against the old 12 plus the seven, `__version__ == "0.4.0"`. It is the only v0.3.1 test amended by this slice.
- `tests/test_lazy_exports.py` (new): a `-I` subprocess asserts `eta_chemkit.geom` and `eta_chemkit.validators` are absent from `sys.modules` after `import eta_chemkit`, that each of the seven names resolves to the `validators` object (`is`), that an unknown name raises `AttributeError`, and that `dir()` is `sorted(__all__)`; a second test asserts the first access imports `validators`. `test_geom_transforms.py::test_geom_package_exports_and_is_not_imported_by_the_top_level` passes unchanged.
- README (v0.4.0 section, every item-4 limit, tuple-vs-list, `result.permutation`, Status, Roadmap, References; its 3 python blocks run under `python -I`), CHANGELOG `[0.4.0] - 2027-01-01` (Added, Changed, Notes with R6/T-1 and R4/T-2, Known limitations, Data licence: `hyper_data.py release-lines` printed no line), `docs/Living_Master_Plan.md` (the `v0.4.0` line ticked with a dated entry; 07 in, 08 out and deferred) and `docs/ROADMAP.md` (v0.4.0 under Built). `docs/handoff/` untouched.
- Ledger: `ensure-node --from-spec` (exit 0; `tests/test_core_asset.py` skipped, owned by `core`) added `tests/test_lazy_exports.py`, `docs/ROADMAP.md` and `missions/release-0.4.0/NOTES.md` to `eta_chemkit`; the 12 earlier entries are all still there. Its description was replaced through `--description-file` (1,951 chars; the first try at 2,217 was refused and changed nothing). `hypergraph_updater.py --from-diff 6ad3d47 --apply --slice OPR.0.4.0.9 --json` exit 0: 15 nodes dirty (every node with a `.py` file, because the style commit touches them), `unmapped` = the three slice PROGRESS/SPEC files, `spec/archive/` and `architecture.yml`. Lore marked stale: ADR-0004, ADR-0023.

**Deviations for the auditor to rule on.**
1. *Style commit and its message.* See above; the message miscounts the hand edits (five renames, eight edits), and it cannot be amended.
2. *`tests/test_preflight_validator.py`* (slice 01's test, in no `hacf_touches` list) pinned `"validators" not in (root / "__init__.py").read_text()`. R18's lazy `__getattr__` has to name `validators`, so that text grep failed (1 failure in part 2). I replaced the last assert with an AST check that no module-level import in the top-level `__init__.py` names `validators`; an import inside `__getattr__` is allowed. It is a v0.4.0 test, not a v0.3.1 one.
3. *`ruff check` on the mission's files exits 0* only because of ruling D: two I001 findings sat in v0.3.1 tests (`test_core_elements.py`, `test_geom_transforms.py`), fixed by the style commit.
4. *ruff's notice.* The wheel has one LICENSE file with 16 third-party entries, no separate crate list; all are MIT or Expat.
5. *Lead's NOTES note* (slice 08 OUT, 05:35Z) is in this commit, as asked.
6. *The slice's proof-contract boxes* are left unticked for the auditor.
