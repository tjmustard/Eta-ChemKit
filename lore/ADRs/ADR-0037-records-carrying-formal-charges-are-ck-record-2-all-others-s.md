## Decision
A `CalculationRecord` is `ck-record/2` exactly when its `input_asset` or `output_asset` carries `formal_charges`; otherwise it is `ck-record/1` and byte-identical to v0.5.0. Left out, `record_schema` takes the derived value; stated, it must equal it (`ValueError` otherwise). `read_jsonl` reads both and refuses any other schema as unknown before validation, and every `INVALID_RECORD` message it raises names the line's stated schema. A v0.5.0 reader refuses a `/2` line as an unknown schema, never as corrupt data.

## Why
ADR-0035 says a new field means a new schema that old readers refuse explicitly. Bumping only when the new field is present keeps every charge-free record readable by v0.5.0 (the lead's RT-04 ruling, FYI to TJ). Deriving the schema keeps the v0.5.0 tests that refuse a stated `ck-record/2` without charges passing unchanged.

## Alternatives rejected
Keep `/1` and accept that v0.5.0 readers fail with a validation error (breaks ADR-0035's explicit refusal); bump every record to `/2` (makes every v0.6.0 record unreadable by v0.5.0 for no data change).

Source: missions/release-0.6.0/SPEC.md, R4.
