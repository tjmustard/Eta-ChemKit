# PROOF - OPR.0.3.1.3 Bond rule API with cordero_scaled and pyykko_scaled

> A slice is not done until this file maps every `## Proof contract` item of its SPEC.md to
> evidence under `proof/`. Add each C1 artifact with `hyper_spec.py proof`, which writes the
> artifact's header and lists it under "Artifacts"; never place evidence by hand.

## What this proves

[Each Proof contract item, mapped to the artifact that demonstrates it]

## Artifacts

- proof/03-qa.md - qa PASS: cordero_scaled = v0.3.0 oracle (0 diffs, 549 structures, all scales); pyykko_scaled = Eta-TSOpt covalent_graph (0 diffs, + 3 ADR-0016 structures); full suite 1272 passed rc=0
- proof/01-guard.md - guard CLEAR: Run uv run pytest tests/test_bond_rules.py tests/test_geom_transforms.py -q exit 0, 253 passed, 3 skipped

## Residue / caveats

[What is not covered, and where it is tracked]
