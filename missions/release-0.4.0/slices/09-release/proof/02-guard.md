---
slice: OPR.0.4.0.9
candidate_sha: a927c01a2355e613b8a1d903129e4ed27daff346
artifact_type: guard
verdict: CLEAR
money_evidence: "ruff dropped (SBOM: 23 non-safe crates); pyproject/uv.lock
  equal to c42d96b; lane p1 604 pass 28.0s, p2 998 pass 34.5s; licence gate exit
  0"
---

# OPR.0.4.0.9 guard proof, fix round 1 (drop ruff)

Start 0bdef8e (the round-0 slice commit). Audit FAIL row qitem-20270101055556-ce3827b1; lead's default in row qitem-20270101055631-15bc6112657ad92e.

**The finding.** My round-0 record (proof/01-guard.md) listed only the wheel files whose names contain "licen", so it missed `ruff-0.17.8.dist-info/sboms/ruff.cyclonedx.json`, the CycloneDX SBOM of the crates bundled in the wheel. Its notice of 16 MIT/Expat libraries was true but incomplete, and 01-guard.md's statement "no entry is outside the safe list" is wrong. R17 says any bundled entry outside the safe list stops the slice.

**The SBOM, read from its licence fields only** (each component's `licenses`: name, version, licence; no code read; wheel re-downloaded into a scratch directory and deleted after). Non-safe entries by licence field:
- MPL-2.0 x3: colored 3.1.1, option-ext 0.2.0, version-ranges 0.1.1.
- WTFPL x1: terminfo 0.9.0.
- Unicode-3.0 x18: icu_collections, icu_locale_core, icu_normalizer, icu_normalizer_data and the other ICU crates (all 2.4.0).
- Apache-2.0 WITH LLVM-exception x1: ar_archive_writer 0.5.3.
That is the audit's 23. Two more components combine a safe choice with a non-safe term: ruff_unicode_names2 0.0.25 `(MIT OR Apache-2.0) AND Unicode-DFS-2016` and unicode-ident 1.0.24 `(MIT OR Apache-2.0) AND Unicode-3.0`. The rest are MIT, Apache-2.0, BSD-2/3-Clause, ISC, Zlib, CC0-1.0, Unlicense, BSL-1.0 or a dual of those.

**The fix (lead's default).** ruff removed from `[dependency-groups] dev` (back to `["pytest"]`), `uv lock` (Removed ruff v0.17.8), `uv sync` (`- ruff==0.17.8`; `.venv/bin` has no ruff). `git diff c42d96b -- pyproject.toml uv.lock` is empty: this slice now changes no dependency. `tools/licence_gate.py` allow-list untouched. README has no ruff claim (it never had one); CHANGELOG drops the ruff "Added" line and the restyle note now says lint and format tooling is pending a licence decision. The ledger node description no longer says "dev group pytest and ruff" (1,942 chars via `--description-file`). The hook returns to "ruff not found", as expected. The style commit 70717b7 stands; the files I staged this round are not .py, so no lint ran.

**Audit nit fixed.** README and CHANGELOG said any reorder that moves heavy atoms is CHEMICALLY_CHANGED. Both now say it is CHEMICALLY_CHANGED unless it is an automorphism of the indexed graph (a benzene ring rotation with the bonds remapped reads IDENTICAL_INDEXED); a renumbered benzene or C60 whose indexed bonds then differ, or a heavy-atom isomorphism such as semibullvalene's, is CHEMICALLY_CHANGED.

**Lane** (each `timeout -s KILL 120 /usr/bin/time -v`, one at a time; no .py file changed this round):
- part 1 (`tests/test_geom_transforms.py tests/test_geom_graph.py tests/test_zmatrix_ring_scan.py`): 604 passed, 1 skipped, exit 0, 27.97 s wall, 75.4 MB RSS.
- part 2 (every other `tests/test_*.py` by explicit path + `tests/rdkit_check`): 998 passed, 6 skipped, exit 0, 34.48 s wall, 168.8 MB RSS.
- acceptance `uv run pytest tests/test_preflight_validator.py tests/test_topology_diff.py -q`: 131 passed, exit 0.
- `uv run python -I tools/licence_gate.py`: exit 0, 13 packages, 0 failures, with ruff absent.
- `hypergraph_updater.py --from-diff 0bdef8e --apply --slice OPR.0.4.0.9 --json`: exit 0, node `eta_chemkit`, `unmapped` = the slice PROGRESS/SPEC files, `spec/archive/` and `architecture.yml`; no lore marked stale. `progress --event executed` exit 0.

**For the auditor.** The lead's NOTES ruling (05:57Z) and your audit_failed marks are in this commit. Proof-contract item 3 (ruff's licence record, `ruff check` exit 0) now reads as not applicable: ruff is not a dependency, and the only licence record is the finding above. The lead rules whether that item is struck or met by this proof.
