---
id: OPR.0.7.0.3
slice: 03-ruff-gate
mission: release-0.7.0
status: active
stage: wip
verified: "2027-01-01 against scaffold (hyper_scope slice create)"
created: "2027-01-01"
intent: "Add the licence gate's dev-only table with ruff's entry and mission R12's six checks in tools/licence_gate.py, each with a passing case and a failing test, so ruff can never reach the runtime environment, an extra or a wheel, and a version bump cannot pass without its crate list."
depends_on: [OPR.0.7.0.2]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: eta_chemkit
parent: null
hacf_touches: [pyproject.toml, tools/licence_gate.py, tests/test_licence_gate.py]
hacf_oracle: [[timeout, "-s", KILL, "120", /usr/bin/time, "-v", uv, run, pytest, tests/test_licence_gate.py, "-q"], [uv, run, python, "-I", tools/licence_gate.py], [uv, run, ruff, format, "--check", src, tests, tools], [uv, run, ruff, check, src, tests, tools]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: The licence gate's dev-only table for ruff

## Intent

Add the `dev-only` licence-gate table with ruff's entry and teach `tools/licence_gate.py` mission R12's six checks, each with a passing case and a failing test, so ruff can never reach the runtime environment, an extra or a wheel, and a version bump cannot pass without its crate list.

## Covers

US1

## 1. The Confidence Mandate

**Score: 9/10.** Mission R12 states the six checks and defines the runtime environment as `uv export --frozen --no-dev --all-extras`; the existing `build-time` table (pathspec) is the nearest pattern in the same file; the code is already restyled, so the hook passes on clean code. The point short of 10 is where the installed ruff's SBOM sits in its `dist-info`, which the builder locates as metadata; if it is absent there, check (6) reads it from the wheel cache path `uv` records, or the slice stops for the lead.

## Mini-requirements

1. **Table** in `pyproject.toml`: `[[tool.eta-chemkit.licence-gate.dev-only]]` with `package = "ruff"`, `version = "<V>"` (slice 01's), `licence = "MIT"`, `bundled = [{crate = "...", licence = "..."}, ...]` (the admitted set of mission Q-R, as recorded in slice 01's proof), `decision = "TJ ruff A (qitem-20270101095705-6b162491b0601fa9)"`.
2. **Checks** in `tools/licence_gate.py` (R12), a dev-only package passes only when: (1) `uv.lock` holds it at exactly `version`; (2) it is reachable only from `[dependency-groups]`; (3) it is absent from `project.dependencies` and every extra; (4) it is absent from `uv export --frozen --no-dev --all-extras` output; (5) under `--wheel`, absent from the wheel's `Requires-Dist` and file list; (6) when installed in the running env, its `dist-info` SBOM crate list (names and licences) equals `bundled`. A stale entry (not locked, or another version) fails. Each failure prints which check and exits non-zero as the gate's other failures do.
3. **Tests** in `tests/test_licence_gate.py` (additions only): one pass case, and one failing case per check (1)-(6) plus the stale entry, built from synthetic lock, pyproject, export and wheel fixtures in `tmp_path` the way the file's `build-time` tests are built.
4. The gate's `allowed` list and its other tables are unchanged.

## 3. Implementation Plan (Task List)

- [x] Write the failing tests first (item 3); run through the lane and record which fail.
- [x] Add the table (item 1) and the checks (item 2).
- [x] Run the oracle commands through the lane; ruff format and check on `src tests tools`.
- [x] `hypergraph_updater.py --from-diff`; write the proof with `hyper_spec.py proof`.

**Operating notes.** Every test run goes through the host heavy-job lane under `timeout -s KILL 120 /usr/bin/time -v`. Stage explicit paths only. No push.

## 4. The Negative Space (Constraints)

- **DO NOT** widen `allowed`, change the `admit`, `lock-only` or `build-time` tables, or edit existing tests in `tests/test_licence_gate.py`.
- **DO NOT** let the gate network-fetch anything; check (4) runs `uv export --frozen` offline.
- **DO NOT** read ruff's code; the SBOM is metadata.
- **DO NOT** use `git commit --no-verify`.

## Proof contract

- [ ] US1 (gate): the new tests fail before the checks exist (recorded), then `tests/test_licence_gate.py` passes through the lane with one passing and seven failing-case tests added.
- [ ] US1 (live): `uv run python -I tools/licence_gate.py` exits 0 in the synced dev env, printing ruff as a dev-only package checked at `<V>` with its admitted crates (mission Q-R).
- [ ] `ruff format --check` and `ruff check` exit 0 on `src tests tools`; `git diff` shows no change to older tests except additions in `tests/test_licence_gate.py`.

## Source material

- `missions/release-0.7.0/SPEC.md` R12, §5.9.
- `tools/licence_gate.py` (its `build-time` handling), `tests/test_licence_gate.py`, slice 01's proof (the version and crate record).

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- OPR.0.7.0.2 (restyled code, so the hook passes on this slice's `.py` files).
