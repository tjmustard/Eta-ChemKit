---
id: OPR.0.7.0.9
slice: 09-skill
mission: release-0.7.0
status: active
stage: wip
verified: "2027-01-01 against scaffold (hyper_scope slice create)"
created: "2027-01-01"
intent: "Write skills/eta-chemkit/SKILL.md for one-script CodeMode use with one runnable tested example, and generate API_REFERENCE.md from the live API and COMMANDS with tools/gen_api_reference.py, whose --check and tests/test_api_reference.py pass on the locked env, the lowest-direct floor env and CPython 3.13 and 3.14 (mission R11, R18, R19)."
depends_on: [OPR.0.7.0.11]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: agent_skill
parent: eta_chemkit
hacf_touches: ["skills/eta-chemkit/**", tools/gen_api_reference.py, tests/test_api_reference.py]
hacf_oracle: [[timeout, "-s", KILL, "120", /usr/bin/time, "-v", uv, run, pytest, tests/test_api_reference.py, "-q"], [timeout, "-s", KILL, "120", /usr/bin/time, "-v", uv, run, pytest, tests/test_bond_rules.py, tests/test_bond_rules_tsopt.py, tests/test_core_asset.py, tests/test_core_elements.py, tests/test_element_data_quantities.py, tests/test_formal_charges.py, tests/test_graph_key.py, tests/test_isomorphism.py, tests/test_lazy_exports.py, tests/test_licence_gate.py, tests/test_preflight_valence.py, tests/test_preflight_validator.py, tests/test_scan_fixtures.py, tests/test_topology_diff.py, tests/test_topology_stereo.py, tests/rdkit_check, tests/test_api_reference.py, "-q"], [timeout, "-s", KILL, "120", /usr/bin/time, "-v", uv, run, pytest, tests/test_cli.py, "-q"], [uv, run, python, "-I", tools/gen_api_reference.py, "--check"], [uv, run, python, "-I", tools/licence_gate.py]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: The agent CodeMode skill and its generated, drift-proof API reference

## Intent

Write `skills/eta-chemkit/SKILL.md` for one-script CodeMode use with one runnable, tested example, and generate `skills/eta-chemkit/API_REFERENCE.md` from the live API and `COMMANDS` with `tools/gen_api_reference.py`, whose `--check` and `tests/test_api_reference.py` pass on the locked env, the lowest-direct floor env and CPython 3.13 and 3.14 (mission R11, R18, R19).

## Covers

US13, US14

## 1. The Confidence Mandate

**Score: 9/10.** §5.7, R11, R18 and R19 fix the skill's content, the generator's formatters and exit codes, the checks on the marker and frontmatter, and the four environments; the generator is standard library plus `eta_chemkit`, so no new licence enters the lock. The point short of 10 is the 3.13, 3.14 and floor environments: whether every locked package installs on 3.13 and 3.14 from `uv export --frozen`, and whether any rendering differs across them, is known only when they are built; a package that will not install, or a difference the formatter cannot remove, is a stop for the lead.

## Mini-requirements

1. **`SKILL.md`** (§5.7, Q-7 A, US13): Agent Skills frontmatter with `name: eta-chemkit` and a non-empty `description` of at most 1,024 characters; about one page: when to use ChemKit; "write one Python script that imports `eta_chemkit`; do not chain `eta-chem` calls"; the import map; faults (`ChemKitError.payload`, an `ErrorPayload`); 0-based indices; engines external, never auto-installed; R5's joint exit rule for `run` (exit 1: read `record.status` and `record.errors`, including an absent xtb/pyscf; exit 3 `MISSING_OPTIONAL_BACKEND`: no runner, `mace`/`uma`); R7's `mode` sentence; a pointer to `eta-chem` and `API_REFERENCE.md`.
2. **The example** (R18): exactly one `<!-- runnable-example -->` line, directly before one fenced `python` block, that reads two XYZ files, runs `preflight`, `kabsch_align` and `diff_topology`, and prints JSON. The test extracts the block, runs it with `sys.executable -I` against two XYZ files it writes to `tmp_path` (paths passed as `sys.argv`), asserts exit 0 and that stdout parses as JSON, and asserts every `eta_chemkit` name the block imports resolves (by `ast` over the block).
3. **R18 checks**, in `tests/test_api_reference.py`: a helper counts markers and checks adjacency; tests show zero markers, two markers and a marker not followed by a `python` fence each fail; frontmatter `name` matches `^[a-z0-9]+(-[a-z0-9]+)*$` and equals the directory name `eta-chemkit`; `description` is non-empty and at most 1,024 characters; `SKILL.md` contains R5's and R7's statements.
4. **`tools/gen_api_reference.py`** (§5.7, R11): standard library plus `eta_chemkit`; deterministic, no timestamps; writes `API_REFERENCE.md`, or with `--check` exits 0 when the file equals the rendering and 1 on any difference. Content: for `eta_chemkit`, `.geom`, `.validators`, `.runners`, `.logging`, `.adapters` and `.cli`, `__all__` sorted; callables with parameters rendered from `inspect.signature` (names, kinds, defaults) and annotations from `typing.get_type_hints(include_extras=True)` through its own formatter (builtins and `typing` constructs by name, classes by `__qualname__`, `X | None`, `Literal[...]` by values, sets sorted); model fields; constants `TASKS`, `PROFILES`, `TIERS`, `STATUSES` and `BOND_RULES` keys; the first docstring line; every `ERROR_CODES` entry; the CLI rendered from `COMMANDS` (never argparse's private attributes). Defaults by its own formatter (None, bool, int, float `repr`, str `repr`, tuples, enums as `Enum.NAME`); any other value, or any rendering containing `0x`, exits **2** naming the object. Never `str(inspect.signature(...))` or a pydantic repr.
5. **Drift tests** (US14) in `tests/test_api_reference.py`: `--check` exits 0 on the committed file; the rendering is byte-identical across two runs; with the live API monkeypatched in-process, the rendering differs from the committed file when a public name, a signature, a model field, an `ERROR_CODES` entry or a CLI option is added, removed or changed (one case each); the formatter exits 2 on an unknown default and on a `0x` rendering.
6. **`API_REFERENCE.md`** is written only by the generator, never by hand.
7. **R11 environments:** `--check` and `tests/test_api_reference.py` exit 0 on (a) the locked env (3.12.16); (b) the ADR-0004 lowest-direct floor env; (c) CPython 3.13 and (d) 3.14 envs built in a scratch directory outside the repository from `uv export --frozen`, with interpreters from `uv python` (CPython, PSF-2.0). `uv.lock` and `.venv` are unchanged (sha256 before and after in the proof). Every package version installed that is not in `uv.lock` has its licence read first (licence field and LICENSE file only) and recorded in the proof: package, version, licence, how it was read. A licence outside the project's rule is a stop for the lead.
8. **R19 / R20:** `skills/` stays outside ruff (R4's config); `tools/gen_api_reference.py` and `tests/test_api_reference.py` are restyled by slice 02 later (replan R22); the generator's output must not depend on its own formatting. `tests/test_api_reference.py` joins part 2 (R20); part 2 is measured through the lane under 120 s.

## 3. Implementation Plan (Task List)

- [x] Write `tests/test_api_reference.py` first (items 2, 3, 5); run it through the lane and record the failures.
- [x] `tools/gen_api_reference.py` with its formatters (item 4); generate `API_REFERENCE.md` (item 6).
- [x] `SKILL.md` with the marked example (items 1-2).
- [x] Run `tests/test_api_reference.py`, part 2 (with it) and `tests/test_cli.py` through the lane, separately; `gen_api_reference.py --check`; the licence gate.
- [x] Build and run the floor, 3.13 and 3.14 envs outside the repo through the lane, recording licences first (item 7).
- [x] `hypergraph_updater.py --from-diff` (creates the proposed `agent_skill` node per mission §5.8); write the proof with `hyper_spec.py proof`.

**Operating notes.** ruff is not installed until slice 01 runs after slice 09 (mission R22), so the pre-commit hook's "ruff not found" skip is expected; slice 02 restyles this slice's files later. Every test run goes through the host heavy-job lane under `timeout -s KILL 120 /usr/bin/time -v`, one part per command, never the whole suite; the env builds of item 7 go through the lane too; the proof records counts, wall time and max RSS. Stage explicit paths only. No push. No `--no-verify`.

## 4. The Negative Space (Constraints)

- **DO NOT** hand-edit `API_REFERENCE.md`, or render from `str(inspect.signature(...))`, pydantic reprs, or any framework object (argparse, typer or click); the CLI section comes from `COMMANDS` only.
- **DO NOT** describe `eta-chem` without its install line: `SKILL.md`'s pointer to `eta-chem` says it needs `pip install 'eta-chemkit[cli]'` and that without it the command exits 3 with `MISSING_OPTIONAL_BACKEND` (R23).
- **DO NOT** change `uv.lock`, `.venv` or `pyproject.toml` for R11's runs; build the other envs outside the repository.
- **DO NOT** read any package's code before its licence is confirmed safe; record each check.
- **DO NOT** change `core`, `geom`, `validators`, `runners`, `logging`, `adapters` or `cli` to make the reference render; a needed change there is a stop for the lead.
- **DO NOT** lint or restyle `skills/`. **DO NOT** edit any older test. **DO NOT** use `git commit --no-verify`.

## Proof contract

- [ ] US13: frontmatter `name: eta-chemkit` and a non-empty `description` of at most 1,024 characters; exactly one marker directly before a `python` block that runs under pytest and exits 0; every imported name resolves; R5's and R7's statements present; the zero-marker and two-marker cases fail the check.
- [ ] US14: `gen_api_reference.py --check` and `tests/test_api_reference.py` exit 0 on the locked env, the floor env, 3.13 and 3.14; the add/remove/change cases for a name, a signature, a model field, an `ERROR_CODES` entry and a CLI option each fail without regeneration.
- [ ] Licence record for every interpreter and package version not in `uv.lock`; `uv.lock` and `.venv` sha256 unchanged.
- [ ] `tests/test_api_reference.py`, part 2 and `tests/test_cli.py` pass through the lane under 120 s; the licence gate exits 0.

## Source material

- `missions/release-0.7.0/SPEC.md` §5.5, §5.7, US13, US14, R5, R7, R11, R14, R18, R19, R20, Q-7; lore ADR-0004 (the lowest-direct floor).
- `src/eta_chemkit/cli/main.py` (`COMMANDS`), `src/eta_chemkit/core/errors.py` (`ERROR_CODES`).

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- OPR.0.7.0.11 (replan R23: the Typer front end is final and every command and option in `COMMANDS` is final, so the skill and the reference describe the released CLI).
