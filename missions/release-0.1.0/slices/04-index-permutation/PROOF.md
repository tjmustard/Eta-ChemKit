# PROOF - OPR.0.1.0.4 IndexPermutation

> A slice is not done until this file maps every `## Proof contract` item of its SPEC.md to
> evidence under `proof/`. Add each C1 artifact with `hyper_spec.py proof`, which writes the
> artifact's header and lists it under "Artifacts"; never place evidence by hand.

## What this proves

Every Proof contract item (oracle exit 0 with 95 new tests, every US9 invalid construction including bool keys and values with pickle/deepcopy/hash/set, US7 placement, identity, errors and determinism, US8 bitwise round trips for water, the rich asset and a seeded random 12-atom permutation, and the atom-count mismatch) is shown in proof/01-qa.md.

## Artifacts

- proof/01-qa.md - qa PASS: oracle 242 passed exit 0 (95 new); full 267 passed rc=0; licence gate rc=0; guard removal fails 8 tests
- proof/02-qa.md - qa PASS: oracle 242 passed run=manual rc=0 (95 slice); full job=audit04-full rc=0 267 passed; 200 random round trips bitwise

## Residue / caveats

No dependency added, so no new licence read. `candidate_sha` in proof/01-qa.md is a work-tree snapshot taken before the commit. `asset.py` was not edited. The ledger has no `frozen` or `errors` node, so `permutations`' section 5.2 edges to them are not recorded; the `asset` edge is not recorded either (see the handoff). ruff is not installed; `uvx ruff` at line length 100 was clean on this slice's files. macOS is `unknown` (R-7).
