# PROOF - OPR.0.1.0.3 ChemicalAsset

> A slice is not done until this file maps every `## Proof contract` item of its SPEC.md to
> evidence under `proof/`. Add each C1 artifact with `hyper_spec.py proof`, which writes the
> artifact's header and lists it under "Artifacts"; never place evidence by hand.

## What this proves

Every Proof contract item (oracle exit 0 with 110 new tests, one test per US3 fault with the exact code and `bool` in every integer field, the multi-fault ladder, the pinned pass-through on pydantic 2.14.4, US4 value semantics, US5, US6 and US13 tests, the 10^4-atom construction time) is shown in proof/01-qa.md.

## Artifacts

- proof/01-qa.md - qa PASS: oracle exit 0, 142 passed (110 new); full 167 passed; licence gate exit 0; pass-through held on pydantic 2.14.4
- proof/02-qa.md - qa PASS: audit iter 2: full 172 passed exit 0; new tests fail on old _is_seq (5 failed, exit 1); 36-input probe no escape

## Residue / caveats

No dependency added, so no new licence read. `candidate_sha` in proof/01-qa.md is a work-tree snapshot taken before the commit. The ledger has no `frozen`, `errors` or `elements` nodes, so `asset`'s section 5.2 edges are not recorded (see the handoff). ruff is not installed in the environment, so the pre-commit lint is skipped by the hook; ruff 0.17.6 via `uvx` was clean on this slice's files. macOS is `unknown` (R-7).
