---
slice: OPR.0.7.0.2
candidate_sha: 49e62518e69bbc92d5f3be5a04a384ec6fa373c9
artifact_type: guard
verdict: CLEAR
money_evidence: 59 files AST-identical, surface sha256 equal, 10 per-file
  ignores, parts 1-4, gen_api --check and gate exit 0, 20 nodes flagged
---

# Guard proof: OPR.0.7.0.2 restyle

Start 2aca951. Restyle commit a25bec945a2d36421b6f6b71f7009ba62306a1d4; blame-ignore commit 49e6251. Branch feature/v0.7.0-cli. ruff 0.17.8. No new dependency and no third-party code opened. Every run below is run=manual, inside the lane, none over 60 s or 300 MB.

## Commands: wall / peak RSS / exit (before the restyle, then after)
| run | before | after |
|---|---|---|
| part 1 (transforms, graph, ring scan) | 604 passed, 1 skipped; 20.38 s / 74.4 MB / 0 | 604 passed, 1 skipped; 22.11 s / 86.4 MB / 0 |
| part 2 (14 test_*.py, test_formal_charges, rdkit_check) | 1050 passed, 7 skipped; 29.50 s / 166.5 MB / 0 | 1050 passed, 7 skipped; 30.16 s / 168.7 MB / 0 |
| part 3 (records, runner_contract, runners, adapters, api_reference) | 295 passed; 22.19 s / 59.1 MB / 0 | 295 passed; 22.22 s / 69.3 MB / 0 |
| part 4 (tests/test_cli.py) | 432 passed; 15.40 s / 64.0 MB / 0 | 432 passed; 15.04 s / 75.8 MB / 0 |
| `tools/gen_api_reference.py --check` | exit 0 | exit 0 |
| `API_REFERENCE.md` sha256 | 656dd7763fabd2dd9e505df6c62edd9f86336513ffb5343812d0302fa6894a36 | same; `git status` shows skills/ untouched |
| `tools/licence_gate.py` | not run | exit 0; 0.06 s / 27.8 MB |
| `ruff format --check src tests tools` | 59 files would reformat | exit 0, 78 files formatted |
| `ruff check src tests tools` | 32 errors | exit 0, "All checks passed" (0.34 s / 39.6 MB) |
| RDKit live adapter module, scratch check env (`uv venv --python 3.12`, `uv pip install --require-hashes -r tools/rdkit_check/requirements.txt`, CHEMKIT_REQUIRE_RDKIT_CHECK=1, PYTHONPATH=src, `tests/rdkit_check/test_rdkit_adapter.py`) | no pre-restyle count recorded | 251 passed; 0.99 s / 88.7 MB / 0 (env build 0.30 s / 42.9 MB) |

Part 2 counts match the pre-restyle run. `tests/rdkit_check` as a whole in the scratch env: 260 passed, 2 skipped, 1 failed: `test_required_mode_has_both_repositories` fails because `ETA_TSOPT_REPO` is not set (my setup, not the product: that module needs the two sibling-repo variables, which the brief did not grant). It is collected and skipped in the project env, as before. MB here is the `/usr/bin/time -v` peak in kB divided by 1024.

## Step 0 and 4: public-surface snapshot (script outside the repository)
First attempt: the sha256 differed (56f8d8ed... vs 5bdae7cc...) because my script printed a `frozenset` constant (`ERROR_CODES`) with its hash-order repr, which changes per interpreter run. Script bug, not a behaviour change. Fixed by printing sets sorted, and both sides re-run under PYTHONHASHSEED=0 with "before" taken from a detached `git worktree` of HEAD (2aca951, removed after) via `SNAP_SRC`. Final: 92 lines each, sha256 63e27c4506db6caad412d98b5e86b77684dd001bdbe28a9655c5698f7af4f7a1 before and after, `cmp` equal.

```python
import importlib, inspect, os, sys
if os.environ.get('SNAP_SRC'):
    sys.path.insert(0, os.environ['SNAP_SRC'])

MODS = ["eta_chemkit", "eta_chemkit.cli", "eta_chemkit.geom", "eta_chemkit.validators",
        "eta_chemkit.runners", "eta_chemkit.logging", "eta_chemkit.adapters"]

def describe(obj):
    if inspect.isclass(obj) and hasattr(obj, "model_fields"):
        return "model:" + repr([(k, repr(v.annotation)) for k, v in obj.model_fields.items()])
    if callable(obj):
        try:
            return "sig:" + str(inspect.signature(obj))
        except (TypeError, ValueError) as e:
            return "sig-unavailable:" + type(e).__name__
    if isinstance(obj, (set, frozenset)):
        return "const:" + type(obj).__name__ + repr(sorted(map(repr, obj)))
    return "const:" + repr(obj)

out = []
for name in MODS:
    m = importlib.import_module(name)
    out.append(f"== {name}")
    out.append("__all__=" + repr(sorted(getattr(m, "__all__", []))))
    out.append("dir=" + repr(sorted(dir(m))))
    for n in sorted(getattr(m, "__all__", [])):
        out.append(f"{name}.{n}: " + describe(getattr(m, n)))
sys.stdout.write("\n".join(out) + "\n")
```

## Step 1: ruff format, AST compare
`uv run ruff format src tests tools`: 59 files reformatted, 19 unchanged. The compare script (`ast.dump(ast.parse(...))`, each docstring replaced by `" ".join(value.split())`, before from `git show HEAD:<path>`) ran over the 59 changed files: after format alone, 0 differences, and 0 files with a raw docstring difference. Docstring-changed files: none.

```python
import ast, subprocess, sys

def norm(src):
    t = ast.parse(src)
    for n in ast.walk(t):
        if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            b = n.body
            if b and isinstance(b[0], ast.Expr) and isinstance(b[0].value, ast.Constant) \
               and isinstance(b[0].value.value, str):
                b[0].value.value = " ".join(b[0].value.value.split())
    return ast.dump(t)

def raw_docs(src):
    t = ast.parse(src); out = []
    for n in ast.walk(t):
        if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            b = n.body
            if b and isinstance(b[0], ast.Expr) and isinstance(b[0].value, ast.Constant) \
               and isinstance(b[0].value.value, str):
                out.append(b[0].value.value)
    return out

files = subprocess.run(["git", "diff", "--name-only", "--", "*.py"], capture_output=True, text=True, check=True).stdout.split()
bad, docchg, plain_ast_same = [], [], 0
for f in files:
    before = subprocess.run(["git", "show", f"HEAD:{f}"], capture_output=True, text=True, check=True).stdout
    after = open(f).read()
    if norm(before) != norm(after):
        bad.append(f)
    if ast.dump(ast.parse(before)) != ast.dump(ast.parse(after)):
        docchg.append(f)
print("changed_py", len(files)); print("normalised_ast_differs", bad)
print("raw_ast_differs (docstring whitespace)", docchg)
sys.exit(1 if bad else 0)
```

## Step 2: safe fixes (`ruff check --fix`, no --unsafe-fixes)
One fix, rule F541, file tests/test_adapters.py line 308: `+ f"""` became `+ """`. The string has no `{` or `}` at all, so it is the same value; AST diff = one JoinedStr -> Constant in that file, nothing else. F401 stayed unfixed by config (3 remained). The AST compare run again after the fixes and the ignores: 58 files identical, tests/test_adapters.py differs by that node only. One more fix (an unsafe one) was offered and not applied.

## Step 3: residuals (31) become per-file ignores in `[tool.ruff.lint.per-file-ignores]` (pyproject.toml, with one-line reasons; also in missions/release-0.7.0/NOTES.md)
| file | code | reason |
|---|---|---|
| src/eta_chemkit/geom/transforms.py | E741 | `l` is a parameter of public `measure_dihedral`; renaming changes the API |
| src/eta_chemkit/geom/ring_scan.py | E741 | local `l` in the dihedral unpack |
| src/eta_chemkit/runners/pyscf_runner.py | F401 | unused TASKS import; removal is a code edit |
| tests/rdkit_check/test_rdkit_adapter.py | E402, F401 | imports after the rdkit importorskip guard; bare rdBase import |
| tests/rdkit_check/test_rdkit_equivalence.py | E402 | imports after the rdkit importorskip guard |
| tests/test_cli.py | F401 | unused function-local ErrorPayload import |
| tests/test_core_asset.py | E741 | local `l` |
| tests/test_zmatrix_ring_scan.py | E741 | local `l` |
| tests/test_geom_transforms.py | E402 | slice sections import mid-file |
| tests/test_topology_diff.py | E731 | lambda assigned to a name |

Deviation to rule on: test_rdkit_adapter.py carries two codes (E402, F401) in one entry, since a TOML key holds one list; every other entry is one file and one code. No global ignore, no hand edit.

## The 59 files in the restyle commit
- src/eta_chemkit/adapters/rdkit_adapter.py
- src/eta_chemkit/cli/_commands.py
- src/eta_chemkit/cli/_io.py
- src/eta_chemkit/cli/main.py
- src/eta_chemkit/core/asset.py
- src/eta_chemkit/core/elements.py
- src/eta_chemkit/core/frozen.py
- src/eta_chemkit/core/io_xyz.py
- src/eta_chemkit/core/permutations.py
- src/eta_chemkit/geom/_checks.py
- src/eta_chemkit/geom/_graph.py
- src/eta_chemkit/geom/_rdkit_rule.py
- src/eta_chemkit/geom/alignment.py
- src/eta_chemkit/geom/mapping.py
- src/eta_chemkit/geom/ring_scan.py
- src/eta_chemkit/geom/transforms.py
- src/eta_chemkit/geom/zmatrix.py
- src/eta_chemkit/logging/records.py
- src/eta_chemkit/runners/contract.py
- src/eta_chemkit/runners/xtb_runner.py
- src/eta_chemkit/validators/_isomorphism.py
- src/eta_chemkit/validators/_valence.py
- src/eta_chemkit/validators/graph_key.py
- src/eta_chemkit/validators/preflight.py
- src/eta_chemkit/validators/topology_diff.py
- tests/_bond_sets.py
- tests/_fake_engines.py
- tests/_geometry_builders.py
- tests/_validator_fixtures.py
- tests/oracles/chemkit_v030_infer_bonds.py
- tests/oracles/tsopt_covalent_graph.py
- tests/rdkit_check/test_rdkit_adapter.py
- tests/rdkit_check/test_rdkit_equivalence.py
- tests/test_adapters.py
- tests/test_api_reference.py
- tests/test_bond_rules.py
- tests/test_bond_rules_tsopt.py
- tests/test_cli.py
- tests/test_core_asset.py
- tests/test_core_elements.py
- tests/test_element_data_quantities.py
- tests/test_formal_charges.py
- tests/test_geom_graph.py
- tests/test_geom_transforms.py
- tests/test_graph_key.py
- tests/test_isomorphism.py
- tests/test_licence_gate.py
- tests/test_preflight_valence.py
- tests/test_preflight_validator.py
- tests/test_records.py
- tests/test_runner_contract.py
- tests/test_runners.py
- tests/test_scan_fixtures.py
- tests/test_topology_diff.py
- tests/test_topology_stereo.py
- tests/test_zmatrix_ring_scan.py
- tools/build_scan_fixtures.py
- tools/gen_api_reference.py
- tools/licence_gate.py

Also in that commit (not .py): pyproject.toml (ignores), missions/release-0.7.0/NOTES.md (residual note), slice SPEC.md (6 boxes ticked; the commit and proof boxes after this proof), both PROGRESS.md, spec/compiled/architecture.yml and lore/MAP.md plus lore_hypergraph.yml (written by `hypergraph_updater.py --apply`, as in the earlier execute commits; it marked ADR-0041, ADR-0043 and ADR-0048 stale, reason impact). `git add -N .` at one point marked spec/archive/ intent-to-add; I undid it with `git reset -- spec/archive` before staging, nothing of it was committed; spec/archive/ is still untracked.

## Audit set (R15): `hypergraph_updater.py --from-diff 2aca951 --apply --slice OPR.0.7.0.2 --json`
Flagged 20 nodes (expected 19): adapters, agent_skill, alignment, asset, cli, core, elements, eta_chemkit, frozen, geom, graph, io_xyz, logging, mapping, permutations, ring_scan, runners, transforms, validators, zmatrix. Blast radius adds `errors`. The 20th is the root `eta_chemkit`, flagged because pyproject.toml and NOTES.md are in its files. `ensure-node --from-spec` added `.git-blame-ignore-revs` and `missions/release-0.7.0/NOTES.md` to its `files`. `unmapped` (informational): the three PROGRESS.md/SPEC.md files and the untracked spec/archive/ files, because the compare included the untracked tree. Audit per-node checklist: for each node, change is mechanical only (format, F541, config); see AST compare above.

## Proof contract
- US2 format: 59 changed .py, AST-identical (docstring-normalised); docstring-changed list: none.
- US2 fixes: F541 x1 (tests/test_adapters.py); 10 per-file ignores with reasons in the proof and NOTES.md.
- US2 surface: sha256 equal (63e27c45...), script text above.
- US2 suite: parts 1-4 unchanged counts; API_REFERENCE.md byte-unchanged, --check exit 0; format --check, check and licence gate exit 0.
- .git-blame-ignore-revs names a25bec945a2d36421b6f6b71f7009ba62306a1d4; audit set listed.
