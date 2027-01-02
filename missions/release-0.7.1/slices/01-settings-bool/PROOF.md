# PROOF - OPR.0.7.1.1 Settings values serialise by runtime type, proven red-first on the floor and byte-identical to v0.7.0 on the locked env

> A slice is not done until this file maps every `## Proof contract` item of its SPEC.md to
> evidence under `proof/`. Add each C1 artifact with `hyper_spec.py proof`, which writes the
> artifact's header and lists it under "Artifacts"; never place evidence by hand.

## What this proves

[Each Proof contract item, mapped to the artifact that demonstrates it]

## Artifacts

- proof/01-guard.md - guard CLEAR: locked L3/L9 pass; floor L2 red 7 failed, L10 green 308 passed; US3 locked record lines cmp-identical sha256 fd8c2982; L8 exit 0
- proof/02-qa.md - qa PASS: audit PASS c78a7ab..de3294c: floor red 7 failed (committed tests), floor part 3 308 passed; locked parts 1-4 exit 0; US3 locked cmp-identical fd8c2982; --check exit 0

## Residue / caveats

[What is not covered, and where it is tracked]
