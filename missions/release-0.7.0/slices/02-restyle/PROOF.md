# PROOF - OPR.0.7.0.2 The mechanical ruff restyle, AST-proven

> A slice is not done until this file maps every `## Proof contract` item of its SPEC.md to
> evidence under `proof/`. Add each C1 artifact with `hyper_spec.py proof`, which writes the
> artifact's header and lists it under "Artifacts"; never place evidence by hand.

## What this proves

[Each Proof contract item, mapped to the artifact that demonstrates it]

## Artifacts

- proof/01-guard.md - guard CLEAR: 59 files AST-identical, surface sha256 equal, 10 per-file ignores, parts 1-4, gen_api --check and gate exit 0, 20 nodes flagged
- proof/02-qa.md - qa PASS: AST-identical 59 files (F541 only), surface sha256 equal, parts 1-4 unchanged counts, rdkit_check 263 passed, ledger 21 nodes reconciled

## Residue / caveats

[What is not covered, and where it is tracked]
