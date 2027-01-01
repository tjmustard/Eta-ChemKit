# PROOF - OPR.0.4.0.5 Graph engine and graph_key

> A slice is not done until this file maps every `## Proof contract` item of its SPEC.md to
> evidence under `proof/`. Add each C1 artifact with `hyper_spec.py proof`, which writes the
> artifact's header and lists it under "Artifacts"; never place evidence by hand.

## What this proves

[Each Proof contract item, mapped to the artifact that demonstrates it]

## Artifacts

- proof/01-guard.md - guard CLEAR: 116 targeted pass; lane p1 604 pass 26.9s, p2 945 pass 20.9s; gates C60 9 steps, C333 2 steps 0.8s; licence gate exit 0
- proof/02-guard.md - guard CLEAR: U1 iterative (1100 waters find 4.9s, old engine RecursionError); N1 1000 waters key 0.04s; p1 604 pass 35.9s, p2 956 pass 35.5s; licence gate exit 0
- proof/03-qa.md - qa PASS: lane p1 604 pass 32.3s, p2 956 pass 31.3s 168MB; n<=6 exhaustive 156 classes; SRG/CFI pairs differ; gates C60 9, C333 2 steps; 1,100 waters 0.06s

## Residue / caveats

[What is not covered, and where it is tracked]
