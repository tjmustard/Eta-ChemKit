## Decision
Optional backends are loaded only by `eta_chemkit.adapters._backend.require(name)`, at call time, from the caller's own environment. An `ImportError` and any other `Exception` raised by the import both become `ChemKitError(MISSING_OPTIONAL_BACKEND)` (`from None`, the exception type named, no path or exception text); `BaseException` propagates. `import eta_chemkit` and `import eta_chemkit.adapters` import no backend. The adapter functions are exported from `eta_chemkit.adapters` only, not the top level. The `rdkit` and `oin` extras stay empty, and RDKit is never a ChemKit dependency. The OIN-SMILES adapter plugs into the same loader later, with no change to it.

## Why
The Master Handoff keeps the core pure Python plus numpy and pydantic, and RDKit's wheel bundles native libraries allowed only in the test-only check environment (ADR-0020). A broken native install must not leak a traceback (RT-14b). A top-level `from_smiles` would not say which backend it uses once OIN exists (D-5).

## Alternatives rejected
Filling the `rdkit` extra (Q-2 C: needs a new licence letter from TJ); removing the empty extras (Q-2 B: departs from the handoff layout); catching only `ImportError`.

Source: missions/release-0.6.0/SPEC.md, Q-2 A, D-5, R14, §5.6.
