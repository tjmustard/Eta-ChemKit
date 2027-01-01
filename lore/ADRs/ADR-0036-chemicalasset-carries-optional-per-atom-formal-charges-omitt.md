## Decision
`ChemicalAsset` gains an optional `formal_charges: tuple[int, ...] | None = None`. Its length is checked with the other per-atom lengths (`LENGTH_MISMATCH`, step 2) and its sum against `charge` in a new step 10 (`INVALID_CHARGE`); steps 0-9 are otherwise unchanged. It is left out of `model_dump()` and `model_dump_json()` when `None`, by a serializer mechanism that pydantic 2.6 documents, so every v0.5.0 asset and record stays byte-identical. `None` and a tuple of zeros stay distinct in the model; the RDKit adapter writes `None` when every charge is 0. `IndexPermutation.apply` permutes it; XYZ, z-matrix and runner output geometry leave it `None` (stated). `graph_key` and `diff_topology` ignore it, so `ck1` is unchanged.

## Why
Without per-atom charges a nitro group, an ammonium ion or a zwitterion cannot round-trip through RDKit (TJ's Q-1, taken as A by the lead under the standing rule). Omitting `None` keeps v0.5.0 bytes; keeping the graph key unchanged avoids a `ck1` bump for a rare case.

## Alternatives rejected
Provenance-string charges (B: unvalidatable data in a metadata map); lossy total charge only (C: most charged species fail); `exclude_none` (drops `atom_map_ids: null`); field-level `exclude_if` (newer than the 2.6 floor).

Source: missions/release-0.6.0/SPEC.md, Q-1 A, R5-R8, R24.
