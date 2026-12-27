---
id: OPR.0.1.0.1
slice: 01-scaffold-licence-gate
mission: release-0.1.0
status: active
stage: wip
verified: "2026-12-27 against scaffold (hyper_scope slice create)"
created: "2026-12-27"
intent: "Create the installable, MIT-licensed eta-chemkit package skeleton with its locked environment, a minimal README and an exact licence gate over every locked and installed distribution."
depends_on: []
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: compiled
node_id: eta_chemkit
parent: null
hacf_touches: [LICENSE, README.md, pyproject.toml, uv.lock, ".gitignore", src/eta_chemkit/__init__.py, src/eta_chemkit/core/__init__.py, tools/licence_gate.py, tests/test_licence_gate.py]
hacf_oracle: [[uv, sync, "--locked"], [uv, run, python, "-I", tools/licence_gate.py], [uv, run, pytest, tests/test_licence_gate.py, "-q"], [uv, build]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Scaffold and licence gate

## Intent

Create the installable, MIT-licensed `eta-chemkit` package skeleton with its locked environment, a minimal README and an exact licence gate over every locked and installed distribution.

## Covers

US1, US2

## 1. The Confidence Mandate

**Score: 9/10.**

**Precondition (hard): TJ's verdict on OPEN-1** (row `qitem-20261227195737-cf84f1c376b28b70`, PSF-2.0 for `typing-extensions`, and per RT-12 numpy's declared licence expression). Until that row is answered, the builder writes no `uv.lock`, runs no `uv sync`, `uv lock` or install, and does not start this slice. The compile does not wait on it; the build does. If TJ says no, the build stops here (mission R-1) and the lead takes it back to TJ.

Settled: hatchling with dynamic version from `__init__.py` (R19); `hatchling>=1.27` (R16, verify the floor); empty extras (D-11); gate adapted from Eta-RxnCat with attribution (D-12); lock coverage (R10); minimal README (R14, the lead's decision).

Verify at build, each a stop-and-report on failure: (a) the exact hatchling floor that supports PEP 639 `license`/`license-files`; (b) that an empty extra is emitted as `Provides-Extra` in the wheel `METADATA` (else replan D-11); (c) numpy's declared `License-Expression`: if it names any identifier outside the allow-list that TJ's OPEN-1 answer did not admit, stop and report it to the lead.

## Mini-requirements

1. US1: `LICENSE` (MIT, "Copyright (c) 2026 Thomas J. L. Mustard Ph.D."), `README.md` (what the package is, install, licence, status "pre-1.0"), and `pyproject.toml` per mission §3, so that `uv sync` and `uv build` succeed on Linux and the wheel holds `eta_chemkit/`, `LICENSE` and `Provides-Extra: cli`, `oin`, `rdkit`.
2. US1: `src/eta_chemkit/__init__.py` holds `__version__ = "0.1.0"` (the single source, R19) and no exports yet; `src/eta_chemkit/core/__init__.py` exists and is empty apart from a docstring.
3. US2: `tools/licence_gate.py` passes the locked environment (exit 0) and fails (exit 1, naming the package) on each synthetic case in mission US2, including an uninstalled `uv.lock` package missing from the `lock-only` table.
4. US2: the proof holds a licence table derived from `uv.lock` (every package, every marker): name, version, licence, how it was read (installed metadata or index metadata), installed or lock-only; plus numpy's full declared expression and its bundled-licence list, and hatchling's build tree.

## 3. Implementation Plan (Task List)

- [ ] Confirm the OPEN-1 verdict is recorded on its row; record it (quoted) in the proof. Stop if absent.
- [ ] Read only the licence field and LICENSE file of each package to be locked (start from mission §5.6), before reading any of its code; record each.
- [ ] Write `LICENSE` and `README.md`.
- [ ] Write `pyproject.toml`: `[build-system]` hatchling; `[project]` with `dynamic = ["version"]`, `license`, `license-files`, `requires-python = ">=3.12"`, `dependencies`, empty `[project.optional-dependencies]` for `cli`, `oin`, `rdkit`; `[dependency-groups] dev = ["pytest"]`; `[tool.hatch.version] path`; `[tool.hatch.build.targets.wheel] packages = ["src/eta_chemkit"]`; `[tool.eta-chemkit.licence-gate]` (allow-list per D-12 plus only what TJ's OPEN-1 answer admits; `deny = ["ase"]`; a `lock-only` table).
- [ ] Write `src/eta_chemkit/__init__.py` and `src/eta_chemkit/core/__init__.py`; add `.gitignore` entries for `.venv/`, `dist/`, `__pycache__/` if not present.
- [ ] `uv lock`, `uv sync`; derive the lock package list and fill any `lock-only` entries after reading their index licence metadata.
- [ ] Adapt `tools/licence_gate.py` from Eta-RxnCat `tools/licence_gate.py` at `5dd8b20` (read with `git -C <repo> show 5dd8b20:tools/licence_gate.py` only); header names the source repository, path and commit and keeps MIT attribution; exact SPDX parsing with `AND`/`OR`/parentheses, no substring matching; config from `[tool.eta-chemkit.licence-gate]`; reads installed distributions' metadata and `uv.lock`.
- [ ] Write `tests/test_licence_gate.py` with the synthetic-metadata cases (no network, no install).
- [ ] `uv build`; inspect the wheel's file list and `METADATA`.
- [ ] Run the oracle; write the proof.

## 4. The Negative Space (Constraints)

- **DO NOT** start before OPEN-1 is answered, and do not widen the allow-list beyond TJ's answer.
- **DO NOT** add any runtime dependency beyond `pydantic` and `numpy`, or anything to the `cli`, `oin`, `rdkit` extras.
- **DO NOT** read any package's code before its licence is read and recorded; never read OIN-SMILES.
- **DO NOT** write, run, sync or branch in Eta-RxnCat; `git -C <repo> show|log|ls-files` only.
- **DO NOT** put home paths, hostnames or machine-specific setup in tracked files (the gate takes paths from the project root at run time).
- **DO NOT** add a privacy-scan step (it belongs to the pre-push gate) or extend the README beyond its four parts.
- **DO NOT** add public exports to `__init__.py` yet (slice 05).

## Proof contract

- [ ] The OPEN-1 verdict, quoted with its row id, and the licence table derived from `uv.lock`, with numpy's declared expression and bundled list and hatchling's build tree.
- [ ] `uv sync` exit 0 and `uv run python -I tools/licence_gate.py` exit 0 on the locked environment.
- [ ] `uv run pytest tests/test_licence_gate.py` exit 0, with the LGPL, `UNKNOWN`, "PERMITTED", `OR`, `AND`, `ase` and uninstalled-lock-package cases present.
- [ ] `uv build` exit 0; the wheel file list shows `eta_chemkit/__init__.py`, `eta_chemkit/core/__init__.py` and `LICENSE`; `METADATA` shows `License-Expression: MIT` and `Provides-Extra: cli`, `oin`, `rdkit`.
- [ ] `uv run python -c "import eta_chemkit, importlib.metadata as m; assert eta_chemkit.__version__ == m.version('eta-chemkit') == '0.1.0'"` exit 0.
- [ ] A `tomllib` read of `pyproject.toml` shows `project.dependencies` is exactly `pydantic>=2.6` and `numpy>=1.26` (or the raised floors), the three extras are empty lists, and no dependency names `ase`; `README.md` holds the four parts.

## Source material

- `missions/release-0.1.0/SPEC.md` §3, §5.1 (R10, R14, R16, R19, D-11, D-12), §5.6, §6.
- `docs/handoff/v0.1.0.md`; `docs/handoff/Eta-ChemKit_Master_Handoff.md` §2 rule 2.
- Eta-RxnCat `tools/licence_gate.py` at `5dd8b20` (MIT, TJ's own; read-only via `git -C`).
- OPEN-1 row `qitem-20261227195737-cf84f1c376b28b70`.

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- (none) — but gated on TJ's OPEN-1 verdict (see the Confidence Mandate).
