---
id: OPR.0.3.0.5
slice: 05-scan-fixtures-and-release
mission: release-0.3.0
status: active
stage: wip
verified: "2026-12-30 against scaffold (hyper_scope slice create)"
created: "2026-12-30"
intent: "Ship Q-1 B (a generator writing the builders' fixtures and pinned Eta-TSOpt-computed structures, read only by git show, as candidates with provenance for TJ to promote, plus a promoted-file test), then version 0.3.0, the CHANGELOG and the release gates."
depends_on: [OPR.0.3.0.4]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: geom
parent: eta_chemkit
hacf_touches: [tools/build_scan_fixtures.py, tests/test_scan_fixtures.py, ".gitignore", src/eta_chemkit/__init__.py, tests/test_core_asset.py, CHANGELOG.md]
hacf_oracle: [[uv, run, pytest, "-q"], [uv, run, python, "-I", tools/licence_gate.py]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Scan fixture generator, Eta-TSOpt candidates and the v0.3.0 release gates

## Intent

Ship Q-1 B: a project generator that writes the builders' fixtures, and a pinned allow-list of Eta-TSOpt-computed structures read only by `git show`, as candidates with provenance for TJ to promote; a promoted-file test that skips until promotion and then fails on drift or a partial set; then version 0.3.0, the CHANGELOG and the release gates.

## Covers

none: this slice routes fixture files for TJ's promotion and runs the release gates; every user story is delivered by slices 01-04, and its tests re-run here.

## 1. The Confidence Mandate

**Score: 9/10.** TJ's rulings fix the route (Q-1 "B"; the TSOpt structures) and the lead's P-2 fixes the exclusions; mission R1 and R9 fix the mechanics. The candidates' contents are known only from the lead's survey of commit messages, so each is checked at the pinned commit and dropped with a recorded reason if it fails; nothing in the release depends on them.

## Mini-requirements

1. **Generator** `tools/build_scan_fixtures.py`, run as `uv run python -I tools/build_scan_fixtures.py --out <dir> [--tsopt-repo <path>] [--tsopt-commit <sha>]`. It loads `tests/_geometry_builders.py` by file path (`importlib`), relative to the script, so `-I` works. `--tsopt-repo` defaults to the `ETA_TSOPT_REPO` environment variable; `--tsopt-commit` defaults to the module constant `TSOPT_COMMIT = "56a8b81"` (the option exists for tests). No home path, hostname or machine path appears in the file.
2. **Builder part** (always): for each name in `FIXTURES`, write `<out>/builders/<name>.xyz` with `write_xyz`; write `<out>/MANIFEST.json` = `{"builders": [sorted names], "tsopt": [sorted kept names], "dropped": {name: reason}}`. Deterministic: the same inputs give the same files.
3. **TSOpt part** (mission R1), only when a repository is given; absent, print `tsopt: skipped (no --tsopt-repo or ETA_TSOPT_REPO)` and exit 0 after the builder part. A given path that is not a git repository, or lacks the commit, exits 2 with a message naming the fault. The allow-list is a module constant, exactly:
   - `diels_alder_c6_ts` ← `research/cores/v0.6.0/diels_alder_c6_4plus2_v1/ts.xyz`
   - `pd_oa_arcl_scan_f0` ← `research/cores/v0.7.0/measure-2r/pd_oa_arcl/scan.xyz` (first frame only)
   - `sn2_cl_ch3cl_ts` ← `research/priors/own/sn2_cl_ch3cl/ts.xyz`
   - `pyscf_sn2_ts` ← `tests/fixtures/pyscf_sn2/ts.xyz`

   It reads only through `git -C <repo> show <commit>:<path>`, `git -C <repo> show <commit>:SOURCES.yml`, `git -C <repo> rev-parse <commit>:<path>` and `git -C <repo> log --format=%B -1 <commit> -- <path>` (subprocess, argument lists, no shell). A candidate is **dropped** (recorded in `MANIFEST.json` `dropped` and printed) when: its path matches an off-limits pattern (`*heldout*`, `benchmarks/**`, `*restricted/*`, `src/eta_tsopt/library/data/**`, `tests/data/eta_contract*`); eta-tsopt's `SOURCES.yml` at the commit gives no entry or glob covering the path with verdict `own`; its commit message or SOURCES entry mentions `Transition1x` (case-insensitive); or it does not parse. Nothing outside the allow-list is read, ever.
4. **Normalisation** (R1 d): a minimal reader in the generator takes the first frame (count line, comment line, `symbol x y z` lines; extra columns ignored), builds a `ChemicalAsset` (charge 0, multiplicity 1 unless the comment carries ChemKit's `charge=`/`multiplicity=` grammar), and writes `<out>/tsopt/<name>.xyz` with `write_xyz`.
5. **Sidecar** `<out>/tsopt/<name>.provenance.json`: `repository: "https://github.com/tjmustard/Eta-TSOpt"`, `path`, `commit`, `blob` (rev-parse oid), `tsopt_sources_verdict`, `licence: "MIT"`, `frame: 0`, `protected_bonds`. `protected_bonds` is a list of 0-based pairs only when an eta-tsopt record at the same commit, in the same directory as the structure, names the TS partial bonds by atom index; the builder names that file in the proof. Otherwise `null`.
6. **Run it once for the proof**: the builder runs `uv run python -I tools/build_scan_fixtures.py --out tests/candidate_outputs/OPR.0.3.0.5 --tsopt-repo <eta-tsopt path given in the shell, not tracked>` through the host lane, and records its **stdout** (names kept, names dropped with reasons, counts) in the proof. The seat does not open, list or read anything under `tests/candidate_outputs/`.
7. **`.gitignore`**: add `tests/candidate_outputs/OPR.0.3.0.*/` outside the HACF managed block. `git check-ignore tests/candidate_outputs/OPR.0.3.0.5/MANIFEST.json` exits 0.
8. **Tests** `tests/test_scan_fixtures.py` (`pytestmark = pytest.mark.filterwarnings("error")`):
   - Run the generator's builder part into `tmp_path` (by subprocess or by calling its `main(argv)`): the files present are exactly the `FIXTURES` names plus `MANIFEST.json`; each file read with `read_xyz` equals its builder's asset within `1e-9` Å per coordinate (never byte comparison), symbols equal.
   - TSOpt part on a temporary git repository built in `tmp_path` (`git init` with `-c core.hooksPath=/dev/null` and a throwaway `-c user.name=… -c user.email=…@example.invalid` for that repository only): one allowed path with a small hand-written XYZ and a `SOURCES.yml` giving `own`, one allowed path whose verdict is not `own`. The first is kept with a correct sidecar (`commit`, `blob`, `path`), the second dropped with its reason. A non-repository path exits 2; no repository skips with the printed note. The off-limits filter is unit-tested on each pattern.
   - **Promoted files** (mission R9 b): the expected builder names are pinned in the test module. If `tests/fixtures/scan/` does not exist, skip with "awaiting TJ's promotion (Q-1 B)". If it exists, every pinned name must exist under `tests/fixtures/scan/builders/` (a partial set fails) and equal its builder within `1e-9` Å; every `tests/fixtures/scan/tsopt/*.xyz` passes the US1 round trip (`< 1e-6` Å after Kabsch, default order), and each whose sidecar has `protected_bonds` passes the protected property (`select_ring_cut_bond`, both builders' `cut_bonds` and a bond scan along each protected pair never cut a protected bond, or raise `NO_CUTTABLE_BOND`).
9. **Release**: `__version__ = "0.3.0"` in `src/eta_chemkit/__init__.py` and the pinned version test updated; `CHANGELOG.md` gains `[0.3.0]` with Added (zmatrix, ring_scan, `select_ring_cut_bond`, six error codes, the fixture generator), Changed (`numeric_guard` no longer traps underflow; arm lengths and `measure_distance` use scaled norms, so 1e-160 arms raise `DEGENERATE_GEOMETRY` instead of `INVALID_GEOMETRY_INPUT`), and a note that fixture files await TJ's promotion. The ROADMAP move is the scribe's and the lead's at release, not this slice.
10. **Release gates**, each through the host heavy-job lane, command and exit code in the proof: `uv run pytest -q` (full suite; counts); `uv run python -I tools/licence_gate.py`; `git diff 741d750 -- pyproject.toml` shows no change to `dependencies`; `git diff --stat 741d750 -- uv.lock` is empty (else each changed package is licence-checked first and recorded); `uv build` then the wheel listing contains `eta_chemkit/geom/zmatrix.py`, `_graph.py`, `ring_scan.py` and no `tools/` or `tests/`; `uv run python -I -c "import sys, eta_chemkit; assert not any(m.startswith('eta_chemkit.geom') for m in sys.modules)"` exits 0. Informational, recorded: a 36-frame dihedral scan on `cyclooctadecane` and a 3-frame scan on a 200-atom `ring_polygon`, timed.
11. **Licence record** in the proof: eta-tsopt at `56a8b81`, MIT, read by `git -C <repo> show 56a8b81:LICENSE` (re-read by the builder); eta-tsopt `SOURCES.yml` verdict per kept candidate; no new package.

## 3. Implementation Plan (Task List)

- [x] Write `tools/build_scan_fixtures.py` (items 1-5).
- [x] Add the `.gitignore` line (item 7).
- [x] Write `tests/test_scan_fixtures.py` (item 8).
- [x] Bump the version, update the pinned version test, add the CHANGELOG section (item 9).
- [x] Run the generator once into `tests/candidate_outputs/OPR.0.3.0.5` (item 6); record stdout only.
- [x] Run every release gate (item 10) through the host lane; update the `geom` node's `files` through `hyper_ledger.py` if needed and run `hypergraph_updater.py`.
- [x] Write the proof: gates, the generator's stdout, kept/dropped candidates with reasons, the licence record, timings.

## 4. The Negative Space (Constraints)

- **DO NOT** read any eta-tsopt path outside the allow-list, any held-out path, `benchmarks/**`, or anything Transition1x-derived; never read eta-tsopt at HEAD or through the working tree; never write, branch, run tests or sync an environment in eta-tsopt.
- **DO NOT** put the eta-tsopt path, a home path or a hostname in any tracked file.
- **DO NOT** open, list, read or commit anything under `tests/candidate_outputs/`; **DO NOT** write `tests/fixtures/` or promote anything; only TJ promotes.
- **DO NOT** write `SOURCES.yml` entries for fixture files in this slice (they come with the commit that adds promoted files).
- **DO NOT** byte-compare XYZ files or use a random number generator.
- **DO NOT** make the release wait on promotion, or skip a gate.
- **DO NOT** touch `Eta_Scripts`, `~/Documents` or OIN-SMILES; do not search `~`.
- **DO NOT** add a dependency, edit `docs/handoff/`, or push (the push follows TJ's release rule after the gate passes, by the lead).

## Proof contract

- [x] `uv run pytest -q` exits 0 through the host lane; counts recorded; `tests/test_scan_fixtures.py` shows the promoted-file test skipped with its reason.
- [x] The generator tests pass: builder files equal builders within `1e-9` Å; the temporary-repository TSOpt test keeps one and drops one; exit 2 and skip behaviours shown.
- [x] The generator's real run is recorded (stdout): kept and dropped TSOpt candidates with reasons; `git check-ignore` exits 0 for the output.
- [x] `uv run python -I tools/licence_gate.py` exits 0; `dependencies` and `uv.lock` unchanged since `741d750`.
- [x] The wheel holds the three new modules and no `tools/`; `import eta_chemkit` imports no `geom` module.
- [x] `__version__ == "0.3.0"`; `CHANGELOG.md` has `[0.3.0]` with the Changed entry for C-3.
- [x] The licence record names eta-tsopt `56a8b81` MIT and each kept candidate's verdict.

## Source material

- `missions/release-0.3.0/SPEC.md` §2 (Q-1, the TSOpt ruling, P-2), §5.1 R1, R9, R18; §8.
- `tests/_geometry_builders.py` (slice 02); `src/eta_chemkit/core/io_xyz.py` (`read_xyz`, `write_xyz`); `tools/licence_gate.py`.
- Eta-TSOpt at `56a8b81` (MIT), allow-listed paths only, by `git show`.

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- OPR.0.3.0.4 (ring_scan and exports; every earlier slice through it).
