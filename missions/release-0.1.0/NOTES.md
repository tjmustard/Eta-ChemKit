---
mission: OPR.0.1.0
name: release-0.1.0
created: "2026-12-27"
---

# Notes - release-0.1.0

Context and observations that help the mission but do not change its `SPEC.md` contract or its
`PROGRESS.md` acceptance checklist belong here. `hyper_lore.py note --mission <dir>` appends them.

## Notes

- 2026-12-27 - mission scaffolded.
- 2026-12-27 [field-note] (agent:hyper-execute, slice OPR.0.1.0.1) uv.lock lists the dynamic-version project without a version; the gate skips it. hatchling 1.33.0 also needs tomlkit (MIT), which the first-pass note missed. numpy 2.5.5's declared expression has no GPL; libgfortran (GPL-3.0-or-later WITH GCC-exception-3.1) is only in its bundled LICENSE.txt. The ledger did not exist; ran hyper_ledger.py init, then ensure-node eta_chemkit as System. anchors: none
- 2026-12-27 [field-note] (agent:hyper-execute, slice OPR.0.1.0.2) ensure-node for a new node needs --dimension Module (core registered so); model_construct override held, no R7 fallback; FrozenMap schema needs a before-validator to accept any Mapping under strict mode. anchors: none
- 2026-12-27 [field-note] (agent:hyper-execute, slice OPR.0.1.0.3) Pydantic wraps only ValueError and AssertionError from a validator, so step-0 type faults raise ValueError (-> ValidationError) while ChemKitError (an Exception) passes through unwrapped; a TypeError would escape raw. anchors: none
- 2026-12-27 [field-note] (agent:hyper-execute, slice OPR.0.1.0.3) ensure-node --from-spec skipped tests/test_core_asset.py (owned by core), so node asset lists only asset.py; its section 5.2 edges to frozen, elements and errors are absent because the ledger has no such nodes. anchors: none
- 2026-12-27 [field-note] (agent:hyper-execute, slice OPR.0.1.0.4) IndexPermutation._permute guards isinstance(asset, ChemicalAsset) before n_atoms, so a 0-d array or None is INVALID_PERMUTATION, not AttributeError; from_mapping derives the inverse under try/except TypeError so an unhashable value reaches the validator. anchors: none
- 2026-12-28 [field-note] (agent:hyper-execute, slice OPR.0.1.0.5) The licence gate cannot pass a lowest-direct env against the repo uv.lock (it compares installed with locked versions), and numpy below 2.4 declares only the ambiguous "BSD License" classifier; R13 run used a scratch lock (pytest>=8 in the scratch dev group only) and the numpy floor was raised to >=2.4.0 (resolves 2.4.1). normalise_symbol raises a raw ValueError on a 5000-digit symbol (int limit); io_xyz guards it, elements.py left untouched. anchors: none
- 2026-12-28 [field-note] (agent:orch-lead, slice OPR.0.1.0.5) Correction to the slice 05 field note above: the numpy floor is >=2.4.1, not >=2.4.0 (2.4.0 is yanked on PyPI and was never run; audit U2, fix 9850a6f, PASS at cfc2dac). anchors: numpy-floor

## Lore capture

- replans: 0
- stories: none
