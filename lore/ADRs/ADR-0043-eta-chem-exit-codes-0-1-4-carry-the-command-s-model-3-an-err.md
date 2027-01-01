Context: the draft routed every non-ChemKitError exception to 70 'bug', including pydantic ValidationError on input JSON, non-UTF-8 paths, non-UTF-8 stdout and BrokenPipe; and D-1 forbids new error codes (RT-03, RT-05, RT-06).

Decision (mission R3, R5, R6, section 5.3): an input or environment fault never exits 70; each maps to an existing code (INVALID_ZMATRIX, IO_ERROR, RUNTIME_ERROR) or a stated exit (141 for a closed stdout). stdout is written as UTF-8 bytes. Exit 2 is argv shape only, with empty stdout even under --json (Q-A to TJ). For run, exit 1 means read record.status and errors; exit 3 MISSING_OPTIONAL_BACKEND means no runner exists (mace, uma).

Trade-off: agents branch on the exit code first, then on the model; exit 2 carries no JSON unless TJ chooses Q-A B (a new USAGE_ERROR code).
