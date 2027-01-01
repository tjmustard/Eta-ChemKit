---
slice: OPR.0.7.0.1
candidate_sha: 0696169cac2c767c8e990229c8bc25d08a694fb3
artifact_type: guard
verdict: CLEAR
money_evidence: ruff 0.17.8 pinned dev-only; 17 wheels = 25 admitted crates;
  lock check, gate and lane parts 1-4 exit 0
---

# Guard proof: OPR.0.7.0.1 ruff-pin

Start 9a22471. Commit 0696169. Branch feature/v0.7.0-cli. Q-R = A (0.17.8, 25 crates).

**Tool-use statement:** ruff is not in the wheel, the repo or any required runtime dependency (dev group only); the 2 extra crates (unicode-ident, ruff_unicode_names2) live only inside the ruff binary.

## Licence record (metadata only; no ruff code opened)
| package | version | licence | how read |
|---|---|---|---|
| ruff | 0.17.8 | MIT | METADATA `License-Expression: MIT` and `licenses/LICENSE` first line "MIT License", in each of 17 wheels (sha256 matched PyPI digests); SBOM `sboms/ruff.cyclonedx.json`. The sdist is listed in uv.lock but was not downloaded or opened. |

Wheels read (all 17 the lock lists; 14 Linux/macOS plus win32, win_amd64, win_arm64): linux_armv6l; manylinux2014 aarch64, armv7l, i686, ppc64le, s390x, x86_64; manylinux_2_31_riscv64; musllinux_1_2 aarch64, armv7l, i686, x86_64; macosx_10_12_x86_64; macosx_11_0_arm64; win32; win_amd64; win_arm64.
Per wheel: 315-324 SBOM components; every wheel has exactly the same 25 non-safe crates (safe = MIT, BSD-2/3, Apache-2.0, ISC, Zlib, PSF-2.0, Unlicense, 0BSD, CC0, BSL-1.0; OR = any safe choice, AND = all safe, WITH = not safe). Equals the admitted set: YES for all 17. No component lacks a licence; none has a use restriction.

| crates | licence |
|---|---|
| colored 3.1.1, option-ext 0.2.0, version-ranges 0.1.1 | MPL-2.0 |
| terminfo 0.9.0 | WTFPL |
| ar_archive_writer 0.5.3 | Apache-2.0 WITH LLVM-exception |
| icu_collections, icu_locale_core, icu_normalizer, icu_normalizer_data, icu_properties, icu_properties_data, icu_provider (2.4.0); litemap 0.8.0; potential_utf 0.1.3; tinystr 0.8.5; writeable 0.6.4; yoke, yoke-derive 0.8.4; zerofrom, zerofrom-derive 0.1.6; zerotrie 0.2.5; zerovec 0.11.9; zerovec-derive 0.11.7 (18) | Unicode-3.0 |
| unicode-ident 1.0.24 | (MIT OR Apache-2.0) AND Unicode-3.0 |
| ruff_unicode_names2 0.0.25 | (MIT OR Apache-2.0) AND Unicode-DFS-2016 |

## Pin
`dev = ["pytest", "eta-chemkit[cli]", "ruff==0.17.8"]`; not in `dependencies` or an extra. `uv lock` (exit 0): "Added ruff v0.17.8". uv.lock diff: 27 insertions, 0 deletions: the ruff package block (sdist + 17 wheels with hashes) and its two dev-group references. `uv sync` exit 0 (+ ruff==0.17.8); `.venv/bin/ruff` exists. `uv lock --check` exit 0. `uv run ruff --version` prints `ruff 0.17.8`.

## Config
pyproject.toml gained R4 verbatim: `[tool.ruff]` target-version py312, line-length 100, extend-exclude [.agents, docs, spec, missions, lore, skills]; `[tool.ruff.lint]` select [E4, E7, E9, F], unfixable [F401]; `[tool.ruff.format]` defaults. No ignore / per-file-ignores.

## Baseline for slice 02 (recorded only; nothing changed)
- `uv run ruff format --check src tests tools`: exit 1; 59 files would be reformatted, 19 already formatted.
- `uv run ruff check --statistics src tests tools`: exit 1; 32 errors: E402 x23, E741 x4, F401 x3, F541 x1 (fixable), E731 x1.

## Lane runs (each `timeout -s KILL 120 /usr/bin/time -v`; wall / peak RSS / exit)
| command | result | wall | RSS | exit |
|---|---|---|---|---|
| uv lock | Added ruff | 0.26 s | 47.7 MB | 0 |
| uv sync | +ruff | 0.18 s | 40.8 MB | 0 |
| ruff format --check (baseline) | 59 would reformat | 0.04 s | 52.1 MB | 1 (expected) |
| ruff check --statistics (baseline) | 32 errors | 0.02 s | 42.8 MB | 1 (expected) |
| pytest tests/test_licence_gate.py | 27 passed | 0.17 s | 33.4 MB | 0 |
| tools/licence_gate.py | 20 packages, 0 failures (ruff MIT pass) | 0.06 s | 28.8 MB | 0 |
| part 1 (geom) | 604 passed, 1 skipped | 25.58 s | 76.4 MB | 0 |
| part 2 | 1050 passed, 7 skipped | 31.26 s | 170.9 MB | 0 |
| part 3 | 295 passed | 22.69 s | 60.1 MB | 0 |
| part 4 (test_cli) | 432 passed | 14.73 s | 64.9 MB | 0 |
No run over 50 s or 300 MB.

## Commit and hook
Commit 0696169 stages pyproject.toml, uv.lock and the slice records (mission and slice PROGRESS.md, slice SPEC.md task boxes); no .py file. Hook (.agents/scripts/pre-commit) printed nothing beyond git's own commit line: no staged .py, so its ruff step linted nothing. No --no-verify.

## Deviations
- Also read the 3 Windows wheels (the lock lists them); the SPEC names Linux and macOS only.
- Two extra files in the commit beyond the SPEC's two: slice records, per the lead's note.
- Proof-contract boxes in SPEC left unticked for the auditor.
