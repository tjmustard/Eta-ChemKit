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

## Lore capture

- replans: <filled by the lead at mission close>
- stories: <STORY ids proposed by the scribe, or none>
