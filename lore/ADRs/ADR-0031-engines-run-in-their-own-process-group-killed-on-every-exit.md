**Context.** The handoff asks for `subprocess.run` with explicit timeouts and scratch directories; `run`'s timeout kills only the direct child, and an interrupt would leave the engine running outside the host's job lane (red team RT-04, RT-15).

**Decision.** Each engine and probe runs with `Popen(start_new_session=True, shell=False, cwd=<scratch>)`. On every exit path (normal exit, timeout, `KeyboardInterrupt`, exception) the whole process group gets SIGTERM, a 2 s grace, SIGKILL, a wait on the leader and a poll until the group is gone. Scratch is removed only after that; a group that still answers keeps its scratch with a WARNING. An interrupt or exception propagates after cleanup. Tests prove a grandchild's death by pipe EOF, not by PID.

**Trade-off.** A deliberate deviation from the handoff's wording, POSIX only (Linux and macOS), and up to about 4 s of cleanup per run in exchange for no surviving process.

**Source.** missions/release-0.5.0/SPEC.md §5.1 R4, R17.
