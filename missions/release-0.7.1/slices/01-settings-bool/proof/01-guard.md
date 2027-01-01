---
slice: OPR.0.7.1.1
candidate_sha: e167b7c8812d034e052e57653f041e14d1ae3873
artifact_type: guard
verdict: CLEAR
money_evidence: locked L3/L9 pass; floor L2 red 7 failed, L10 green 308 passed;
  US3 locked record lines cmp-identical sha256 fd8c2982; L8 exit 0
---

## Guard: OPR.0.7.1.1 (release v0.7.1, slice 01-settings-bool)

Start c78a7ab; Base 9ac7b16. The serialiser is `CalculationRecord._settings_by_runtime_type` (`@field_serializer("settings")`, returns `dict(value)`, annotated `dict[str, Any]`); nothing else in `src` changed.

### Lane jobs (each its own `timeout -s KILL 120 /usr/bin/time -v`, one per call, none parallel)
| Job | Command | Result | Wall | Max RSS | Exit |
|---|---|---|---|---|---|
| L1 | uv lock | resolved 20; uv.lock diff = one specifier line (`{ name = "pytest", specifier = ">=8" }`), no version moved | 0.35 s | 48.4 MB | 0 |
| H1 | hacf-host job run chemkit-opr-0-7-1-1-floor (1st/2nd/3rd/4th submits exit 75 busy = not a verdict; 5th ran, --wait-s 43200) | steps below | see steps | see steps | 0 |
| L2 | floor python -m pytest -q tests/test_records.py (cwd A, new tests + unfixed records.py; includes a temporary enum probe) | **7 failed**, 77 passed | 0.79 s | 60.9 MB | 1 |
| L3 | uv run pytest -q tests/test_records.py (locked, before fix; with the probe) | 84 passed | 0.49 s | 58.0 MB | 0 |
| L4 | locked-old us3 (cwd V, PYTHONPATH=V/src, no -I) | wrote 28 lines | 0.18 s | 45.3 MB | 0 |
| L5 | locked-new us3 --read-back locked-old.txt (cwd repo) | wrote 29 lines | 0.13 s | 45.3 MB | 0 |
| L6 | floor-old us3 (cwd V) | wrote 40 lines, 12 MISMATCH records | 0.16 s | 51.0 MB | 0 |
| L7 | floor-new us3 (cwd A) | wrote 28 lines, 0 mismatch | 0.22 s | 50.6 MB | 0 |
| L8 | uv run python -I tools/gen_api_reference.py --check | no regeneration | 0.19 s | 47.5 MB | 0 |
| L9 | uv run pytest -q tests/test_records.py tests/test_runner_contract.py tests/test_runners.py tests/test_adapters.py tests/test_api_reference.py (locked) | **308 passed**, 0 skipped | 22.65 s | 60.5 MB | 0 |
| L10 | same files, floor python -m pytest -q (cwd A) | **308 passed**, 0 skipped | 23.03 s | 70.2 MB | 0 |

Also run as lane jobs (by the HACF framework scripts, each under the wrapper): hyper_gates.py mode (0.06 s, 28 MB), hyper_spec.py resolve --json (exit 0), hyper_spec.py progress executing/executed (0.09 s, 30.6 MB), hyper_ledger.py show, ensure-node, hypergraph_updater.py. Two re-runs beyond the list, both my own test mistakes, each solo and under 1 s: the L3-era first run failed one test (`big: 1e16` expected text `1e16`, the locked env writes `1e+16`, the floor `1e16`: the test now parses literals and checks float-ness, not the text), and a rerun of that one test to read the message. A us3.py assertion that failed on the floor-old run (it is the control: the old floor bytes mistype bools) was changed to record MISMATCH lines, so L4-L7 above are all runs of the final us3.py; the earlier L4/L5 outputs were replaced. No run was over 60 s or 300 MB; none killed.

### H1: floor setup (ADR-0004, mission 5.6; scratch A = git archive HEAD + working pyproject.toml, sha256 6d2d50fb...2c0a both)
Script text: see below. Steps (from floor-setup.log): `uv lock --resolution lowest-direct` 0.35 s 47.2 MB exit 0 (19 packages); `uv export --frozen --no-emit-project` 0.00 s 20.9 MB exit 0; `uv venv --python 3.12` 0.00 s 21.8 MB exit 0; `uv pip install --require-hashes --no-deps -r` 0.20 s 41.0 MB exit 0 (17 packages); `uv pip install --no-deps -e A` 0.26 s 40.2 MB exit 0; licence gate in that env: 21 packages, 0 failures, 0.06 s 24.8 MB exit 0; versions 0.03 s 19.6 MB exit 0.
Resolved: pydantic 2.6.0, pydantic-core 2.16.1, numpy 2.4.1, annotated-types 0.9.0, pytest 8.0.0 (= v0.7.0's, no new version; annotated-doc 0.0.7 is the typer dependency already in uv.lock). No scratch edit to pyproject.toml.
Licence record (gate output in the floor env, read from installed metadata): annotated-types 0.9.0 MIT; numpy 2.4.1 BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 (TJ's numpy exception); pydantic 2.6.0 MIT; pydantic-core 2.16.1 classifier MIT; pytest 8.0.0 classifier MIT (dev only); annotated-doc 0.0.7 MIT. Locked pytest version did not move in uv.lock (only the specifier line), so no new licence check.

### Proof contract
- **US1:** floor L2 (before the fix, new tests + old records.py): 7 failed: `test_settings_int_float_and_bool_types_survive_a_round_trip` (the existing test, unchanged), `test_settings_json_literals_and_read_back_types` [t, f, zobx, mixed], `test_settings_keep_their_types_through_the_jsonl_log`, `test_an_old_floor_line_with_a_bool_written_as_1_0_reads_back_as_a_float`. After the fix, L10 308 passed. Locked: L3 pass (guard), L9 pass. sha256 of copied files equal the committed/working files: tests/test_records.py 4ecc137e...b126, records.py 10a2d0c5...3b54 (final L10 copies; the L2 copy of test_records.py was af39f97d...1b62, the version with the enum probe).
- **US2:** python-mode, JSONL (`"flag":true` in the line) and old-floor-line (`"flag":1.0` reads as float, R8) tests pass on both envs (L9, L10). Enum subclasses, measured on both envs (probe, L2 and L3): IntEnum and StrEnum members are accepted, stored as plain int and str, dumped as `3` and `"alpha"`, read back int and str; the envs agree, and the test pins exactly that. No skip, skipif or xfail keyed on the Pydantic version.
- **US3:** provenance: locked-old `__file__` under V, version 0.7.0, pydantic 2.14.4 / core 2.50.5; locked-new repo src; floor-old V, pydantic 2.6.0 / core 2.16.1; floor-new A/src. Locked record lines (18 REC + REC-INDENT2, 19 lines): `cmp` identical, sha256 fd8c2982abca7307e43a833694c68f0588963a742199657a61aaa3a444ae3c6a both (indent-2 mixed record included). READBACK: all 18 locked-old lines read by the new code type-identical, MISMATCHES 0 on both locked runs. Floor control: floor-old vs floor-new differ in exactly 6 REC lines (bool-alone, mixed, t, f, zobx, ck2) plus the indent-2 mixed record, each only in the settings object (`true` was `1.0`, `false` was `0.0`), the rest of each line identical; floor-old read-back showed 12 MISMATCH entries, floor-new 0. Floor-new vs locked-new differ in one REC line, big: floor `1e16`, locked `1e+16` (float text formatting of the same float; pre-existing, not changed by the fix).
- **US4:** annotation and validation schema identical old vs new on both envs (`cmp`); serialization schema differs only at `/properties/settings/additionalProperties`: before `{"anyOf":[{"type":"string"},{"type":"integer"},{"type":"number"},{"type":"boolean"}]}`, after `true` (locked). On the floor the same place differs: old has `additionalProperties` with the anyOf, new has no `additionalProperties` key (`{"title":"Settings","type":"object"}`); the locked-env difference is the one US4 bounds. L8 exit 0, no regeneration (the reference does not render the serialization schema).
- **US5:** pyproject.toml dev `pytest>=8`; uv.lock diff specifier-only; H1 floor resolved pytest 8.0.0 and the v0.7.0 versions.
- **Lane:** figures above; H1's five submissions: four exit 75 (busy, host queue, 13:5xZ-21:3xZ waits), the fifth ran.

### Ledger
`ensure-node --from-spec`: exit 0; `ensure-node logging: written` (appended `src/eta_chemkit/logging/records.py` to the node's files; before: `src/eta_chemkit/logging/*.py`, `tests/test_records.py`; both kept); skipped pyproject.toml and uv.lock (owned by eta_chemkit). `hypergraph_updater.py --from-diff c78a7ab --apply --slice OPR.0.7.1.1 --json`: exit 0; nodes eta_chemkit, logging dirty; blast radius agent_skill, cli, eta_chemkit, logging, runners; unmapped: the mission/slice PROGRESS, mission.yaml, slice SPEC and spec/archive/* and architecture.yml itself (none staged but the first four and the ledger). **Lore stale marks stand:** ADR-0031, ADR-0032, ADR-0033, ADR-0035, ADR-0049, ADR-0050, ADR-0051, ADR-0052 (stderr `lore: marked stale`); `lore_hypergraph.yml` and `lore/MAP.md` are staged if git shows them changed. spec/compiled/architecture.yml is tracked and staged.

### Deviations for the auditor
1. L2's red run used the test file with a temporary enum probe (its outcome measured both envs); the probe was replaced by the pinned test before L9/L10; the red/green of the pinned enum test itself is green on both envs only (it is not a bool test).
2. Two test/oracle script mistakes of mine, corrected and rerun (above). us3.py now records mismatches instead of asserting, so the floor-old control can complete.
3. us3.py, its outputs, A, V and floor-setup.sh are scratch and are not committed; their texts are below.

### floor-setup.sh
```
#!/usr/bin/env bash
# Floor env setup for OPR.0.7.1.1 (mission 5.6). Runs in scratch copy A; the repo is untouched.
set -u
A=/tmp/claude-1000/s/314152490972/scratchpad/A
LOG=/tmp/claude-1000/s/314152490972/scratchpad/floor-setup.log
cd "$A" || exit 1
: > "$LOG"
step() {
  name="$1"; shift
  echo "=== STEP $name: $*" >> "$LOG"
  /usr/bin/time -v "$@" >> "$LOG" 2>&1
  rc=$?
  echo "=== STEP $name exit $rc" >> "$LOG"
  [ $rc -eq 0 ] || { echo "STEP $name failed rc=$rc"; exit $rc; }
}
step lock uv lock --resolution lowest-direct
step export uv export --frozen --no-emit-project --output-file "$A/floor-requirements.txt"
step venv uv venv --python 3.12 "$A/.floor-venv"
step install uv pip install --python "$A/.floor-venv/bin/python" --require-hashes --no-deps -r "$A/floor-requirements.txt"
step editable uv pip install --python "$A/.floor-venv/bin/python" --no-deps -e "$A"
step gate "$A/.floor-venv/bin/python" -I tools/licence_gate.py
step versions "$A/.floor-venv/bin/python" -I -c "import importlib.metadata as m; [print(p, m.version(p)) for p in ('pydantic','pydantic-core','numpy','annotated-types','pytest')]"
echo "floor setup done"
```

### us3.py
```
"""us3.py: the US3 oracle for OPR.0.7.1.1 (mission release-0.7.1 5.3). Scratch only, never committed.

    us3.py --out FILE [--read-back OLD_FILE]

Writes one line per fact: PROV (where the code came from), REC (each record's model_dump_json()),
REC-INDENT2 (the mixed record, indent=2, JSON-quoted), ANN (the settings annotation), SCHEMA-VAL and
SCHEMA-SER (sorted-key JSON schemas). Reads each REC line back and asserts type identity. With
--read-back, also reads every REC line of OLD_FILE with this run's code and asserts the same.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from importlib import metadata

import eta_chemkit
from eta_chemkit.core.asset import ChemicalAsset
from eta_chemkit.logging import CalculationRecord

OH, HOH = 0.96, math.radians(104.5)


def _asset(formal_charges=None):
    half = HOH / 2.0
    coords = [(0.0, 0.0, 0.0), (OH * math.sin(half), OH * math.cos(half), 0.0),
              (-OH * math.sin(half), OH * math.cos(half), 0.0)]
    m = {"symbols": ["O", "H", "H"], "atomic_numbers": [8, 1, 1], "coords": coords, "multiplicity": 1}
    if formal_charges is not None:
        m["formal_charges"] = formal_charges
    return ChemicalAsset.model_validate(m)


def _fields(settings, asset):
    return dict(
        run_id="run-1", engine="xtb", engine_version="6.7.1", executable_path="/opt/engines/xtb",
        command=("/opt/engines/xtb", "input.xyz", "--sp"), wall_time_s=1.5, status="CONVERGED",
        energy_hartree=-76.3, max_grad=None, n_imag_freqs=None, input_asset=asset, output_asset=None,
        topology_diff=None, errors=(), task="energy", settings=settings,
        started_at="2027-01-01T06:30:00Z", exit_code=0, stdout_tail="", stderr_tail="",
        scratch_dir=None, script_sha256=None, preflight_profile="organic", chemkit_version="0.7.0",
    )


MIXED = {"n": 2, "x": 1.0, "flag": True, "off": False, "name": "organic"}
SETS = [
    ("empty", {}),
    ("int-alone", {"n": 2}),
    ("float-alone", {"x": 1.5}),
    ("bool-alone", {"flag": True}),
    ("str-alone", {"name": "organic"}),
    ("mixed", MIXED),
    ("t", {"t": True}),
    ("f", {"f": False}),
    ("zobx", {"z": 0, "o": 1, "x": 1.0, "b": True}),
    ("negzero", {"nz": -0.0}),
    ("big", {"big": 1e16}),
    ("tiny", {"tiny": 5e-324}),
    ("i64", {"imax": 2**63 - 1, "imin": -(2**63)}),
    ("strs", {"s1": "1", "st": "true"}),
    ("huge", {"huge": 2**63}),
    ("negfloat", {"nf": -2.5}),
    ("unicode", {"u": "caf\u00e9 \u03b1\u03b2 \u2603"}),
]


MISMATCHES = []


def _same_types(got, want, label):
    """Record (not raise) every read-back whose type or repr differs: the floor-old control needs it."""
    assert list(got) == list(want), (label, list(got), list(want))
    for k, v in want.items():
        if not (type(got[k]) is type(v) and repr(got[k]) == repr(v)):
            MISMATCHES.append(f"MISMATCH {label} {k} got={got[k]!r} want={v!r}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--read-back")
    args = ap.parse_args()
    lines = [
        f"PROV file={eta_chemkit.__file__}",
        f"PROV version={eta_chemkit.__version__}",
        f"PROV pydantic={metadata.version('pydantic')}",
        f"PROV pydantic_core={metadata.version('pydantic-core')}",
        f"PROV python={sys.version.split()[0]}",
    ]
    asset = _asset()
    recs = []
    for name, settings in SETS:
        try:
            rec = CalculationRecord.model_validate(_fields(settings, asset))
        except Exception as exc:  # recorded, not fatal: the comparison shows it
            lines.append(f"REC {name} CONSTRUCT-ERROR {type(exc).__name__}")
            continue
        text = rec.model_dump_json()
        recs.append((name, settings, text))
        lines.append(f"REC {name} {text}")
        again = CalculationRecord.model_validate_json(text)
        assert again == rec
        _same_types(again.settings, rec.settings, name)
        _same_types(again.settings, settings, name) if name not in {"empty"} else None
    r2 = CalculationRecord.model_validate(_fields(MIXED, _asset([0, 0, 0])))
    t2 = r2.model_dump_json()
    lines.append(f"REC ck2 {t2}")
    assert CalculationRecord.model_validate_json(t2) == r2
    mixed = CalculationRecord.model_validate(_fields(MIXED, asset))
    lines.append("REC-INDENT2 mixed " + json.dumps(mixed.model_dump_json(indent=2)))
    field = CalculationRecord.model_fields["settings"]
    lines.append(f"ANN {field.annotation!r}")
    for mode, tag in (("validation", "SCHEMA-VAL"), ("serialization", "SCHEMA-SER")):
        schema = CalculationRecord.model_json_schema(mode=mode)
        lines.append(f"{tag} " + json.dumps(schema, sort_keys=True))
    if args.read_back:
        n = 0
        with open(args.read_back, encoding="utf-8") as fh:
            old = [ln.rstrip("\n") for ln in fh if ln.startswith("REC ")]
        want = dict(SETS)
        for ln in old:
            _, name, text = ln.split(" ", 2)
            if text.startswith("CONSTRUCT-ERROR"):
                continue
            if name == "ck2":
                again = CalculationRecord.model_validate_json(text)
                _same_types(again.settings, MIXED, "ck2-old")
            else:
                again = CalculationRecord.model_validate_json(text)
                _same_types(again.settings, want[name], f"{name}-old")
            n += 1
        lines.append(f"READBACK old-lines-read={n} type-identical=True")
    lines.append(f"MISMATCHES {len(MISMATCHES)}")
    lines.extend(MISMATCHES)
    with open(args.out, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print(f"wrote {args.out}: {len(lines)} lines")


main()
```
