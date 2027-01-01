# PROOF - OPR.0.7.0.8 `eta-chem run`: the runners, signals, the joint exit rule and post-run writes

> A slice is not done until this file maps every `## Proof contract` item of its SPEC.md to
> evidence under `proof/`. Add each C1 artifact with `hyper_spec.py proof`, which writes the
> artifact's header and lists it under "Artifacts"; never place evidence by hand.

## What this proves

[Each Proof contract item, mapped to the artifact that demonstrates it]

## Artifacts

- proof/01-guard.md - guard CLEAR: red 47 failed then 57 passed; lane test_cli 344, parts 1-3 (615 with test_cli, 25.6 s) and gate exit 0; signals 143/129/130 leave no group or scratch
- proof/02-qa.md - qa PASS: audit PASS 8fe4ce9..0c7c354: lane test_cli 344, parts 604/1048/615 (<31 s each), gate 0; probes: signals 143/129/130 no group or scratch, exits 0/1/3/4/2 per spec, no fallback

## Residue / caveats

[What is not covered, and where it is tracked]
