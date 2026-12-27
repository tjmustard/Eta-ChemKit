# PROOF - OPR.0.1.0.2 Core primitives (frozen, errors, elements)

> A slice is not done until this file maps every `## Proof contract` item of its SPEC.md to
> evidence under `proof/`. Add each C1 artifact with `hyper_spec.py proof`, which writes the
> artifact's header and lists it under "Artifacts"; never place evidence by hand.

## What this proves

Every Proof contract item (oracle exit 0 with 32 tests, value semantics of FrozenMap and a FrozenModel holding one, model_copy raising and the model_construct override holding, the pinned 16-code list, the ChemKitError pickle and prefix, the 118-element table and INVALID_ELEMENT cases) is shown in proof/01-qa.md.

## Artifacts

- proof/01-qa.md - qa PASS: oracle exit 0, 32 passed; full 57 passed; licence gate exit 0; model_construct override held
- proof/02-qa.md - qa PASS: audit: oracle 32 passed rc 0; full 57 passed rc 0; licence gate rc 0; ledger core reconciled

## Residue / caveats

No dependency added, so no new licence read. macOS is `unknown` (R-7). ruff is not installed in this environment, so the pre-commit lint is skipped by the hook.
