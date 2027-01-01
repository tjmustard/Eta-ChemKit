---
intent: 'Release v0.7.0: a deterministic eta-chem CLI whose --json output parses as ChemKit models, with lazy imports, and an agent CodeMode skill whose API reference cannot drift from the code'
hacf_schema: 1
hacf_type: SuperPRD
hacf_status: draft
lore_refs: [ADR-0003, ADR-0004, ADR-0005, ADR-0030, ADR-0031, ADR-0033, ADR-0034, ADR-0040]
---

# SuperPRD: v0.7.0, the deterministic CLI (`eta-chem`) and the agent CodeMode skill

Source of intent: `docs/handoff/v0.7.0.md` (read, not edited), with the Master Handoff §2 and §3 and
`docs/Living_Master_Plan.md` (objectives 2 and 3). Built state is v0.6.0 (main `4ccf30c`, tag
`v0.6.0`). Branch `feature/v0.7.0-cli`. Lead's brief: `qitem-20270101095213-f2dda0e575bae8a9`.

No lore node is binding (`python3 .agents/scripts/hyper_lore.py list --json`: every node is PROPOSED
with `origin: agent`). The cited nodes are context the draft stays consistent with.

## 1. Introduction & Goals

**Problem.** Every ChemKit capability is reachable only from Python. Two callers need something else:
a shell user or agent that wants one answer from one file (is this geometry sane, did this
optimisation change the molecule), and an agent that should write one Python script against the SDK
instead of chaining tool calls but has no compact, trustworthy description of the SDK to work from.

**Solution.**
1. `eta-chem`, a thin command-line layer over the **existing public API only**: `validate`, `diff`,
   `align`, `scan dihedral`, `zmat convert`, `run`. It adds no science, no error codes and no file
   formats. With `--json` each command writes exactly one JSON document that parses as a ChemKit
   Pydantic model, and its exit status says which model that is.
2. `eta-chem --help` loads no numpy, pydantic, scipy, engine or RDKit code, proven by a module-import
   test, not a stopwatch.
3. `skills/eta-chemkit/SKILL.md` teaches an agent to write a single Python script importing
   `eta_chemkit`; `skills/eta-chemkit/API_REFERENCE.md` is **generated** from the live public API and
   checked by a test, so it cannot drift.

**Audience.** Agents running CodeMode workflows (`eta-skills`), shell users, and the later
v0.9.1/v0.9.2 migrations of Eta-RxnCat and Eta-TSOpt, which will call the same commands.

## 2. Confidence Mandate

**Score: 8/10.** The handoff fixes the commands, the files and the three acceptance criteria, and
every command maps onto a function that exists and whose result model round-trips through JSON
(measured below). Two points short: typer's tree contains one licence outside the project's
allow-list (Q-1, TJ's word), and macOS can only be claimed by construction from this Linux host (Q-6).

**Measured, not assumed (2027-01-01, this host, `uv run python`):**
- `import eta_chemkit` today loads `numpy`, `pydantic` and `pydantic_core` (`eta_chemkit.core`
  costs 104 ms cumulative in `-X importtime`). Any module under `src/eta_chemkit/cli/` runs
  `eta_chemkit/__init__.py` first, so the `--help` budget is unreachable without Q-2.
- `T.model_validate_json(m.model_dump_json()) == m` holds for `ChemicalAsset`, `ValidationReport`,
  `TopologyDiffResult`, `AlignmentResult`, `ScanFrame`, `ZMatrixRow` and the asset
  `zmatrix_to_xyz` returns (H2O2 from `read_xyz`).
- `import typer` (0.35.0) loads `typer`, `annotated_doc`, `shellingham` and not pydantic; a
  two-command app's `--help` additionally loads `rich`, `markdown_it` and `pygments`. No numpy.
- `preflight(profile="ts_guess")` requires non-empty `active_bonds` (`preflight.py:135`), so the
  handoff's `--profile ts_guess` needs a way to pass them (D-4).
- `scan_dihedral` defaults to `mode="double"`; the handoff's `[--double-ended]` reads as opt-in (Q-4).
- `zmatrix_to_xyz(rows, charge, multiplicity)`: a list of rows alone cannot round-trip (Q-5).

### Questions for TJ (lettered; the recommended default is first)

- **Q-1 (licence, TJ's word needed).** `shellingham` 1.5.4, a required dependency of typer, is
  **ISC** (§5.6). ISC is permissive and on the culture's safe list, but outside the Master Handoff
  §2 rule 2 list (MIT, Apache-2.0, BSD-2/3) and the gate's `allowed`.
  **A (recommended):** admit ISC for `shellingham` only, as a package-scoped `[[admit]]` like
  typing-extensions, and build on Typer as the handoff names. **B:** argparse from the standard
  library; `[cli]` stays empty and no package enters the lock. **C:** Typer with `shellingham`
  removed by a uv override (not recommended: typer declares it required).
  *Until TJ answers, the pipeline builds as if B:* slice 01 is written so the command layer is
  framework-neutral (§5.2), and the swap to A touches `cli/main.py`, `pyproject.toml` and the gate
  table only.
- **Q-2 (import budget).** **A (recommended):** make the 12 core names in `eta_chemkit/__init__.py`
  lazy through the existing `_LAZY` map (ADR-0040's pattern), so `import eta_chemkit` loads neither
  numpy nor pydantic; `__version__` stays eager. **B:** keep core eager and let the budget admit
  numpy and pydantic (about 105 ms). **C:** put the CLI in a separate top-level package
  (`eta_chemkit_cli`), departing from the handoff's `src/eta_chemkit/cli/main.py`.
- **Q-3 (JSON shape).** **A (recommended):** each command writes the existing model its API returns
  (`ValidationReport`, `TopologyDiffResult`, `CalculationRecord`, `ChemicalAsset`, `ErrorPayload`);
  the three commands whose API returns several values get one small frozen CLI model built only
  from existing models (`AlignOutput`, `ScanOutput`, `ZMatrixOutput`, §5.4). **B:** one envelope
  (`{command, ok, result, error}`) around every command. A keeps the v1.0.0 freeze list (which
  names the five models above) nearly as it is; B adds a sixth schema to freeze.
- **Q-4 (scan default).** **A (recommended):** `--double-ended/--single-ended`, default
  double-ended, matching `scan_dihedral(mode="double")` so CLI and SDK agree. **B:** the handoff's
  literal reading: single-ended by default, `--double-ended` opts in.
- **Q-5 (`zmat convert --to-xyz` input).** **A (recommended):** the input is a `ZMatrixOutput` JSON
  file, exactly what `--to-zmat --json` writes, so the pair round-trips; no new text format.
  **B:** define a text Z-matrix format (new format, outside "no new science").
- **Q-6 (macOS).** **A (recommended):** Linux is proven by the tests on this host; macOS is claimed
  by construction (pathlib, no shell, no OS-specific calls, §5.9) and recorded as *unverified* in
  the CHANGELOG until v0.9.0's CI matrix; the release slice hands TJ a three-command check he may
  run on a Mac. **B:** TJ runs that check on a Mac before the release slice closes.
- **Q-7 (skill format).** **A (recommended):** `SKILL.md` uses Agent Skills frontmatter (`name`,
  `description`) and a short body. **B:** TJ supplies the `eta-skills` manifest schema first.

### Settled by TJ (quoted from the lead's rows; do not re-ask)

- **ruff = A** (lead addendum `qitem-20270101095720-4c879b2c128b068d`, TJ's answer on advisor row
  `qitem-20270101095705-6b162491b0601fa9`): "ruff (MIT) is allowed as a dev-only tool, pinned, even
  though its wheel bundles 23 Rust crates outside the safe list": 3 MPL-2.0 (colored, option-ext,
  version-ranges), 1 WTFPL (terminfo), 18 Unicode-3.0 (the icu_* / zerovec family), 1 Apache-2.0
  WITH LLVM-exception (ar_archive_writer). Conditions: never shipped, bundled or imported by
  eta_chemkit; a dev dependency group, pinned, with a hash in uv.lock; the licence gate lists it
  separately as a dev-only exception naming the 23 crates from ruff's bundled SBOM, and fails if
  ruff reaches the wheel or the runtime environment, mirroring pathspec's build-time exception.
  Specified in §5.11.
- **geomeTRIC = A** (same ruling; context only, not v0.7.0 scope): a user-env-only runtime for PySCF
  optimisation, planned as a patch after v0.7.0. `eta-chem run pyscf --task opt` in v0.7.0 reaches
  the runner's existing `INVALID_RUNNER_INPUT`, whose message says optimisation is not yet available.

### Architect decisions (defaults the red team may attack; not questions for TJ)

- **D-1.** No new error codes: `ERROR_CODES` stays at 56. Every fault maps to an existing code.
- **D-2.** Indices on the command line are 0-based (ADR-0005). `--atoms 0,1,2,3` is positions 0-3.
- **D-3.** MACE and UMA: `run mace|uma` returns `MISSING_OPTIONAL_BACKEND` with a message that the
  runner is not in this release (deferred; see CHANGELOG), exit 3. No runner code, no ASE.
- **D-4.** `validate` and `run` take `--active-bond I,J` (repeatable, 0-based), passed to
  `preflight(active_bonds=...)`, because the handoff's `ts_guess` profile cannot run without it.
- **D-5.** Output files are never overwritten silently: an existing `--out` target (or any target
  file under `--out-dir`) is `IO_ERROR`, exit 3, unless `--force`.
- **D-6.** The default (non-`--json`) output is plain, deterministic text for people. It is not a
  contract and may change before v1.0.0 (Living Master Plan open question 1 leaves flag names open
  until the v0.9.1/v0.9.2 audits).

## 3. Scope

**In scope.**
- `src/eta_chemkit/cli/` (`__init__.py`, `__main__.py`, `main.py`, `_commands.py`, `models.py`),
  the `eta-chem` console script, `python -m eta_chemkit.cli`.
- `eta_chemkit/__init__.py`: core names lazy (Q-2 A).
- `pyproject.toml`: `[cli]` extra, `[project.scripts]`, the dev group, the licence-gate table; `uv.lock`.
- `skills/eta-chemkit/SKILL.md`, `skills/eta-chemkit/API_REFERENCE.md`,
  `tools/gen_api_reference.py`.
- `tests/test_cli.py`, `tests/test_api_reference.py`; `tests/test_lazy_exports.py` extended.
- README, CHANGELOG, `docs/Living_Master_Plan.md` (working copy), `docs/ROADMAP.md`, version 0.7.0.
- ruff as a pinned dev-only tool: the dev group, the gate's dev-only table, `[tool.ruff]` config,
  and one behaviour-neutral restyle of `src/`, `tests/` and `tools/` (§5.11).

**Out of scope.**
- Any new science, algorithm, error code or file format (D-1, Q-5).
- MACE and UMA runners (D-3; TJ's open ASE item), xtb tasks other than `opt`, PySCF tasks other
  than `energy` (v0.5.0 limits stand), PySCF `opt` (geomeTRIC letter open).
- Any real-engine run. v0.5.0 Q-3 A stands: fakes only; Q-3 B stays TJ's open option.
- OIN-SMILES, an `[oin]` command, RDKit or SMILES commands (`adapters` is not exposed; a later
  release may add `eta-chem from-smiles` once asked).
- Bond-rule, scale, index-subset and trajectory flags beyond those listed in §5.3.
- An MCP server or daemon (Master Handoff §2 rule 4). Windows.
- Cross-platform CI (v0.9.0).

## 4. User Stories (Atomic)

| ID | User Story | Acceptance Criteria | Priority |
|---|---|---|---|
| US-01 | As a maintainer, I want every new package licence-checked before any of its code is read, so the tree stays within TJ's rule. | §5.6 table is in slice 01's proof (package, version, licence, how read); `uv run python -I tools/licence_gate.py` exits 0 in the synced dev env, which includes the `[cli]` extra; an ISC admission exists only if Q-1 is A. | P0 |
| US-02 | As a shell user, I want `eta-chem --help` and every `<command> --help` to start without scientific libraries. | §5.5 subprocess test: after `--help`, `--version` and each subcommand's `--help`, none of the forbidden module prefixes is in `sys.modules`; exit 0. | P0 |
| US-03 | As an agent, I want `eta-chem validate <xyz> [--profile P] [--active-bond I,J]... [--json]` to give me `preflight`'s report. | `--json` stdout parses with `ValidationReport.model_validate_json` and equals `preflight(read_xyz(path), P, active_bonds=...)`; exit 0 when `passed`, 1 when not; `ts_guess` without `--active-bond` exits 3 with preflight's own caller-fault code. | P0 |
| US-04 | As an agent, I want `eta-chem diff <before> <after> [--json]` to tell me whether a structure changed. | stdout parses as `TopologyDiffResult` equal to `diff_topology(before, after)`; exit 1 iff `tier == "CHEMICALLY_CHANGED"`, else 0. | P0 |
| US-05 | As an agent, I want `eta-chem align <mobile> <reference> [--out F] [--force] [--json]`. | stdout parses as `AlignOutput` whose `aligned` and `result` equal `kabsch_align(mobile, reference)`; `--out` writes `write_xyz(aligned)` and reads back equal; existing target without `--force` is `IO_ERROR`, exit 3, nothing written. | P0 |
| US-06 | As an agent, I want `eta-chem scan dihedral <xyz> --atoms i,j,k,l --start S --end E --step D [--double-ended/--single-ended] [--out-dir DIR] [--force] [--json]`. | targets per §5.3; stdout parses as `ScanOutput` whose frames equal `scan_dihedral(asset, atoms, targets, mode=...)`; `--out-dir` writes `frame_0000.xyz`... one per frame; a bad range is `INVALID_SCAN_DEFINITION`, exit 3, nothing written. | P0 |
| US-07 | As an agent, I want `eta-chem zmat convert <file> [--to-zmat/--to-xyz] [--json]` to round-trip. | `--to-zmat --json` parses as `ZMatrixOutput` equal to `xyz_to_zmatrix(asset)` plus the asset's charge and multiplicity; `--to-xyz` on that file gives the asset `zmatrix_to_xyz` returns (parses as `ChemicalAsset` with `--json`; XYZ text without). | P0 |
| US-08 | As an agent, I want `eta-chem run <xtb|pyscf|mace|uma> <xyz> [options] [--json]` to run one job through the existing runners. | with a fake engine (tests/_fake_engines.py), stdout parses as `CalculationRecord`; exit 0 iff `status == "CONVERGED"`, else 1; engine absent gives a `MISSING_OPTIONAL_BACKEND` record, exit 1; `mace`/`uma` give an `ErrorPayload` with `MISSING_OPTIONAL_BACKEND`, exit 3, and start no process. | P0 |
| US-09 | As an agent, I want every fault as one parseable `ErrorPayload` and a stable exit code. | §5.4 table holds for every command; a `ChemKitError` with `--json` gives stdout that parses as `ErrorPayload`, exit 3; usage errors exit 2 with empty stdout; no traceback on stdout ever. | P0 |
| US-10 | As a user without the `[cli]` extra (Q-1 A only), I want `eta-chem` to say how to install it. | with `sys.modules["typer"] = None` in a subprocess, `main()` exits 3 with `MISSING_OPTIONAL_BACKEND` and a `suggested_fix` naming `eta-chemkit[cli]`; with `--json` in argv the payload is on stdout. | P1 |
| US-11 | As an agent author, I want `SKILL.md` to teach one-script CodeMode use, with an example that runs. | frontmatter per Q-7; the fenced example script runs under pytest against a test fixture and exits 0; every `eta_chemkit` name it imports resolves. | P0 |
| US-12 | As an agent, I want `API_REFERENCE.md` to match the real API exactly. | `tools/gen_api_reference.py --check` exits 0; a test fails when any public name, signature, model field, `ERROR_CODES` entry or CLI option is added, removed or changed without regenerating. | P0 |
| US-14 | As a maintainer, I want ruff available in the dev env under TJ's conditions, and the repo ruff-clean without a behaviour change. | ruff pinned `==` in the dev group with a hash in `uv.lock`; gate's dev-only table names the 23 crates and licences as read from the pinned wheel's SBOM, and the gate fails (tested) if ruff appears in `dependencies`, any extra, a wheel's `Requires-Dist`, or a wheel's files; the restyle commit is AST-identical for the format step, and the safe-fix step lists every rule applied and passes the whole suite; `ruff format --check` and `ruff check` exit 0 on `src/`, `tests/`, `tools/`. | P1 |
| US-13 | As TJ, I want the release documented and versioned. | `__version__ == "0.7.0"`; README and CHANGELOG checked claim by claim against code; Living Master Plan working copy ticks v0.7.0 and lists open items; `git diff v0.6.0 -- docs/handoff` empty. | P0 |

## 5. Technical Specifications

### 5.1 Architecture and trade-offs

```
eta-chem  ──>  eta_chemkit.cli.main      (framework only: parses argv, no chemistry imports at module level)
                   │  calls, lazily
                   v
               eta_chemkit.cli._commands (pure functions: (inputs) -> (model, exit_code); raise ChemKitError)
                   │  imports inside each function
                   v
               core · geom · validators · runners · logging   (unchanged public API)
               eta_chemkit.cli.models    (AlignOutput, ScanOutput, ZMatrixOutput: FrozenModel)
```

- **Thin layer.** `_commands.py` holds one function per command that reads inputs, calls the public
  API, and returns `(model, exit_code)`. It never prints and never touches argv. `main.py` only
  parses, calls, prints and exits. Tests drive `_commands` directly and `main` through the entry
  point, so the framework (Typer or argparse, Q-1) is swappable in one module.
- **Lazy imports.** `main.py` imports only the framework and the standard library at module level.
  Every chemistry import is inside a command body. `eta_chemkit.cli/__init__.py` exports
  `AlignOutput`, `ScanOutput`, `ZMatrixOutput` through a `_LAZY` map, so importing the package
  stays cheap and does not need typer.
- **Top-level laziness (Q-2 A).** `eta_chemkit/__init__.py` moves the 12 core names into `_LAZY`
  (`"eta_chemkit.core"`), keeping `__all__`, `__dir__`, `__version__` and the current behaviour of
  `from eta_chemkit import X`. Measured: no test relies on eager core import.
- **Inputs.** Paths are passed to `read_xyz` as `pathlib.Path`, never `str`, because
  `read_xyz(str)` treats a string containing a newline as XYZ text.
- **Output.** `--json`: exactly one line, `model.model_dump_json()` plus `\n`, on stdout. Anything
  else a command says (warnings the model does not carry, progress) goes to stderr.

### 5.2 Framework and the missing extra

- Q-1 A: Typer under `[project.optional-dependencies] cli = ["typer>=0.35.0"]`; the floor is proven
  by a `--resolution lowest-direct` lock and test run (ADR-0004).
- `[project.scripts] eta-chem = "eta_chemkit.cli.main:main"`. The script exists even without the
  extra, so `main()` imports typer inside a `try`; on `ImportError` it prints
  `ErrorPayload(MISSING_OPTIONAL_BACKEND, suggested_fix="pip install 'eta-chemkit[cli]'")` (JSON on
  stdout if `--json` is in argv, else `[CODE] message` on stderr) and exits 3 (US-10).
- Q-1 B: argparse, `[cli]` stays `[]`, US-10 does not apply.
- `uv run pytest tests/test_cli.py` must pass on a fresh `uv sync` with no flags, so the dev group
  includes the extra (`dev = ["pytest", "eta-chemkit[cli]"]`; if uv refuses the self-reference, the
  pin is duplicated and a test asserts the two strings are equal).

### 5.3 Commands (each maps onto existing API only)

All `--json` flags are per subcommand. Faults raise `ChemKitError` from the API and are rendered per §5.4.

| Command | API call | `--json` model | Exit |
|---|---|---|---|
| `validate IN [--profile organic\|organometallic\|ts_guess] [--active-bond I,J]...` | `preflight(read_xyz(IN), profile, active_bonds=...)` | `ValidationReport` | 0 passed, 1 not |
| `diff BEFORE AFTER` | `diff_topology(read_xyz(BEFORE), read_xyz(AFTER))` | `TopologyDiffResult` | 1 iff `CHEMICALLY_CHANGED` |
| `align MOBILE REFERENCE [--out F] [--force]` | `kabsch_align(mobile, reference)`; `write_xyz(aligned, F)` | `AlignOutput` | 0 |
| `scan dihedral IN --atoms i,j,k,l --start S --end E --step D [--double-ended/--single-ended] [--out-dir DIR] [--force]` | `scan_dihedral(asset, atoms, targets, mode="double"\|"single")` | `ScanOutput` | 0 |
| `zmat convert IN [--to-zmat/--to-xyz]` (default `--to-zmat`) | `xyz_to_zmatrix(read_xyz(IN))` / `zmatrix_to_xyz(rows, charge, multiplicity)` from a `ZMatrixOutput` file | `ZMatrixOutput` / `ChemicalAsset` | 0 |
| `run ENGINE IN [--task T] [--executable P] [--python P] [--profile P\|--no-preflight] [--active-bond I,J]... [--timeout S] [--threads N] [--gfn N] [--opt-level L] [--method M] [--basis B] [--xc X] [--record LOG.jsonl] [--out F] [--force]` | `XtbRunner(...)`/`PyscfRunner(...).run(asset, task)`; `append_jsonl(record, LOG)`; `write_xyz(record.output_asset, F)` | `CalculationRecord` | 0 iff `CONVERGED`, else 1 |

Details:
- **`--version`**: prints `eta_chemkit.__version__`; loads no chemistry (part of US-02).
- **Scan targets.** `S`, `E`, `D` are finite floats, `D != 0`, and `(E - S)` is zero or has the sign
  of `D`; otherwise `INVALID_SCAN_DEFINITION`. `n = floor((E - S) / D + 1e-9) + 1`, targets
  `S + k * D` for `k = 0..n-1` (no accumulation), so `-180..180 step 15` gives 25 targets, both ends
  included. More than 10,000 targets is `INVALID_SCAN_DEFINITION`. `--atoms` must be four
  comma-separated integers (usage error otherwise); range and distinctness are `scan_dihedral`'s
  own checks (`INVALID_ATOM_INDEX`, `INVALID_SCAN_DEFINITION`).
- **`--out-dir`** is created if absent; it receives `frame_0000.xyz` ... one `write_xyz` per frame,
  written only after the whole scan succeeds, each file read back equal.
- **`run`.** `ENGINE` is one of `xtb`, `pyscf`, `mace`, `uma`. Default task: `opt` for xtb, `energy`
  for pyscf (the only tasks v0.5.0 ships); another `--task` reaches the runner and raises its
  `INVALID_RUNNER_INPUT`. `--executable` (xtb) and `--python` (pyscf) are the runners' location
  arguments, then the environment variable, then PATH for xtb only (ADR-0033). Engine-only options
  given to the other engine are a usage error. Preflight defaults to `organic` as the runner does
  (ADR-0034); `--no-preflight` passes `preflight=None`. Status classification is the runner's
  (ADR-0030); process-group handling is the runner's (ADR-0031). `--out` writes `output_asset` only
  when the record has one; otherwise it is not written and stderr says so.
- **Default text output (D-6).** `validate`: PASS/FAIL line then one line per error and warning
  (`CODE severity atoms message`). `diff`: tier, then broken/formed/changed bonds. `align`: rmsd,
  max deviation, pairs, degenerate. `scan`: one line per frame (target, warnings). `zmat
  --to-zmat`: a row table; `--to-xyz`: XYZ text from `write_xyz`. `run`: status, energy, wall time,
  error codes.

### 5.4 Exit codes, errors and the CLI models

| Exit | Meaning | stdout with `--json` | stdout without |
|---|---|---|---|
| 0 | the command ran and the result is good | the command's model | text result |
| 1 | the command ran and the result says no (`validate` not passed, `diff` CHEMICALLY_CHANGED, `run` status not CONVERGED) | the command's model | text result |
| 2 | usage error from the argument parser | empty (usage on stderr) | empty |
| 3 | a `ChemKitError`, or `MISSING_OPTIONAL_BACKEND` for `mace`/`uma`/the missing extra | `ErrorPayload` | empty; `[CODE] message` on stderr |
| 70 | an unexpected exception (a bug) | empty; traceback on stderr | empty |
| 130 | interrupted (the runner has already killed its process group) | empty | empty |

An agent reads the exit code first: 0 or 1, parse the command's model; 3, parse `ErrorPayload`;
anything else, read stderr. A bug is never disguised as a ChemKit code. File-system faults the CLI
itself raises (existing output target, unreadable path reported by the API) use `IO_ERROR`.

`eta_chemkit.cli.models`, each a `FrozenModel` (ADR-0002 value semantics) built only from existing
models:
- `AlignOutput(aligned: ChemicalAsset, result: AlignmentResult)`
- `ScanOutput(frames: tuple[ScanFrame, ...])`
- `ZMatrixOutput(rows: tuple[ZMatrixRow, ...], charge: int, multiplicity: int)`

### 5.5 The import budget (testable, no wall clock)

In a fresh interpreter (`sys.executable -I`), call `eta_chemkit.cli.main.main([...])` for
`["--help"]`, `["--version"]` and each subcommand's `["<cmd>", "--help"]`, catching `SystemExit(0)`;
then assert that no key of `sys.modules` equals or starts with (`name` or `name.`) any of:
`numpy`, `pydantic`, `pydantic_core`, `scipy`, `rdkit`, `eta_chemkit.core`, `eta_chemkit.geom`,
`eta_chemkit.validators`, `eta_chemkit.runners`, `eta_chemkit.logging`, `eta_chemkit.adapters`,
`eta_chemkit.cli._commands`, `eta_chemkit.cli.models`. Under Q-2 B, `numpy`, `pydantic`,
`pydantic_core` and `eta_chemkit.core` leave the list. The existing `tests/test_lazy_exports.py`
gains: `import eta_chemkit` loads none of `numpy`, `pydantic`, `eta_chemkit.core` (Q-2 A), and each
of the 12 core names resolves to the same object as `eta_chemkit.core.<name>`.

### 5.6 Licence check (slice 01 records this in its proof)

Read 2027-01-01 by resolving `typer` with `uv pip compile` (Python 3.12, linux and macos: same set),
installing into a scratch venv outside the repository, and reading only `importlib.metadata`
licence fields and the LICENSE files listed in each dist's RECORD. No code was read.

| Package | Version | Licence | How read | Gate today |
|---|---|---|---|---|
| typer | 0.35.0 | MIT | `License-Expression: MIT`; `dist-info/licenses/LICENSE` | pass |
| (click, vendored in typer as `typer/_click/`) | — | BSD-3-Clause (Pallets) | `typer/_click/LICENSE.txt`, three numbered clauses | not a separate dist |
| annotated-doc | 0.0.7 | MIT | `License-Expression: MIT`; LICENSE | pass |
| rich | 15.0.0 | MIT | `License: MIT`, classifier MIT; LICENSE | pass |
| markdown-it-py | 4.4.0 | MIT | classifier MIT; LICENSE, LICENSE.markdown-it | pass |
| mdurl | 0.1.2 | MIT | classifier MIT; LICENSE | pass |
| pygments | 2.21.1 | BSD-2-Clause | `License-Expression: BSD-2-Clause`; LICENSE | pass |
| **shellingham** | 1.5.4 | **ISC** | `License: ISC License`, classifier `ISC License (ISCL)`; LICENSE text (ISC permission notice) | **fail: Q-1** |
| pydantic, pydantic-core, annotated-types, typing-inspection, typing-extensions | locked | as today | already in `uv.lock` | pass (typing-extensions by its admit) |
| colorama (Windows only) | 0.4.6 | BSD-3-Clause | existing `lock-only` entry | pass if the locked version is unchanged |

typer's `Requires-Dist`: pydantic>=2.5.3, shellingham>=1.3.0, rich>=13.8.0, annotated-doc>=0.0.2,
typing-extensions (<3.13), colorama (Windows). No click dist, no ASE, nothing GPL/LGPL/AGPL/MPL.
The builder re-reads the same fields for the versions that actually land in `uv.lock` and for the
lowest-direct resolution, and records any difference. Q-1 A adds to `pyproject.toml`:
`[[tool.eta-chemkit.licence-gate.admit]] package = "shellingham", ids = ["ISC"], decision = "<TJ's
row id>"`, and `"ISC License" = "ISC"` under `names` (the admit keeps ISC package-scoped). The gate
already covers every `uv.lock` package (ADR-0004), so the `[cli]` extra is covered once it is locked
and installed in the dev env (§5.2).

### 5.7 The skill files

- `skills/eta-chemkit/SKILL.md` (hand-written, about one page): when to use ChemKit; the rule
  "write one Python script that imports `eta_chemkit`, do not chain `eta-chem` calls"; the import
  map (top level, `eta_chemkit.geom`, `eta_chemkit.runners`); how faults look (`ChemKitError.payload`,
  an `ErrorPayload`); 0-based indices; engines are external and never auto-installed; one worked
  example script (read two XYZ files, `preflight`, `kabsch_align`, `diff_topology`, print JSON)
  that `tests/test_api_reference.py` extracts from the fenced block and runs against a fixture; and
  a pointer to `eta-chem` for one-off shell use.
- `skills/eta-chemkit/API_REFERENCE.md`, **generated** by `tools/gen_api_reference.py`
  (standard library plus `eta_chemkit`; deterministic; no timestamps): for each public module
  (`eta_chemkit`, `eta_chemkit.geom`, `.validators`, `.runners`, `.logging`, `.adapters`,
  `.cli`), each name in its `__all__`, sorted: `inspect.signature` for callables, model fields and
  annotations for Pydantic models, the value for constants (`TASKS`, `PROFILES`, `TIERS`,
  `STATUSES`, `BOND_RULES` keys), and the first docstring line; then every `ERROR_CODES` entry;
  then the CLI tree taken from the framework's own command objects (commands, arguments, options,
  defaults), not from rendered help text. `--check` regenerates in memory and exits 1 on any
  difference; `tests/test_api_reference.py` runs it. If a signature string differs between
  Python 3.12 and 3.13, the generator normalises it and says how in its docstring.

### 5.8 Blast radius (`python3 .agents/scripts/hyper_ledger.py impact --nodes eta_chemkit,errors,runners,validators,geom`)

All 18 nodes. The change itself is narrower:
- **Changed:** `eta_chemkit` (System: `__init__.py` laziness, `pyproject.toml`, `uv.lock`, the
  gate table, `tests/test_lazy_exports.py`, README, CHANGELOG, Living Master Plan, ROADMAP).
- **New nodes (proposed ids for resolve):** `cli` (Module, `member_of: eta_chemkit`, `depends_on:
  core, geom, validators, runners, logging`; files `src/eta_chemkit/cli/**`, `tests/test_cli.py`)
  and `agent_skill` (Module, `depends_on: eta_chemkit, cli`; files `skills/eta-chemkit/**`,
  `tools/gen_api_reference.py`, `tests/test_api_reference.py`).
- **Read-only users:** `core`, `geom`, `validators`, `runners`, `logging`, `adapters`. Their only
  edits are slice 00's restyle (AST-identical format plus listed safe fixes, §5.11). Any other change
  a slice finds it needs there is a stop-and-report, not an edit. The restyle marks every touched
  node for audit; resolve decides whether slice 00 reconciles them in one pass.

### 5.9 Portability and compute

- Linux and macOS: `pathlib` only, no shell, no `os.fork`, no terminal control beyond the
  framework's own; fakes are `#!/bin/sh` wrappers as in v0.5.0. No home paths, hostnames or
  machine-specific setup in tracked files (the fakes take `tmp_path`).
- Compute: every test is CPU-light and runs under `uv run pytest`; no heavy-job lease is needed. No
  real engine runs (v0.5.0 Q-3 A). No GPU.

### 5.10 Suggested slicing (resolve owns the final cut)

0. **00-ruff:** §5.11 (licence record, gate dev-only table and tests, config, the AST-proven
   restyle). First, so every later slice is written ruff-clean; it touches no behaviour.
1. **01-foundation:** licence re-check and gate (Q-1), `[cli]` extra and dev group, lazy core
   (Q-2), `cli/` skeleton with `--help`/`--version`, the §5.5 budget test.
2. **02-commands:** `validate`, `diff`, `align`, `zmat convert`, `cli.models`, §5.4 exit/error
   rendering.
3. **03-scan-run:** `scan dihedral` and `run` with fakes.
4. **04-skill:** `SKILL.md`, the generator, `API_REFERENCE.md`, `tests/test_api_reference.py`.
5. **05-release:** version 0.7.0, README, CHANGELOG, Living Master Plan, ROADMAP, the Q-6 check.

### 5.11 ruff: dev-only tool, gate exception, first run

- **Dependency.** `[dependency-groups] dev` gains `ruff==<V>`, where `<V>` is the version whose SBOM
  the builder reads; `uv.lock` carries its hashes. Never in `dependencies`, `[cli]` or any extra;
  nothing under `src/` imports it.
- **Licence record (before anything else).** From the pinned wheel, read only its licence metadata
  (`License-Expression`/`License`), its LICENSE file and its bundled SBOM / third-party notice.
  Record package, version, licence and how read in the slice proof. The bundled crates must be
  exactly TJ's 23 (names and licences above); any crate added, removed or relicensed in `<V>`
  stops the slice, and the lead asks TJ. ruff's own code is not read.
- **Gate.** A new `[[tool.eta-chemkit.licence-gate.dev-only]]` table, one entry: `package = "ruff"`,
  `version = "<V>"`, `licence = "MIT"`, `bundled = [{crate, licence}, ...]` (the 23),
  `decision = "TJ ruff A (qitem-20270101095705-6b162491b0601fa9)"`. `tools/licence_gate.py`:
  a dev-only package passes in `uv.lock` and the installed dev env only at the pinned version and
  only when it is reachable solely from `dependency-groups`; it fails if it appears in
  `project.dependencies`, any `optional-dependencies`, or a `--wheel`'s `Requires-Dist` or file list;
  a stale entry (not locked, or another version) fails. This mirrors the `build-time` table's
  checks. `tests/test_licence_gate.py` gains a pass case and one failing case per forbidden place.
  The gate's `allowed` list does not widen.
- **Config.** `[tool.ruff]` in `pyproject.toml`, `target-version = "py312"`, line length and rule
  set chosen to match the current code (the builder measures the churn of candidate settings with
  `ruff format --diff` and picks the least, recording the numbers). `.agents/`, `docs/handoff/`,
  `spec/`, `missions/` and `lore/` are excluded.
- **First run (proposed, as v0.4.0's restyle ruling per the lead's row: format plus safe fixes only,
  proven by AST).** Its own commit, before any CLI code: (1) `ruff format src tests tools`, proven by
  `ast.dump(ast.parse(...))` equality for every changed `.py` before and after; (2)
  `ruff check --fix src tests tools` with safe fixes only (never `--unsafe-fixes`); each rule code
  applied is listed in the proof, the AST diff of each changed file is shown in summary, and the
  whole suite passes; anything ruff reports that needs a manual or unsafe fix goes to NOTES, not
  this diff. Later slices keep `ruff format --check` and `ruff check` at exit 0 on the files they touch.
- **Hook.** Once ruff is in the dev env the pre-commit hook's "ruff not found" stops; the slice
  proof shows one commit with the hook running ruff.

### 5.12 Execution checklist (commands)

- `uv sync` then `uv run pytest` (whole suite) and `uv run pytest tests/test_cli.py`.
- `uv run python -I tools/licence_gate.py` exit 0.
- `uv run python -I tools/gen_api_reference.py --check` exit 0.
- `uv lock --resolution lowest-direct` in a scratch copy, then the suite (ADR-0004 floors).
- `uv build` then `uv run python -I tools/licence_gate.py --wheel dist/<wheel>` exit 0.
- `uv run ruff format --check src tests tools` and `uv run ruff check src tests tools` exit 0.
- `python3 .agents/scripts/hyper_ledger.py validate` after the audit.

## 6. Negative Constraints

- **DO NOT** read any code of a dependency before its licence is confirmed safe; shellingham's code
  is not read at all under any answer to Q-1.
- **DO NOT** add a dependency to the core `dependencies`; typer lives only in `[cli]` (and the dev
  group that installs it).
- **DO NOT** add science, error codes, file formats or model fields to `core`, `geom`,
  `validators`, `runners` or `logging`.
- **DO NOT** import numpy, pydantic, or any `eta_chemkit` subpackage at module level in
  `cli/main.py` or `cli/__init__.py`.
- **DO NOT** fall back from one engine to another, or from a missing engine to anything; MACE and
  UMA are a structured error, not a silent skip.
- **DO NOT** print anything but the one JSON document on stdout when `--json` is given.
- **DO NOT** overwrite an existing file without `--force`.
- **DO NOT** hand-edit `API_REFERENCE.md`; regenerate it.
- **DO NOT** let ruff reach `dependencies`, an extra, a wheel or `src/` imports; **DO NOT** run
  `ruff check --unsafe-fixes`, and **DO NOT** restyle `.agents/`, `docs/handoff/` or spec files.
- **DO NOT** run a real engine, bundle engine code, or import ASE.
- **DO NOT** read or reference `Eta_Scripts`, OIN-SMILES or any `oin-*` path; do not edit
  `docs/handoff/`.

## 7. Risks & Mitigation

| Risk | Mitigation |
|---|---|
| TJ refuses the ISC admission, or does not answer before slice 01. | Framework-neutral `_commands` layer (§5.1); argparse (Q-1 B) is the working default until his word. |
| Lazy core changes `import eta_chemkit` for downstream users (error appears at first access, not at import). | Same names, same objects (test in §5.5); a broken import now fails at first attribute access, which the test suite exercises for all 12 names. |
| Typer's help renders through rich, which may change output between versions. | Tests assert exit codes, JSON and `sys.modules`, never rendered help text; the API reference reads command objects, not help. |
| A `--json` consumer parses the wrong model. | The exit-code table (§5.4) names the model; the test suite parses every command's output with the named model, including the error path. |
| `run` tests depend on the shell fake wrappers. | Reuse `tests/_fake_engines.py` unchanged (v0.5.0 R17); `/bin/sh` exists on Linux and macOS. |
| The generated reference differs across Python minor versions. | Generator normalises signature strings; `--check` runs in CI on the locked interpreter. |
| ruff `<V>` bundles a crate set different from TJ's 23. | §5.12 stop rule: the slice stops and the lead asks TJ; the gate entry names the crates, so a version bump cannot pass silently. |
| The restyle hides a behaviour change. | Format step must be AST-identical; safe fixes only, listed by rule, whole suite green; separate commit from any feature code. |
| macOS unverified. | Q-6 A: stated as unverified with the check TJ may run; v0.9.0 adds the CI matrix. |

## 8. Success Metrics

- `uv run pytest tests/test_cli.py` passes after a plain `uv sync` (handoff criterion 1).
- For every subcommand, the `--json` output of its success, negative and fault paths parses with the
  model §5.4 names (criterion 2).
- `eta-chem --help` exits 0 on Linux, with the §5.5 module list absent (criterion 3; macOS per Q-6).
- `tools/gen_api_reference.py --check` and `tools/licence_gate.py` exit 0; `ERROR_CODES` count 56.
- ruff pinned dev-only with its gate entry; `ruff format --check` and `ruff check` exit 0.
- The whole existing suite still passes; files under `core`, `geom`, `validators`, `runners`,
  `logging` and `adapters` change only by slice 00's AST-proven restyle.
