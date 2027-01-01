---
slice: OPR.0.3.1.1
candidate_sha: 73603f4
artifact_type: guard
verdict: CLEAR
money_evidence: "OPR.0.3.1.1 proof: RDKit check environment, licence record and
  source facts (builder guard evidence re-registered; content unchanged)"
---

# OPR.0.3.1.1 proof: RDKit check environment, licence record and source facts

Start `29e42cd`. No change under `src/`, `tests/`, `pyproject.toml` or `uv.lock`; the only tracked additions are `tools/rdkit_check/requirements.txt` and this proof directory.

## Runs (by hand under the operator grant, row qitem-20270101021342-7ea0d69a55d53b17)

Each as `timeout -s KILL 120 /usr/bin/time -v <cmd>`, once, in order, nothing beside it; my queued ticket `opr-0-3-1-1-compile` was stopped first, and no chemkit process ran before each (the auditor's test run had finished). None killed. The scratch venv is `<scratch>/rdkit-venv`, outside every repository.

| # | Job | Command | Wall | Max RSS | Exit |
|---|---|---|---|---|---|
| 1 | compile | `uv pip compile --generate-hashes --no-header --python-platform x86_64-manylinux_2_28 --python-version 3.12 <input> -o <scratch>/requirements.out` | 0.07 s | 28.8 MB | 0 |
| 2 | install | `uv venv <scratch>/rdkit-venv --python 3.12 && uv pip install --python <venv>/bin/python --require-hashes -r tools/rdkit_check/requirements.txt` | 0.21 s | 32.1 MB | 0 |
| 3 | smoke | `<venv>/bin/python -I smoke.py` | 0.04 s | 39.5 MB | 0 |

Both uv runs were near-instant because the wheels were already in uv's cache. The committed `requirements.txt` is the compile output with the `# via` annotation lines removed (they named the scratch input path) and a header added; the install with `--require-hashes` succeeded from it (Resolved 3 packages), so the hashes verify. Three pins: `numpy==2.5.5` (the version `uv.lock` holds), `pillow==13.0.0`, `rdkit==2026.9.2`; no home path in the file.

The slice's own oracle (`uv pip install --dry-run --require-hashes ... --python-platform x86_64-manylinux_2_28`) is a fourth uv run that the grant did not list, so I did not run it; the real install above is the stronger check.

## Smoke run

One-line-style script (water from an XYZ block, `rdDetermineBonds.DetermineConnectivity`), output:

```
bonds [(0, 1), (0, 2)]
rdkit 2026.09.2
```

Water's two O-H bonds. The version string RDKit prints is `2026.09.2`, its own spelling of `2026.9.2` (the distribution version).

## Licence record

`proof/04-guard.md`: every distribution and every file in `numpy.libs/` (1), `pillow.libs/` (18) and `rdkit.libs/` (86) with upstream, licence, option taken and where read. **Stop-rule outcome: four entries need TJ** (Eigen compiled into RDKit, InChI archive licence, Murtagh `hc`, ChemDraw library), listed as lettered questions A-D there; nothing else is copyleft-only or unidentified. Per the lead's note the slice is finished around them, not stopped.

## RDKit facts

`proof/03-guard.md` (written earlier): licence read first, every mission section 1 fact confirmed, with one refinement (hash cell index truncates toward zero on the double coordinate) and one unknown (whether `removeBond` keeps adjacency order); no contradiction of section 1 or R8.

## Proof contract

- `requirements.txt`: exact hashed pins, no home path; install with `--require-hashes` exit 0 (jobs above).
- Licence record: complete per file; stop-rule outcome stated (four entries, questions A-D).
- Facts record: answers 4(a)-(e) with locators.
- Smoke: water's two O-H bonds and the RDKit version.
