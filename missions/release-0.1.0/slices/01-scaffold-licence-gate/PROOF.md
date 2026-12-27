# PROOF - OPR.0.1.0.1 Scaffold and licence gate

> A slice is not done until this file maps every `## Proof contract` item of its SPEC.md to
> evidence under `proof/`. Add each C1 artifact with `hyper_spec.py proof`, which writes the
> artifact's header and lists it under "Artifacts"; never place evidence by hand.

## What this proves

Every Proof contract item (OPEN-1 verdicts and the lock-derived licence table, `uv sync` and gate exit 0, the 25 gate tests, `uv build` and wheel metadata, the version assertion, the `tomllib` read) is shown in proof/01-qa.md.

## Artifacts

- proof/01-qa.md - qa PASS: licence gate exit 0, 25 tests pass, wheel built with PEP 639 metadata and 3 extras
- proof/02-qa.md - qa PASS: audit reruns: gate rc=0, 25 tests pass, wheel MIT with 3 extras, LGPL synthetic rc=1

## Residue / caveats

macOS is `unknown` (R-7); lowest-direct floors belong to slice 05 (R13). The pathspec build-time exception is not yet in the project CLAUDE.md rule (the lead adds it).
