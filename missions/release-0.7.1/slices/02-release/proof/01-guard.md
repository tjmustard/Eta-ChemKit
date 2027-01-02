---
slice: OPR.0.7.1.2
candidate_sha: bd03012add350bcbc110d4e857588ce79200aa4f
artifact_type: guard
verdict: CLEAR
money_evidence: L1-L8 exit 0, floor pass and skip counts equal locked (604+1s,
  1059+7s, 308, 432); L9-L14 exit 0; wheel Requires-Dist unchanged
---

---
slice: OPR.0.7.1.2
candidate_sha: auto
artifact_type: guard
verdict: CLEAR
money_evidence: L1-L8 exit 0, floor pass and skip counts equal locked (604+1s, 1059+7s, 308, 432); L9-L14 exit 0; wheel Requires-Dist unchanged
---

## Guard: OPR.0.7.1.2 (release v0.7.1, slice 02-release)

Start de67f8d; Base 9ac7b16. One host-queue job, `chemkit-opr-0-7-1-2-gate` (script `~/.hacf/eta-chemkit-hacf/loops/opr-0-7-1-2/b1-gate.sh`, its text below), each step under `timeout -s KILL` and `/usr/bin/time -v`, stopping at the first failure. Submitted once; it waited in the host queue, then ran to the end (exit 0).

| Step | Command | Result | Wall | Max RSS | Exit |
|---|---|---|---|---|---|
| gates | `python3 .agents/scripts/hyper_gates.py mode` |  | 0:00.06 | 27.6 MB | 0 |
| resolve | `python3 .agents/scripts/hyper_spec.py resolve missions/release-0.7.1/slices/02-release --json` |  | 0:00.07 | 29.6 MB | 0 |
| executing | `python3 .agents/scripts/hyper_spec.py progress --slice missions/release-0.7.1/slices/02-release --event execut...` |  | 0:00.09 | 30.2 MB | 0 |
| reinstall | `uv sync --offline --reinstall-package eta-chemkit` |  | 0:00.21 | 38.8 MB | 0 |
| lock | `uv lock --resolution lowest-direct` |  | 0:00.34 | 46.0 MB | 0 |
| export | `uv export --frozen --no-emit-project --output-file A2/floor-requirements.txt` |  | 0:00.00 | 20.5 MB | 0 |
| venv | `uv venv --python 3.12 A2/.floor-venv` |  | 0:00.00 | 21.5 MB | 0 |
| install | `uv pip install --python A2/.floor-venv/bin/python --require-hashes --no-deps -r A2/floor-requirements.txt` |  | 0:00.20 | 39.5 MB | 0 |
| editable | `uv pip install --python A2/.floor-venv/bin/python --no-deps -e A2` |  | 0:00.26 | 38.0 MB | 0 |
| fgate | `A2/.floor-venv/bin/python -I tools/licence_gate.py` | 21 packages, 0 failures | 0:00.06 | 24.2 MB | 0 |
| versions | `A2/.floor-venv/bin/python -I -c import importlib.metadata as m; [print(p, m.version(p)) for p in ('pydantic','...` |  | 0:00.03 | 19.3 MB | 0 |
| L1 | `uv run pytest -q tests/test_geom_transforms.py tests/test_geom_graph.py tests/test_zmatrix_ring_scan.py` | 604 passed, 1 skipped in 22.19s | 0:22.34 | 73.8 MB | 0 |
| L2 | `uv run pytest -q tests/test_bond_rules.py tests/test_bond_rules_tsopt.py tests/test_core_asset.py tests/test_c...` | 1059 passed, 7 skipped in 29.46s | 0:29.63 | 166.9 MB | 0 |
| L3 | `uv run pytest -q tests/test_records.py tests/test_runner_contract.py tests/test_runners.py tests/test_adapters...` | 308 passed in 22.12s | 0:22.26 | 59.5 MB | 0 |
| L4 | `uv run pytest -q tests/test_cli.py` | 432 passed in 13.94s | 0:14.08 | 64.3 MB | 0 |
| L5 | `A2/.floor-venv/bin/python -m pytest -q tests/test_geom_transforms.py tests/test_geom_graph.py tests/test_zmatr...` | 604 passed, 1 skipped in 22.79s | 0:22.99 | 87.3 MB | 0 |
| L6 | `A2/.floor-venv/bin/python -m pytest -q tests/test_bond_rules.py tests/test_bond_rules_tsopt.py tests/test_core...` | 1059 passed, 7 skipped in 31.94s | 0:32.08 | 168.5 MB | 0 |
| L7 | `A2/.floor-venv/bin/python -m pytest -q tests/test_records.py tests/test_runner_contract.py tests/test_runners....` | 308 passed in 22.73s | 0:22.85 | 68.7 MB | 0 |
| L8 | `A2/.floor-venv/bin/python -m pytest -q tests/test_cli.py` | 432 passed in 15.69s | 0:15.81 | 73.9 MB | 0 |
| L9 | `uv run python -I tools/licence_gate.py` | 22 packages, 0 failures | 0:00.08 | 27.7 MB | 0 |
| L10 | `uv run python -I tools/gen_api_reference.py --check` |  | 0:00.21 | 44.1 MB | 0 |
| L11 | `uv run ruff format --check src tests tools` |  | 0:00.02 | 46.3 MB | 0 |
| L12 | `uv run ruff check src tests tools` |  | 0:00.02 | 41.2 MB | 0 |
| L13 | `uv build` |  | 0:00.80 | 36.7 MB | 0 |
| L14 | `uv run python -I tools/licence_gate.py --wheel dist/eta_chemkit-0.7.1-py3-none-any.whl` | 22 packages, 0 failures | 0:00.08 | 27.9 MB | 0 |

### Proof contract
- **US6:** `__version__ == "0.7.1"`; both pins pass (L2: test_core_asset and test_lazy_exports in the 1059-passed part, both envs). CHANGELOG `[0.7.1]`, README tested-on note, Living Master Plan and ROADMAP edited per items 2-5; Q-A..Q-D worded as lead rulings under TJ's standing rule. Data-licence line: `git diff --stat v0.7.0 -- src/eta_chemkit/core/data/ SOURCES.yml` empty.
- **US7:** L1-L8 exit 0, no known failure. Locked and floor counts equal per part: part 1 604 passed 1 skipped; part 2 1059 passed 7 skipped; part 3 308 passed; part 4 432 passed. No step over 60 s or 300 MB (longest 32.1 s, 172.6 MB); none killed.
- **US7:** L9-L14 exit 0: licence gate 22 packages 0 failures (project env and wheel), reference check no regeneration, ruff format and check clean, `uv build` built the 0.7.1 sdist and wheel. Wheel `Requires-Dist`: `numpy>=2.4.1`, `pydantic>=2.6`, `typer>=0.35.0; extra == 'cli'`: unchanged from v0.7.0.
- **Item 6:** `git diff v0.7.0 --stat -- src`: `__init__.py` and `logging/records.py` only; `git diff v0.7.0 -- docs/handoff` and `-- src/eta_chemkit/core` both empty.
- **H1:** floor resolved pydantic 2.6.0, pydantic-core 2.16.1, numpy 2.4.1, annotated-types 0.9.0, pytest 8.0.0 = slice 01's (the script stops on any other set). Floor licence gate: 21 packages, 0 failures. A2 copies of `__init__.py`, `test_core_asset.py`, `test_lazy_exports.py` cmp-identical to the working files (sha256 8c069ba1..., 30d672be..., f3b7997c...).

### Deviations for the auditor
1. The text edits were made before the `executing` progress event, which ran as the first steps of the gate job (the lead suggested this to save one queue wait); no later step depended on the order.
2. One batched job for start steps, H1 and L1-L14 (the operator's route ruling, one job if one script can run them in order) instead of per-step Bash calls.

### Script text (b1-gate.sh)
```
#!/usr/bin/env bash
set -u
. /home/tjmustard/.hacf/eta-chemkit-hacf/loops/opr-0-7-1-2/lib.sh
BATCH=b1; LOG=$D/b1.log; : > "$LOG"
cd "$R" || exit 1
S=missions/release-0.7.1/slices/02-release
# --- start steps
step gates python3 .agents/scripts/hyper_gates.py mode
step resolve python3 .agents/scripts/hyper_spec.py resolve $S --json
step executing python3 .agents/scripts/hyper_spec.py progress --slice $S --event executing --detail-file $D/detail-executing.txt
# --- H1: reinstall after the bump, then floor env in scratch A2
TO=300
step reinstall uv sync --offline --reinstall-package eta-chemkit
A2=$(mktemp -d "${TMPDIR:-/tmp}/A2-XXXXXX"); echo "A2=$A2" | tee -a "$LOG"
git archive HEAD | tar -x -C "$A2"
for f in src/eta_chemkit/__init__.py tests/test_core_asset.py tests/test_lazy_exports.py; do cp "$f" "$A2/$f"; done
for f in src/eta_chemkit/__init__.py tests/test_core_asset.py tests/test_lazy_exports.py; do
  cmp "$f" "$A2/$f" || exit 90; sha256sum "$A2/$f" | tee -a "$LOG"; done
FPY=$A2/.floor-venv/bin/python
( cd "$A2" || exit 1
  step lock uv lock --resolution lowest-direct
  step export uv export --frozen --no-emit-project --output-file "$A2/floor-requirements.txt"
  step venv uv venv --python 3.12 "$A2/.floor-venv"
  step install uv pip install --python "$FPY" --require-hashes --no-deps -r "$A2/floor-requirements.txt"
  step editable uv pip install --python "$FPY" --no-deps -e "$A2"
  step fgate "$FPY" -I tools/licence_gate.py
  step versions "$FPY" -I -c "import importlib.metadata as m; [print(p, m.version(p)) for p in ('pydantic','pydantic-core','numpy','annotated-types','pytest')]"
) || exit $?
# version stop: must equal slice 01's
out=$("$FPY" -I -c "import importlib.metadata as m; print(*[m.version(p) for p in ('pydantic','pydantic-core','numpy','annotated-types','pytest')])")
[ "$out" = "2.6.0 2.16.1 2.4.1 0.9.0 8.0.0" ] || { echo "VERSION STOP: $out"; exit 91; }
TO=120
P1="tests/test_geom_transforms.py tests/test_geom_graph.py tests/test_zmatrix_ring_scan.py"
P2="tests/test_bond_rules.py tests/test_bond_rules_tsopt.py tests/test_core_asset.py tests/test_core_elements.py tests/test_element_data_quantities.py tests/test_formal_charges.py tests/test_graph_key.py tests/test_isomorphism.py tests/test_lazy_exports.py tests/test_licence_gate.py tests/test_preflight_valence.py tests/test_preflight_validator.py tests/test_scan_fixtures.py tests/test_topology_diff.py tests/test_topology_stereo.py tests/rdkit_check"
P3="tests/test_records.py tests/test_runner_contract.py tests/test_runners.py tests/test_adapters.py tests/test_api_reference.py"
P4="tests/test_cli.py"
step L1 uv run pytest -q $P1
step L2 uv run pytest -q $P2
step L3 uv run pytest -q $P3
step L4 uv run pytest -q $P4
cd "$A2" || exit 1
step L5 "$FPY" -m pytest -q $P1
step L6 "$FPY" -m pytest -q $P2
step L7 "$FPY" -m pytest -q $P3
step L8 "$FPY" -m pytest -q $P4
cd "$R" || exit 1
step L9 uv run python -I tools/licence_gate.py
step L10 uv run python -I tools/gen_api_reference.py --check
step L11 uv run ruff format --check src tests tools
step L12 uv run ruff check src tests tools
step L13 uv build
step L14 uv run python -I tools/licence_gate.py --wheel dist/eta_chemkit-0.7.1-py3-none-any.whl
echo "b1 done A2=$A2"
```
