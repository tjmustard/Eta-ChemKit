---
id: OPR.0.3.1.5
slice: 05-rxncat-set-and-release
mission: release-0.3.1
status: active
stage: wip
verified: "2027-01-01 against scaffold (hyper_scope slice create)"
created: "2027-01-01"
intent: "Prove rdkit_connectivity live on an Eta-RxnCat allow-list built under the lineage rule, then release v0.3.1 with CHANGELOG, a README Bond rules section stating the RDKit divergences, __version__, the M2/L5/M9 follow-ups and the Living Master Plan line, under v0.3.0's release gates plus the required RDKit run."
depends_on: [OPR.0.3.1.4]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: compiled
node_id: eta_chemkit
parent: null
hacf_touches: ["tests/rdkit_check/*", src/eta_chemkit/__init__.py, tests/test_core_asset.py, CHANGELOG.md, README.md, docs/Living_Master_Plan.md]
hacf_oracle: [[uv, run, pytest, "-q"], [uv, run, python, "-I", tools/licence_gate.py]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Eta-RxnCat equivalence set and the v0.3.1 release

## Intent

Prove `rdkit_connectivity` live on an Eta-RxnCat allow-list built under the lineage rule. Then release v0.3.1 with its CHANGELOG, a README "Bond rules" section stating the RDKit divergences, `__version__`, the folded-in follow-ups M2, L5 and M9, and the Living Master Plan line. The release gates of v0.3.0 apply, plus the required RDKit run (mission R2, R3, R12, R13, R16).

## Covers

US8, US1

## 1. The Confidence Mandate

**Score: 9/10.** The release steps repeat v0.3.0's, and the allow-list rule is fixed by R3. The point short of 10: how many RxnCat structures qualify is unknown until their metadata is read. An empty list is a stated, acceptable outcome, not a failure of the slice.

## Mini-requirements

1. **RxnCat allow-list** (R3). Pin one eta-rxncat commit (`ETA_RXNCAT_COMMIT`, at or after `bec7fa5`). From metadata only (`git log`, `git ls-files`, docs, generator names), list structures that RxnCat's own metadata says RxnCat computed, whose whole input lineage is free of OIN-SMILES, a paper's SI, held-out data and third-party datasets. Record each entry's path, blob oid and the provenance statement quoted in the test module's comment and the proof. Never open a candidate to judge it. List each excluded candidate the metadata named, with the reason. An empty list is allowed; say why.
2. **Live run on the list.** Extend `tests/rdkit_check/test_rdkit_equivalence.py` with the RxnCat set read by `git show` at the pinned commit (argument list, `-c core.fsmonitor=false`, oid check; a missing commit or a wrong oid fails). Through the lane, in the check env, with `CHEMKIT_REQUIRE_RDKIT_CHECK=1` and both repository variables set, run `pytest tests/rdkit_check -q`. Zero edge differences; record platform, rdkit version, per-set counts and 0 skipped. This run is the release's RDKit gate (R2).
3. **Version.** `__version__ = "0.3.1"`; `test_public_exports_match_on_both_levels` updated to `"0.3.1"` (R6); a new test that `eta_chemkit.__version__ == importlib.metadata.version("eta-chemkit")` (M9).
4. **CHANGELOG `[0.3.1]`.**
   - *Added:* the bond rules and `BOND_RULES`/`BondRule` in `eta_chemkit.geom`; `covalent_radius(source=, variant=)`; the Pyykkö column (Eta-TSOpt's transcription) and the Cordero l.s. rows.
   - *Changed:* `infer_bonds(a, None)` now means the rule's factor.
   - *Notes:* the RDKit divergences (R12, R13) and that RDKit is a test-only check environment, never a dependency.
5. **README.**
   - A "Bond rules" section: the three rules with their table (mission §5.4), the caller each matches, the citations, the Z coverage, R12's Z 97-118 divergence and R13's platform note.
   - The `covalent_radius` entry gains `source=`/`variant=`, and the Pyykkö column is described as Eta-TSOpt's transcription.
   - The public name list matches `__all__` at both levels (L5); the top-level `covalent_radius` stays documented (M2, R16).
   - `hyper_readme.py check --release v0.3.1` exits 0.
6. **Living Master Plan** working copy (`docs/Living_Master_Plan.md`): one v0.3.1 line in the existing style, saying that the selectable bond rule shipped and that the handoff suite has no v0.3.x entry. `docs/handoff/` is not touched.
7. **Release gates** as in v0.3.0: the whole suite, the licence gate, the wheel build and the data guard through the lane; `uv.lock` and `pyproject.toml` dependency tables unchanged (`git diff 4274c03 -- uv.lock` empty); the RDKit gate of item 2.
8. **Ledger**: `eta_chemkit` node version text, if it holds one, through `hyper_ledger.py`; `hypergraph_updater.py` on the changed files.

## 3. Implementation Plan (Task List)

- [ ] Build the RxnCat allow-list from metadata (item 1); record inclusions and exclusions.
- [ ] Extend the live module (item 2); run it through the lane in the check env.
- [ ] Version, M9 test, CHANGELOG, README, Living Master Plan (items 3-6).
- [ ] Release gates through the lane (item 7); ledger; proof.

## 4. The Negative Space (Constraints)

- **DO NOT** open an Eta-RxnCat structure to judge its provenance, read one outside the allow-list, or commit any of its coordinates.
- **DO NOT** change `src/` beyond `__version__`, or any slice 02-04 pin.
- **DO NOT** edit `docs/handoff/`, write `tests/fixtures/` or `tests/candidate_outputs/`, tag, or push. The push and tag wait for TJ's go through the lead.
- **DO NOT** fix other release-0.3.0 follow-ups (M3-M8, M10, L1, L3, L4, L6).
- **DO NOT** run anything outside the host heavy-job lane.

## Proof contract

- [ ] The RxnCat allow-list is recorded with the pinned commit, each entry's oid and provenance quote, and each excluded candidate with its reason (or "empty" with why).
- [ ] `pytest tests/rdkit_check -q` in the check env through the lane with `CHEMKIT_REQUIRE_RDKIT_CHECK=1` and both repository variables set: exit 0, zero edge differences, per-set counts, 0 skipped, platform and rdkit version recorded.
- [ ] `uv run pytest -q`, the licence gate, the wheel build and the data guard exit 0 through the lane; `git diff 4274c03 -- uv.lock` is empty.
- [ ] `__version__` is `0.3.1` and equals the installed metadata version (test); CHANGELOG `[0.3.1]` and the README "Bond rules" section exist; `hyper_readme.py check --release v0.3.1` exits 0.
- [ ] The Living Master Plan working copy has the v0.3.1 line; `git diff 4274c03 -- docs/handoff/` is empty.

## Source material

- `missions/release-0.3.1/SPEC.md` §3, §5.1 R2, R3, R6, R12, R13, R16, §5.4; US1, US8.
- `missions/release-0.3.0/slices/05-scan-fixtures-and-release/SPEC.md` (the release gate pattern; context only, closed).
- `README.md`, `CHANGELOG.md`, `docs/Living_Master_Plan.md`, `src/eta_chemkit/__init__.py`, `tests/test_core_asset.py`.

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- OPR.0.3.1.4 (the rule and the live module this slice extends).
