# PROOF - OPR.0.1.0.5 XYZ I/O, public exports and acceptance

> A slice is not done until this file maps every `## Proof contract` item of its SPEC.md to
> evidence under `proof/`. Add each C1 artifact with `hyper_spec.py proof`, which writes the
> artifact's header and lists it under "Artifacts"; never place evidence by hand.

## What this proves

Every Proof contract item (slice file 376 passed, whole suite 401 passed on the locked environment and in a lowest-direct scratch environment, licence gate rc=0 in both, every US10 fault with its code, line prefix and atom index, byte-identical write-read-write including the sub-precision negatives, round trips, the exports, the timings) is shown in proof/01-qa.md.

## Artifacts

- proof/01-qa.md - qa PASS: full 401 passed job=slice05-full-final rc=0; lowest-direct (pydantic 2.6.0, numpy 2.4.1) 401 passed rc=0 and gate rc=0; numpy floor raised to 2.4.1 (fix round 1; 2.4.0 is yanked); py3.13 unknown
- proof/02-qa.md - qa PASS: auditor reran at 9850a6f: 404 passed locked and lowest-direct (numpy 2.4.1, pydantic 2.6.0), gate rc=0 both; --inf/+-nan/-+infinity XYZ_PARSE_ERROR

## Residue / caveats

Python 3.13 and macOS are `unknown` (3.13 is not installed here; no interpreter was downloaded). The numpy floor rose from 1.26 to 2.4.1 (the gate cannot accept the classifier-only licence of earlier releases; 2.4.0 is yanked and never ran, so 2.4.1, the lowest uv resolves, is the floor). The lowest-direct run uses a scratch lock and `pytest>=8` in the scratch dev group only. No dependency was added, so no new licence read; the table in proof/01-qa.md derives from uv.lock. ruff is not installed; `uvx ruff` at line length 100 was clean. `elements.normalise_symbol` still raises a raw ValueError on a digit string past Python's int limit; io_xyz guards its own calls and elements.py was left alone (outside this slice's touches).
