**Context.** Calculation records are JSONL logs a user may share, in a project whose repository is public (red team RT-10, RT-13, RT-14).

**Decision.** `record_schema` is `ck-record/1`; a new field means a new schema, which old readers refuse explicitly. `append_jsonl` writes one whole line with a single write on an `O_APPEND` descriptor under `flock`, without `fsync`. `read_jsonl` is strict: a malformed, empty, unknown-schema or torn line raises `INVALID_RECORD` naming the line. Before recording, the scratch path in tails and messages becomes `<scratch>`; `scratch_dir` is set only when kept; ChemKit writes no environment-variable value into a record; tails are read from the file's end and capped at 4,000 characters. `executable_path` stays verbatim as provenance, and the README lists each field that can carry a local path.

**Trade-off.** A strict reader makes one torn line an explicit error instead of a silent skip, and scrubbing is limited to paths ChemKit created.

**Source.** missions/release-0.5.0/SPEC.md §5.1 R10, R13, R14.
