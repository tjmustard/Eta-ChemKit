## Decision
The RDKit adapter fails closed on stereo and never claims stereo the user did not ask for. The stereo check compares only the stereo centres and double bonds the input specified (CIP labels perceived from the 3D conformer against the input's, on the input's atom indices); unspecified ones embed normally and are counted in `provenance["stereo_unspecified"]`. `from_smiles(..., embed_3d=False)` refuses a SMILES with specified stereo (`UNSUPPORTED_STRUCTURE`); without stereo it gives a 2D depiction marked `coords_kind = "2d_depiction"`, in depiction units, not Å. `from_rdkit_mol` refuses a non-3D conformer with specified stereo and tags that disagree with the geometry. `to_rdkit_mol` reads stereo from 3D unless `coords_kind` is `2d_depiction`.

## Why
A whole-molecule canonical-SMILES comparison rejects every input with an unspecified centre (RT-02). Refusing stereo under `embed_3d=False` is ADR-0030's fail-closed stance and can be loosened later without breaking a caller, where tightening a warning later would break one (RT-11, resolve's judgement within the lead's ruling).

## Alternatives rejected
A warning under `embed_3d=False` (needs a warnings API, and silently loses stereo for callers who ignore it); treating all-z-zero coordinates as 2D (loses E/Z on flat 3D structures, RT-12).

Source: missions/release-0.6.0/SPEC.md, R2, R11, R12, R17.
