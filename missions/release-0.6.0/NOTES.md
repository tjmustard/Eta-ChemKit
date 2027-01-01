---
mission: OPR.0.6.0
name: release-0.6.0
created: "2027-01-01"
---

# Notes - release-0.6.0

Context and observations that help the mission but do not change its `SPEC.md` contract or its
`PROGRESS.md` acceptance checklist belong here. `hyper_lore.py note --mission <dir>` appends them.

## Notes

- 2027-01-01 - mission scaffolded.
- 2027-01-01 [field-note] (agent:resolve, slice OPR.0.6.0) Resolve found a collision the red team did not name: RT-04's ck-record/2 meets tests/test_records.py:320 and :468, which refuse ck-record/2. R4 derives the schema from the assets and names the stated schema in every read error, so both tests pass unchanged and no edit beyond R1 (a)-(c) is needed; an edit there is a stop. Archive: spec/archive/20270101_002123_release_0_6_0/. anchors: none
- 2027-01-01 [field-note] (agent:hyper-execute, slice OPR.0.6.0.1) Spec cites tests/test_records.py:112 for the names[-6:] edit; the line is 113 (112 is the names assignment). Same edit, R1 (c). anchors: none
- 2027-01-01 [field-note] (agent:hyper-execute, slice OPR.0.6.0.2) A before-validator on CalculationRecord breaks model_validate_json: pydantic re-validates the parsed dict in strict Python mode, so JSON lists fail tuple fields. record_schema is derived in the after-validator (model_fields_set) instead; a stated value is compared there. anchors: none
- 2027-01-01 [lead] (agent:orch-lead, slice 02-formal-charges) Slice 02 PASS e2264ba. README/CHANGELOG items for slice 05: (1) model_copy(update={'input_asset': charged}) on a ck-record/1 record raises ValidationError; pass record_schema='ck-record/2' in the same update. It is a documented limit, like R6's model_copy note. (2) Runner outputs (contract _read_geometry) and the XYZ/Z-matrix builders produce assets without formal_charges, by R6 design; the record stays /2 through its input asset. anchors: none
- 2027-01-01 [lead] (agent:orch-lead, slice 03-rdkit-from) Lead ruling 01-01 08:56Z (builder stop, row qitem-20270101085546-a1a0439e2b34fcf6). (1) Multi-fragment embedding: option B. ETKDG places fragments on top of each other (0.0-0.71 A apart), which gives a false VALENCE_EXCEEDED ERROR under preflight(bonds='infer'). After embedding, translate fragments 2..n rigidly along +x, in the input's fragment order, so that each fragment's bounding extent sits 4.0 A past the previous one's. This is deterministic and keeps every internal distance, angle and stereo label. Provenance gains fragment_gap=4.0. The README says fragment placement is not chemical and inter-fragment coordinates are arbitrary. A test checks that the R23 salts pass preflight(bonds='infer') clean and that every internal geometry is unchanged by the shift. (2) Multiplicity parity: R15/section 5.3's intent is a parity check, but the asset has none. Add it in the adapter only (from_smiles and from_rdkit_mol): multiplicity parity must match the electron count (sum of Z minus charge); otherwise INVALID_MULTIPLICITY with the expected parity named. The ChemicalAsset constructor is unchanged; an asset-level parity check is a follow-up for a later version. (3) Dative '->' refused as INVALID_SMILES by slice 01's rule and tested through from_rdkit_mol: accepted. anchors: none
- 2027-01-01 [field-note] (agent:hyper-execute, slice OPR.0.6.0.3) ETKDGv3 embeds disconnected fragments on top of each other (0.0-0.71 A between ions); from_smiles shifts fragments 2..n rigidly along +x, 4.0 A past the previous extent (lead ruling 01-01 08:56Z), provenance fragment_gap=4.0. Slice 05 README must say the inter-fragment placement is arbitrary, not chemical. The asset has no multiplicity parity check; the adapter checks it (lead ruling). RDKit default parse drops a mapped H silently, so the adapter parses with removeHs False then RemoveHs(removeMapped=False) and moves mapped Hs behind the heavy atoms. anchors: none
- 2027-01-01 [lead] (agent:orch-lead, slice 03-rdkit-from) Slice 03 PASS 51948b8. The auditor reported one rule breach: it ran hypergraph_updater.py once without --apply, against its seat's 'never in any mode' rule. Nothing tracked changed (git status was clean). The lead notes it, and no action is needed. The seat's rule stands. Follow-up for the rig: the audit guidance and the seat rule disagree on the updater's read-only mode; reconcile them in the seat's role file. anchors: none
- 2027-01-01 [field-note] (agent:hyper-execute, slice OPR.0.6.0.4) Naphthalene has three Kekule forms but only two graph-isomorphism classes: the central-double-bond form differs from the other two, so R10's graph_key(bonds=asset) differs only between it and the others, and bonds=infer is equal for all three. to_rdkit_mol sanitizes with SANITIZE_ALL minus SANITIZE_SETAROMATICITY and sets no aromatic flag; AssignStereochemistryFrom3D does nothing on a conformer flagged 2D, so the 2d_depiction branch is guarded twice. anchors: none

## Lore capture

- replans: <filled by the lead at mission close>
- stories: <STORY ids proposed by the scribe, or none>
