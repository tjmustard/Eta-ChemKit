---
slice: OPR.0.3.1.5
candidate_sha: f5d0f8c12e91b9c80f4bfecbb5cb0b05a860d518
artifact_type: guard
verdict: CLEAR
money_evidence: "live RDKit 2026.9.2: 0 edge differences incl. 2 RxnCat
  structures, 12 passed 0 skipped; full suite 1308 passed"
---

# OPR.0.3.1.5 proof (builder): Eta-RxnCat set and the v0.3.1 release

Start `dcacabd6fdc817c741202b0730718ffcd7195380`. Runs by hand under the standing operator grant (row qitem-20270101015541-0f8b92925896c595): one at a time, each `timeout -s KILL 120 /usr/bin/time -v`, none killed.

## Item 1: RxnCat allow-list (pinned `ETA_RXNCAT_COMMIT = bec7fa5`, full `bec7fa54c1916f35df7b1789f3273cf30ec1c667`)
Licence: Eta-RxnCat is TJ's MIT project (read-only source; `LICENSE` read in slice 04). Read by metadata only (`git ls-files`, `git show` of `docs/licence-inventory.md`, `tests/e2e/data/structures/RECIPE.md`, ADR-0112 line, the sn2 case `SOURCES.md`); no structure file was opened.

**Included (2)**, both from `tests/e2e/data/cases/sn2-cl-identity-parthiban2001/xyz/`:
| Entry | Path | Blob oid at bec7fa5 |
|---|---|---|
| sn2_cpx | `.../xyz/cpx.xyz` | `b5083f3df88c4520b2d5e95a9feb9bb13da40e1f` |
| sn2_ts | `.../xyz/ts.xyz` | `84c1ac59b911fbaf1f3b8ae2ae7d2d8f565c086f` |
Provenance quoted from the case's `SOURCES.md`: "No coordinate comes from the paper. `seeds.py` (in this directory) writes `xyz/cpx.xyz`, `xyz/ts.xyz` and `graph/sn2.graph.yaml`"; the construction is hand-set round numbers (C-Cl 1.8/3.2/2.3 A, C-H 1.09/1.08 A). `docs/licence-inventory.md`: "No coordinates. One printed number (13.61 kcal/mol) ... the case's structures are built by `seeds.py`". Whole lineage: a committed script and round numbers; the paper supplies one printed energy only. No OIN-SMILES, SI, held-out data or third-party dataset.

**Excluded** (reason from RxnCat's own metadata):
- `tests/e2e/data/structures/starts/*` (35) and the v0.10.7 results built from them: `RECIPE.md`/ADR-0112 say elements, bonds and atom order "came from the 23 old structure files" (replaced because their source did not allow sharing): lineage reaches a paper's SI.
- `ru-metathesis-martinez2022` (coordinates from the paper's SI), `cpa-aza-cope-falcone2021`, `nhc-michael-wang2020`, `ir-ps-hydrogenation-faiges2021` (read from the user's own SI copy) and every result descending from them.
- `tests/fixtures/v0.10.5`/`v0.10.6` sn2 ts_review results, `v0.10.0` cu_ts/crest_cu_ts, `v0.3.0`-`v0.8.0` fixtures: relaxed outputs or fixtures whose input lineage the metadata consulted does not state; unstated means excluded.
Residue: the list is two six-atom structures, so RxnCat-side equivalence on real catalyst structures is still RxnCat's to prove (CHANGELOG "Known limitations").

## Item 2: live run (release RDKit gate, R2)
Check env: `uv venv --python 3.12 <scratch>/chk` (0.00 s, 21 MB, exit 0) and `uv pip install --require-hashes -r tools/rdkit_check/requirements.txt` (0.22 s, 43 MB, exit 0; 13 packages), outside every repository.
`CHEMKIT_REQUIRE_RDKIT_CHECK=1 ETA_TSOPT_REPO=<eta-tsopt> ETA_RXNCAT_REPO=<eta-rxncat> PYTHONPATH=src <chk>/bin/python -m pytest tests/rdkit_check -q -s -rs`: wall 1.22 s, max RSS 84 MB, exit 0. **12 passed, 0 skipped.** Platform `Linux-7.0.0-48-generic-x86_64-with-glibc2.43`, x86_64, rdkit `2026.09.2`. Zero edge differences: builders 19, (a) 200, (b) 200, (c) 81 + 126 other-rule boundaries, (d) 4, (e) 60, R8 synthetic 19, ADR-0016 (Eta-TSOpt 56a8b81) 3, **Eta-RxnCat allow-list 2**. R18: 94 float32 radii equal; differ only V and Ra.

## Items 3-6
`__version__ = "0.3.1"`; `test_public_exports_match_on_both_levels` updated; new `test_version_equals_the_installed_metadata_version` (M9). The first full run found `.venv` holding a stale editable install (`eta-chemkit==0.1.0` metadata, while the code said 0.3.0): the new test caught exactly the drift M9 is about. Fixed by `uv sync --frozen --reinstall-package eta-chemkit` (0.28 s, 41 MB, exit 0; `uv.lock` untouched). CHANGELOG `[0.3.1]` (2027-01-01) with V/Ra, Z 97-118, platform and test-only-RDKit notes and a Data licence subsection; README "Bond rules (v0.3.1)" section, pitch, `covalent_radius(source=, variant=)` entry, Pyykko reference, Status and Built; `docs/ROADMAP.md` Built line (needed by the README check; not in the slice's touches); Living Master Plan line. `python3 .agents/scripts/hyper_readme.py check --release v0.3.1` exit 0 ("agree on 4 released version(s)", one warning: v0.3.1 was not under Planned at v0.3.0).

## Item 7: release gates
| Gate | Command | Wall | Max RSS | Exit | Result |
|---|---|---|---|---|---|
| full suite | `uv run pytest -q -rs` | 45.4 s | 125 MB | 0 | 1308 passed, 7 skipped (rdkit module, 3+1 informational 1e4-atom runs, TSOpt allow-list without `ETA_TSOPT_REPO`, TJ-promotion check) |
| licence gate | `uv run python -I tools/licence_gate.py` | 0.12 s | 29 MB | 0 | 13 packages, 0 failures |
| wheel | `uv build --out-dir <scratch>` | 0.81 s | 38 MB | 0 | `eta_chemkit-0.3.1-py3-none-any.whl`, 22 entries, data `eta_chemkit/core/data/element_data.csv`, nothing under tools/ or tests/ |
| data guard | `python3 .agents/scripts/hyper_data.py validate` | | | 0 | `SOURCES.yml: ok (2 entries)`; `release-lines` prints no line |
`git diff 4274c03 --stat -- uv.lock pyproject.toml docs/handoff` is empty. An earlier full run (stale metadata) exited 1 with one failure, the M9 test, as described above.

## Ledger and lore
`ensure-node --from-spec` exit 0 (skipped glob `tests/rdkit_check/*`; `tests/test_core_asset.py` is owned by core; node `eta_chemkit` gained `docs/Living_Master_Plan.md`); node description version text updated through `ensure-node --description-file` (exit 0). `hypergraph_updater.py --from-diff dcacabd --apply --slice OPR.0.3.1.5 --json` exit 0: nodes core, eta_chemkit, mapping; radius adds geom, graph, ring_scan; unmapped: `docs/ROADMAP.md`, mission PROGRESS/SPEC files, `spec/archive/*`, `spec/compiled/architecture.yml`. Lore stale candidates none. Lore proposal (never approved): ADR-0023 relates to ADR-0021 and proposes the title/text fix naming V and Ra.

## Iteration 2 (audit FAIL 1/5: README name list)
README "The public names" sentence now lists all 12 names of `eta_chemkit.__all__` and `eta_chemkit.core.__all__` (added `covalent_radius`); every name of both `__all__` and `eta_chemkit.geom.__all__` (26) appears in the README (checked by script). `hyper_readme.py check --release v0.3.1` exit 0. Full suite `uv run pytest -q -rs` under the grant: 42.25 s, 125 MB, exit 0, 1308 passed, 7 skipped. Not killed.
