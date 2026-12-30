# PROOF - OPR.0.2.0.3 Kabsch alignment and conserved-core overlay

> A slice is not done until this file maps every `## Proof contract` item of its SPEC.md to
> evidence under `proof/`. Add each C1 artifact with `hyper_spec.py proof`, which writes the
> artifact's header and lists it under "Artifacts"; never place evidence by hand.

## What this proves

[Each Proof contract item, mapped to the artifact that demonstrates it]

## Artifacts

- proof/01-qa.md - qa PASS: builder: oracle 151 passed, full 571 passed, licence 0 failures, ruff clean; rigid-motion rmsd 1.3e-15, mirror det +1 rmsd == Horn within 1e-15
- proof/02-qa.md - qa PASS: audit jobs s03-audit1/2 at 7fb6cb0: oracle 151 passed, full 571 passed, licence 0 failures, ruff clean, own probes 76/76 (mirror == own Horn)

## Residue / caveats

[What is not covered, and where it is tracked]
