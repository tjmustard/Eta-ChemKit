---
id: OPR.0.6.0.4
slice: 04-rdkit-to
mission: release-0.6.0
status: active
stage: wip
verified: "2027-01-01 against scaffold (hyper_scope slice create)"
created: "2027-01-01"
intent: "Build to_rdkit_mol with formal charges per R3, the asset's Kekule bonds kept by sanitizing without aromaticity perception (R9), stereo from 3D unless the coordinates are a depiction (R12), and bond-less or 1.5-order assets refused (R9, R20), and prove both round trips live."
depends_on: [OPR.0.6.0.3]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: adapters
parent: eta_chemkit
hacf_touches: ["src/eta_chemkit/adapters/*.py", tests/test_adapters.py, tests/rdkit_check/test_rdkit_adapter.py]
hacf_oracle: [[uv, run, pytest, tests/test_adapters.py, tests/test_formal_charges.py, tests/rdkit_check, "-q"], [uv, run, python, "-I", tools/licence_gate.py]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: ChemKit into RDKit (to_rdkit_mol) and the round trips

## Intent

Build `to_rdkit_mol` per mission §5.3 (formal charges per R3, the asset's Kekulé bonds kept by sanitizing without aromaticity perception per R9, stereo from 3D unless the coordinates are a depiction per R12, bond-less and 1.5-order assets refused per R9 and R20) and prove both round trips live.

## Covers

US6, US7

## 1. The Confidence Mandate

**Score: 9/10.** Mission §5.3, R3, R5, R9, R10, R12, R15 and R20 fix every step and refusal, and slice 03 has proven the converter and the check environment. The point short of 10 is whether RDKit's documented sanitize flags keep a non-default Kekulé form through `from_rdkit_mol`; the naphthalene test settles it, and a failure is a stop for the lead.

## Mini-requirements

1. **`to_rdkit_mol`** per mission §5.3 steps 1-5: type check, `require("rdkit")`; refusals (R3, R9, R20); one atom per asset atom in order with no implicit Hs, formal charges (or 0), atom map numbers; single, double and triple bonds; one conformer; sanitize without aromaticity perception, a failure giving `UNSUPPORTED_STRUCTURE` with the exception type; stereo from 3D unless `coords_kind == "2d_depiction"` (R12); the four `eta_chemkit_*` properties.
2. **Radicals** (R15): no per-atom radical electrons are set; the multiplicity property carries the multiplicity.
3. **Live tests** (added to `tests/rdkit_check/test_rdkit_adapter.py`): US6 both ways for every US3 asset; naphthalene in the Kekulé form RDKit would not choose survives `from_rdkit_mol(to_rdkit_mol(a))` (R9); a hand-made all-zeros `formal_charges` asset comes back as `None` (R5); a flat 3D E-alkene keeps E (R12); R10's `graph_key(bonds="asset")` difference between two spellings of naphthalene, and the equality under `bonds="infer"`; a `from_smiles` → `to_rdkit_mol` → `from_rdkit_mol` chain clears `smiles` and the `embed_*` keys (R13); each `to_rdkit_mol` refusal (R3, R9's 1.5, R20) and its code.
4. **Core tests** (`tests/test_adapters.py`): the placeholder test of slice 01 for `to_rdkit_mol` is replaced by its pre-import type check; nothing needs rdkit.
5. **Placeholder gone:** no adapter function raises "not yet built".

## 3. Implementation Plan (Task List)

- [x] Read and cite the RDKit documentation for each new call (editable molecule, conformer, sanitize flags, stereo from 3D, properties).
- [x] Write item 3's live tests first; run them in the check environment through the lane and record which fail.
- [x] `to_rdkit_mol` (items 1-2).
- [x] The live module with `CHEMKIT_REQUIRE_RDKIT_CHECK=1` through the lane, 0 skipped, timings recorded; parts 2 and 3 and the licence gate through the lane.
- [x] `hypergraph_updater.py --from-diff`; write the proof with `hyper_spec.py proof`.

**Operating notes.** As slice 03: the scratch check environment, the host lane, explicit staging.

## 4. The Negative Space (Constraints)

- **DO NOT** guess a charge site (`formal_charges=None` with `charge != 0` is refused), map 1.5 to aromatic, or infer bonds.
- **DO NOT** run aromaticity perception in `to_rdkit_mol`'s sanitization.
- **DO NOT** read RDKit's source; cite each call.
- **DO NOT** edit an older test, or add a package to the check environment.

## Proof contract

- [x] The live module passes with `CHEMKIT_REQUIRE_RDKIT_CHECK=1` and 0 skipped through the lane (timings recorded); parts 2 and 3 and the licence gate exit 0.
- [x] US6: `from_rdkit_mol(to_rdkit_mol(a))` equals `a` in every field but provenance for every US3 asset and for the non-default naphthalene form; `to_rdkit_mol(from_rdkit_mol(m))` keeps order, elements, Kekulé orders, formal charges, map numbers and coordinates bitwise.
- [x] US7: each `to_rdkit_mol` refusal (R3, R9, R20) gives `UNSUPPORTED_STRUCTURE` with its fix; no placeholder remains.
- [x] R10, R12 and R13 each have a passing live test; the citation table covers every new RDKit call.

## Source material

- `missions/release-0.6.0/SPEC.md` §5.3, R3, R5, R9, R10, R12, R13, R15, R20.
- `src/eta_chemkit/adapters/rdkit_adapter.py` (slice 03), `tests/rdkit_check/test_rdkit_adapter.py` (slice 03).
- RDKit's published documentation.

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- OPR.0.6.0.3 (the converter, the live module, the check environment).
