Context: write_xyz always replaces (os.replace), so an exists() check before it is a race, and a failed side effect after a long run could lose the record (RT-01).

Decision (mission R1): every --out/--out-dir/--record target is checked before any computation; without --force the CLI writes through a temp file and os.link, which fails atomically if the target exists, with no fallback to replacing; --out-dir refuses stale frame_*.xyz files rather than deleting them; the CLI never deletes a file it did not create. If a requested write fails after the result exists, the model still goes to stdout and the exit is 4.

Trade-off: a filesystem without hard links gets IO_ERROR instead of a silent replace; exit 4 breaks 'exit 0/1 means fully succeeded' and is named in the exit table.
