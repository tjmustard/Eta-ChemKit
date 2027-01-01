---
slice: OPR.0.7.0.3
candidate_sha: b4efb28c5d6b1a022da2449c3c4b98ca36d78d65
artifact_type: guard
verdict: CLEAR
money_evidence: ruff dev-only table + R12 six checks; 8 red then 36 green; gate
  0 failures; lane parts 1-4 exit 0
---

# Guard proof: OPR.0.7.0.3 ruff-gate

Start 24b41d7. Commit b4efb28. Branch feature/v0.7.0-cli. Q-R = A (ruff 0.17.8, 25 crates).

## Licence record (metadata only; no ruff code opened)
| package | version | licence | how read |
|---|---|---|---|
| ruff | 0.17.8 | MIT | installed dist-info `sboms/ruff.cyclonedx.json` (318 components, 25 non-safe crates) and METADATA; same record as slice 01's guard proof (17 wheels). No source read. |

The 25 crates in the `dev-only` table were generated from that SBOM and equal slice 01's admitted set (TJ's 23 plus unicode-ident and ruff_unicode_names2). Safe list used for "non-safe": MIT, BSD-2/3, Apache-2.0, ISC, Zlib, PSF-2.0, Unlicense, 0BSD, CC0-1.0, BSL-1.0.

## What changed
- pyproject.toml: `[[tool.eta-chemkit.licence-gate.dev-only]]` for ruff (version, licence, decision, 25 bundled crates). `allowed`, `admit`, `lock-only`, `build-time` untouched.
- tools/licence_gate.py: `DevOnly`, `load_config` reads the table, `run(..., export=None)` runs R12's six checks per entry; check 4 runs `uv export --frozen --offline --no-dev --all-extras` (no network); check 5 only when `--wheel` is given.
- tests/test_licence_gate.py: additions only (1 pass case, checks 1-6, stale entry, plus one config-load test). `git diff` shows no removed or edited older line.

## Red run (before the checks existed)
`timeout -s KILL 120 /usr/bin/time -v uv run pytest tests/test_licence_gate.py -q`: 8 failed, 27 passed; 0.20 s, 36.5 MB, exit 1. The 8 failed on `gate.DevOnly` missing.

## Green and lane (each `timeout -s KILL 120 /usr/bin/time -v`; wall / peak RSS / exit)
| command | result | wall | RSS | exit |
|---|---|---|---|---|
| pytest tests/test_licence_gate.py | 36 passed | 0.17 s | 37.5 MB | 0 |
| python -I tools/licence_gate.py | 22 rows, 0 failures; ruff 0.17.8 dev-only, MIT, 25 admitted crates, pass | 0.07 s | 29.3 MB | 0 |
| ruff format --check src tests tools | 78 files formatted | 0.01 s | 28.8 MB | 0 |
| ruff check src tests tools | all checks passed | 0.01 s | 29.2 MB | 0 |
| part 1 (geom) | 604 passed, 1 skipped | 23.24 s | 76.0 MB | 0 |
| part 2 | 1059 passed, 7 skipped | 29.83 s | 170.5 MB | 0 |
| part 3 | 295 passed | 22.41 s | 60.7 MB | 0 |
| part 4 (test_cli) | 432 passed | 15.26 s | 64.9 MB | 0 |
No run over 50 s or 300 MB. Live check 4 exercised the real offline `uv export` (exit 0 inside the gate).

## Ledger
`ensure-node --from-spec`: exit 0, "eta_chemkit: no change". `hypergraph_updater.py --from-diff 24b41d7 --apply --slice OPR.0.7.0.3`: exit 0; nodes eta_chemkit; blast radius agent_skill, eta_chemkit; no lore stale marks. Ledger is tracked and staged.

## Commit and hook
b4efb28: pre-commit ran ruff lint and format on 2 staged .py files, passed. No --no-verify. Explicit paths only.

## Deviations for the auditor
- The gate prints a second `dev-only crates` row listing the crate names, so the summary's package count reads one higher (22) than the packages checked.
- One test beyond the SPEC's eight (`test_project_pyproject_declares_ruff_dev_only_with_25_crates`), a config-load check.
- Check 2 is "named by a [dependency-groups] entry"; reachability only from groups is enforced together with check 3 (dependencies and extras) and check 4 (the no-dev export).
- Check 5 is skipped when no `--wheel` is given; it was covered by a synthetic wheel in tests, not by a real wheel build (no build job run).
- Proof-contract boxes in SPEC left unticked for the auditor.
