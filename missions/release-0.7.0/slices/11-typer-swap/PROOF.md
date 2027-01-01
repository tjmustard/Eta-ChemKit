# PROOF - OPR.0.7.0.11 Swap the `eta-chem` front end from argparse to Typer (Q-1 A)

> A slice is not done until this file maps every `## Proof contract` item of its SPEC.md to
> evidence under `proof/`. Add each C1 artifact with `hyper_spec.py proof`, which writes the
> artifact's header and lists it under "Artifacts"; never place evidence by hand.

## What this proves

[Each Proof contract item, mapped to the artifact that demonstrates it]

## Artifacts

- proof/01-guard.md - guard CLEAR: red 26+2 failed then green; test_cli 370, parts 1-3 and gate exit 0 (part 3 + test_cli 34.7 s, split as part 4); licence tree = mission table; import budget holds; 0 usage-text edits
- proof/02-guard.md - guard CLEAR: red 16 failed then 28 passed; lane parts 1-4 and gate rc0; help walk rejects unknown commands and dangling options (exit 2)
- proof/03-guard.md - guard CLEAR: red 27 failed then 61 passed; lane parts 1-4 and gate rc0; values and --version checked before --help
- proof/04-qa.md - qa PASS: lane 4 parts rc0 (604+1050+271+432); gate 19/0; no-extras export typer-free; help rows match argparse or item 4; R10 mutation 39/42 fail; ledger cli+eta_chemkit clean

## Residue / caveats

[What is not covered, and where it is tracked]
