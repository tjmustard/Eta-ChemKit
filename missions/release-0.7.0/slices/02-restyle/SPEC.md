---
id: OPR.0.7.0.2
slice: 02-restyle
mission: release-0.7.0
status: active
stage: wip
verified: "2027-01-01 against scaffold (hyper_scope slice create)"
created: "2027-01-01"
intent: "Restyle src/, tests/ and tools/ with ruff format and safe fixes only, proven mechanical by mission R4 (docstring-normalised AST identity, an identical public-surface snapshot, listed rules and per-file ignores, parts 1-3 green), then name the commit in .git-blame-ignore-revs, audited node by node."
depends_on: [OPR.0.7.0.1]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: eta_chemkit
parent: null
hacf_touches: ["src/**/*.py", "tests/**/*.py", "tools/**/*.py", pyproject.toml, ".git-blame-ignore-revs", missions/release-0.7.0/NOTES.md]
hacf_oracle: [[timeout, "-s", KILL, "120", /usr/bin/time, "-v", uv, run, pytest, tests/test_geom_transforms.py, tests/test_geom_graph.py, tests/test_zmatrix_ring_scan.py, "-q"], [timeout, "-s", KILL, "120", /usr/bin/time, "-v", uv, run, pytest, tests/test_bond_rules.py, tests/test_bond_rules_tsopt.py, tests/test_core_asset.py, tests/test_core_elements.py, tests/test_element_data_quantities.py, tests/test_formal_charges.py, tests/test_graph_key.py, tests/test_isomorphism.py, tests/test_lazy_exports.py, tests/test_licence_gate.py, tests/test_preflight_valence.py, tests/test_preflight_validator.py, tests/test_scan_fixtures.py, tests/test_topology_diff.py, tests/test_topology_stereo.py, tests/rdkit_check, tests/test_api_reference.py, "-q"], [timeout, "-s", KILL, "120", /usr/bin/time, "-v", uv, run, pytest, tests/test_records.py, tests/test_runner_contract.py, tests/test_runners.py, tests/test_adapters.py, "-q"], [uv, run, ruff, format, "--check", src, tests, tools], [uv, run, ruff, check, src, tests, tools], [uv, run, python, "-I", tools/licence_gate.py], [timeout, "-s", KILL, "120", /usr/bin/time, "-v", uv, run, pytest, tests/test_cli.py, "-q"], [uv, run, python, "-I", tools/gen_api_reference.py, "--check"]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: The mechanical ruff restyle, AST-proven

## Intent

Restyle `src/`, `tests/` and `tools/` with `ruff format` and safe fixes only, proven mechanical by mission R4 (docstring-normalised AST identity, an identical public-surface snapshot, listed rules and ignores, parts 1-3 green), then name the commit in `.git-blame-ignore-revs`, audited node by node.

## Covers

US2

## 1. The Confidence Mandate

**Score: 9/10.** Mission R4 fixes every step, the compare, the rule set and the way out for residual findings (listed per-file ignores, never manual edits), so the slice cannot stall on a docstring or a judgement. The point short of 10 is the count of residual findings ruff reports under the default rule set, known only after the run; each gets a listed ignore, and a finding that cannot be ignored per file and code is a stop for the lead.

## Mini-requirements

1. **Step 0, surface snapshot** (before any change): a throwaway script, outside the repository, whose full text goes in the proof, imports `eta_chemkit`, `.cli`, `.geom`, `.validators`, `.runners`, `.logging`, `.adapters` in a fresh interpreter and writes, per module: `sorted(__all__)`, `sorted(dir(m))`, and for each `__all__` name the `inspect.signature` string of a callable, the `model_fields` names and annotations of a pydantic model, or the `repr` of a constant. Its output's sha256 is recorded.
2. **Step 1, format:** `uv run ruff format src tests tools`. For every changed `.py`, compare `ast.dump(ast.parse(text))` before (from `git show HEAD:<path>`) and after, with each docstring (the first statement of a module, class or function when it is an expression of a `str` constant) replaced by `" ".join(value.split())`. Any difference fails. List the files whose docstrings changed (their change is whitespace only by construction).
3. **Step 2, safe fixes:** `uv run ruff check --fix src tests tools` (never `--unsafe-fixes`; `F401` is unfixable by config). List each rule code applied and its files; summarise the AST diff of each changed file.
4. **Step 3, residuals:** each remaining finding gets a `[tool.ruff.lint.per-file-ignores]` entry scoped to that one file and code, listed in the proof and in the mission's `NOTES.md` with a one-line reason (for example: `F401` in an `__init__.py` re-export; `F822` for a lazy `__all__` name). No manual code edit. No global `ignore`.
5. **Step 4:** re-run the step 0 script; its output is byte-identical (sha256 equal).
6. **Step 5:** `ruff format --check` and `ruff check` exit 0 on `src tests tools`; parts 1, 2 (with `tests/test_api_reference.py`) and 3, and `tests/test_cli.py` as slice 05 recorded, pass through the lane with their pre-restyle counts (recorded before step 1 and after); `tools/gen_api_reference.py --check` exits 0 and `skills/eta-chemkit/API_REFERENCE.md` is byte-unchanged (replan R22: the restyle now also covers `src/eta_chemkit/cli/`, `tools/gen_api_reference.py` and the two new test files).
7. **Commits:** one restyle commit (the hook lints its staged `.py` files; output quoted). Then a second commit adding `.git-blame-ignore-revs` with a comment line and the restyle commit's full sha.
8. **Audit set** (mission R15): `hypergraph_updater.py --from-diff` over the restyle commit; the proof lists every flagged node (expected: all 19, `frozen` included) for one audit pass with a per-node checklist that the change is mechanical only.

## 3. Implementation Plan (Task List)

- [x] Run parts 1-3 and `tests/test_cli.py` through the lane and record the counts (before).
- [x] Write the snapshot script outside the repository; record output and sha256 (item 1).
- [x] `ruff format`; run the AST compare over every changed file; record (item 2).
- [x] `ruff check --fix`; record rules and AST summaries (item 3).
- [x] Add per-file ignores for residuals; record reasons in the proof and `NOTES.md` (item 4).
- [x] Re-run the snapshot; ruff checks; parts 1-3, `tests/test_cli.py` and `gen_api_reference.py --check` through the lane (items 5-6).
- [x] Commit the restyle by explicit paths; then `.git-blame-ignore-revs` (item 7).
- [x] `hypergraph_updater.py --from-diff`; write the proof with `hyper_spec.py proof` (item 8).

**Operating notes.** Every test run goes through the host heavy-job lane under `timeout -s KILL 120 /usr/bin/time -v`. Stage explicit paths (the changed-file list from `git diff --name-only`, each named). No push.

## 4. The Negative Space (Constraints)

- **DO NOT** edit any code by hand, change behaviour, or touch anything but formatting, safe fixes and the config's `per-file-ignores`.
- **DO NOT** run `--unsafe-fixes`, select or remove a lint rule, or add a global `ignore`.
- **DO NOT** restyle `.agents/`, `docs/`, `spec/`, `missions/`, `lore/` or `skills/`.
- **DO NOT** edit a test's assertions; a test failing after the restyle is a stop for the lead.
- **DO NOT** mix any feature change into either commit.
- **DO NOT** use `git commit --no-verify`.

## Proof contract

- [ ] US2 (format): every changed `.py` is docstring-normalised AST-identical before and after; the docstring-changed files are listed.
- [ ] US2 (fixes): every applied safe-fix rule is listed with its files and AST summary; every residual has a per-file, per-code ignore with its reason (proof and `NOTES.md`).
- [ ] US2 (surface): the public-surface snapshot's sha256 is equal before and after, with the script's text in the proof.
- [ ] US2 (suite): parts 1, 2 and 3 and `tests/test_cli.py` pass through the lane with unchanged counts; `API_REFERENCE.md` is byte-unchanged and `--check` exits 0; `ruff format --check`, `ruff check` and the licence gate exit 0.
- [ ] `.git-blame-ignore-revs` names the restyle commit's sha; the R15 audit set is listed node by node.

## Source material

- `missions/release-0.7.0/SPEC.md` R4, R15, R19, R20, §5.9.
- `pyproject.toml` `[tool.ruff]` (slice 01); `.agents/scripts/pre-commit` (read only).

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- OPR.0.7.0.1 (ruff installed and configured).
