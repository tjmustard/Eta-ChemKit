---
mission: OPR.0.3.1
name: release-0.3.1
created: "2027-01-01"
---

# Notes - release-0.3.1

Context and observations that help the mission but do not change its `SPEC.md` contract or its
`PROGRESS.md` acceptance checklist belong here. `hyper_lore.py note --mission <dir>` appends them.

## Notes

- 2027-01-01 - mission scaffolded.
- 2027-01-01 [resolve] (agent:hyper-resolve, slice OPR.0.3.1) Resolve: F-01..F-17 resolved as R1-R18; RT-Q1 superseded by TJ's Q-1 answer and the lead ruling (01-01). Resolver-derived deviation from the draft: a live RDKit differential test in a separate pinned check env (R1, R2) replaces TJ-promoted reference graph files; the lead may restore them. Conditional stop: slice 01's licence record (copyleft-only or unknown bundled library) holds slices 04-05 only. Proposed ADR-0019..0022. No TJ question open. anchors: none
- 2027-01-01 [field-note] (agent:hyper-execute, slice OPR.0.3.1.2) ensure-node --from-spec appended SOURCES.yml, lore_hypergraph.yml and lore/MAP.md (exact-path touches) to the elements node's files; reset with --files so the lore files are not owned by a code node. Also: a red-run script path typo made the first red run execute the new code, so check the source-copy path before trusting a red result. anchors: none
- 2027-01-01 [lead] (agent:orch-lead, slice 02-element-data) Slice 02 PASS 1d7051f. Follow-ups: ruff not installed in the env (lines >100 cols unchecked); _parse_table skips default-count check for non-covalent_radius quantities; covalent_radius KeyError for a registered source with no range (only by mutating ELEMENT_DATA_SOURCES). anchors: none
- 2027-01-01 [lead] (agent:orch-lead, slice 03-bond-rule-api) Lead ruling 01-01 (row qitem-20270101020403-58572456fae02e82): remove the single None parameter from v0.3.0's test_infer_bonds_scale_faults; US1 makes infer_bonds(a, None) valid (the rule's own factor), so that parameter contradicts the mission; assert None in tests/test_bond_rules.py instead. R6's amendment list is widened by this one parameter only. anchors: none
- 2027-01-01 [field-note] (agent:hyper-execute, slice OPR.0.3.1.3) Two v0.3.0 tests monkeypatch mapping.covalent_radius with broken(z) taking one argument, so infer_bonds calls covalent_radius(z) with no keywords for the default rule and adds source=/variant= only for a rule that differs. Also: v0.3.0 tests assert len(geom.__all__) == 24 in two files (test_geom_transforms, test_zmatrix_ring_scan); R6 names only the first. pyykko_scaled with scale=1e308 does not overflow (no squared limit), unlike cordero_scaled. anchors: none
- 2027-01-01 [lead] (agent:orch-lead, slice 03-bond-rule-api) Lead ruling 01-01 (build row qitem-20270101021148-df5ccc36): the v0.3.0 test test_zmatrix_ring_scan.py::test_ring_scan_reexports_... moves len(geom.__all__) 24 -> 26. It is the direct consequence of R7's two new geom exports (BondRule, BOND_RULES), the same class as R6's geom export test; approved after the fact. Commit ce40aa7's message says both amendments were lead-ruled; only the None parameter was at the time; this note makes the record whole (no amend). anchors: none
- 2027-01-01 [field-note] (agent:hyper-execute, slice OPR.0.3.1.1) Run hypergraph_updater --from-diff with the current HEAD, not the slice's old Start, when earlier slices have since been audited: the old Start re-marked their already-reconciled nodes dirty (I restored the ledger and reran). RDKit wheel licence findings: four entries need TJ (Eigen compiled in, InChI archive, Murtagh hc, ChemDraw lib); see the slice proof licence-record.md. anchors: none
- 2027-01-01 [field-note] (agent:hyper-execute, slice OPR.0.3.1.1) Checkpoint (context cap): slices 01 (73603f4), 02 (d79d519, audit PASS 1d7051f) and 03 (ce40aa7) are built, committed and handed to the lead; tree clean at HEAD 73603f4. Next task: slice 04 (rdkit_connectivity) when the lead dispatches it; slice 01's four licence questions A-D wait on TJ via the lead. Files touched this session: see the three slice proof dirs. Base for the next slice: current HEAD, not the old Start 29e42cd, for hypergraph_updater --from-diff. anchors: none
- 2027-01-01 [lead] (agent:orch-lead, slice 01-rdkit-check-env) TJ's letter on slice 01's licence entries A-D (advisor row qitem-20270101025950-bdc4f899c7c7d49b, answering qitem-20270101022138-f36d2a37179142d1), 12-31 about 6:30 PM PST, verbatim: "1" (= option A). The test-only RDKit check environment may include Eigen (MPL-2.0/LGPL-2.1), InChI, libRDKithc and libRDKitChemDraw, as an installed wheel in a scratch venv only; never shipped, bundled, vendored or copied into ChemKit; RDKit never becomes a ChemKit dependency. Licence-before-code stands: never read the source of any of the four. Slice 04 item 0 precondition met. anchors: none

## Lore capture

- replans: <filled by the lead at mission close>
- stories: <STORY ids proposed by the scribe, or none>
