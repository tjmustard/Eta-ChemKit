---
id: OPR.0.7.0.1
slice: 01-ruff-pin
mission: release-0.7.0
status: active
stage: wip
verified: "2027-01-01 against scaffold (hyper_scope slice create)"
created: "2027-01-01"
intent: "Pin ruff in the dev dependency group with its hashes in uv.lock, record its licence and the bundled crate list of every Linux and macOS ruff wheel the lock lists (each equal to the set TJ admits, or stop), and add mission R4's final [tool.ruff] configuration, changing no .py file."
depends_on: [OPR.0.7.0.9]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: eta_chemkit
parent: null
hacf_touches: [pyproject.toml, uv.lock]
hacf_oracle: [[uv, lock, "--check"], [timeout, "-s", KILL, "120", /usr/bin/time, "-v", uv, run, pytest, tests/test_licence_gate.py, "-q"], [uv, run, python, "-I", tools/licence_gate.py], [uv, run, ruff, "--version"]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: ruff pinned dev-only, its licence record and config

## Intent

Pin ruff in the dev dependency group with its hashes in `uv.lock`, record its licence and the bundled crate list of every Linux and macOS ruff wheel the lock lists (each equal to the set TJ admits, or stop), and add the final `[tool.ruff]` configuration of mission R4, changing no `.py` file.

## Covers

US1

## 1. The Confidence Mandate

**Score: 9/10.** TJ's ruff ruling A fixes the conditions; mission R4 fixes the configuration and R12 the platform read; no `.py` file changes, so the pre-commit hook lints nothing in this slice's commit. The point short of 10 is external and known: no ruff release bundles exactly TJ's 23 (the builder's two stops; 0.15.13-0.17.8 carry 24-25, older wheels ship no SBOM), so this slice is blocked on TJ's letter (mission Q-R, R22). It runs after slice 09 once he answers A; under B it is closed as deferred.

## Mini-requirements

1. **Licence first.** Before ruff is added to the project: `<V>` is 0.17.8 under Q-R A (its 14-wheel record is in row `qitem-20270101102304-a77a5b49`; re-read here as metadata only, not copied), or the release TJ's answer names. Download its wheels for Linux x86_64 and aarch64 (manylinux and musllinux where the lock lists them) and macOS x86_64 and arm64 into a scratch directory outside the repository. From each wheel read only: the `License-Expression`/`License` metadata, the LICENSE file, and the bundled SBOM / third-party notice (by name inside the archive). Nothing else in the wheel is opened; ruff's code is not read.
2. **The record.** The proof carries a table: package, version, licence, how read; then, per wheel filename, the crate list (name, licence) and whether it equals the admitted set (mission Q-R: TJ's 23 under his ruling A; under an extension to 25, also `unicode-ident` ((MIT OR Apache-2.0) AND Unicode-3.0) and `ruff_unicode_names2` ((MIT OR Apache-2.0) AND Unicode-DFS-2016)). TJ's 23: 3 MPL-2.0 (colored, option-ext, version-ranges), 1 WTFPL (terminfo), 18 Unicode-3.0 (the icu_* / zerovec family), 1 Apache-2.0 WITH LLVM-exception (ar_archive_writer). Any wheel whose set differs (a crate added, removed or relicensed) stops the slice: record it, change nothing in the repository, and hand the difference to the lead.
3. **Pin.** `[dependency-groups] dev = ["pytest", "ruff==<V>"]`; `uv lock` then shows ruff with its hashes; `uv sync` installs it. Nothing else in `uv.lock` changes (diff shown). Not in `dependencies`, not in any extra.
4. **Config** (mission R4, verbatim): `[tool.ruff]` `target-version = "py312"`, `line-length = 100`, `extend-exclude = [".agents", "docs", "spec", "missions", "lore", "skills"]`; `[tool.ruff.lint]` `select = ["E4", "E7", "E9", "F"]`, `unfixable = ["F401"]`; `[tool.ruff.format]` defaults. No `ignore` or `per-file-ignores` yet (slice 02 adds listed ones).
5. **Baseline numbers** for slice 02 (recorded, nothing changed): `uv run ruff format --check src tests tools` file count, `uv run ruff check --statistics src tests tools` per rule.
6. **The gate still passes** as it is (`uv run python -I tools/licence_gate.py` exit 0: ruff's own licence is MIT). The dev-only table comes in slice 03 (after the restyle, because its code is `.py`).
7. **Hook.** After `uv sync`, `.venv/bin/ruff` exists; the slice's commit stages only `pyproject.toml` and `uv.lock`, and the hook's output (no staged `.py` file) is quoted in the proof.

## 3. Implementation Plan (Task List)

- [x] Download the ruff `<V>` wheels to a scratch directory outside the repository; read the licence metadata, LICENSE and SBOM of each; write the record (items 1-2). Stop here on any difference.
- [x] Add the pin and the config to `pyproject.toml`; `uv lock`; `uv sync`; show the `uv.lock` diff (items 3-4).
- [x] Record the baseline numbers (item 5).
- [x] Run the oracle commands through the lane (the licence gate test file and the gate).
- [x] Commit `pyproject.toml` and `uv.lock` by explicit path; quote the hook's output (item 7); write the proof with `hyper_spec.py proof`.

**Operating notes.** Every test run goes through the host heavy-job lane under `timeout -s KILL 120 /usr/bin/time -v`. Stage explicit paths only. No push.

## 4. The Negative Space (Constraints)

- **DO NOT** change any `.py` file, run `ruff format` or `ruff check --fix` on the repository (slice 02 does).
- **DO NOT** open any file inside a ruff wheel other than its licence metadata, LICENSE and SBOM / third-party notice.
- **DO NOT** add ruff to `dependencies` or an extra, or widen the gate's `allowed` list.
- **DO NOT** proceed past item 2 when any wheel's crate set differs from the admitted set (Q-R).
- **DO NOT** use `git commit --no-verify`.

## Proof contract

- [ ] US1 (record): the licence table and, per Linux and macOS wheel, the crate list read from its SBOM, each equal to the admitted set (Q-R).
- [ ] US1 (pin): `ruff==<V>` is in the dev group only, `uv.lock` holds its hashes, `uv lock --check` exits 0, and the `uv.lock` diff adds ruff and nothing else.
- [ ] `[tool.ruff]` equals mission R4's configuration; the baseline numbers are recorded; `uv run ruff --version` prints `<V>`.
- [ ] `tests/test_licence_gate.py` and `tools/licence_gate.py` exit 0 through the lane; the commit holds no `.py` file and its hook output is quoted.

## Source material

- `missions/release-0.7.0/SPEC.md` §2 (TJ's ruff ruling, the 23 crates), R4, R12, R20.
- `pyproject.toml`, `uv.lock`, `.agents/scripts/pre-commit` (the ruff step, read only).

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- OPR.0.7.0.9 (replan R22: the ruff slices run after the CLI and the skill, so the restyle covers them). Blocked until TJ answers Q-R; under B this slice closes as deferred (`hyper_scope.py slice close`).
