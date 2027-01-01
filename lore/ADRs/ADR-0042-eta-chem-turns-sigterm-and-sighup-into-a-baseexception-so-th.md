Context: Python's default SIGTERM disposition exits without running finally blocks, so a killed eta-chem run would orphan the engine's process group and scratch (RT-02, ADR-0031).

Decision (mission R2): main() installs SIGTERM and SIGHUP handlers raising a BaseException subclass that propagates through the runner's cleanup; exit 143 / 129; SIGINT stays 130. Tested with a sleeping fake engine: no process group and no scratch left.

Trade-off: handlers are process-global, so they are installed only inside main() and restored on return.
