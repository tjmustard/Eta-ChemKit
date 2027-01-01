## Decision
The adapter keeps the asset's Kekulé bonds. `to_rdkit_mol` maps only bond orders 1.0, 2.0 and 3.0 and sanitizes with every documented operation except aromaticity perception, so no aromatic flag is set and the molecule's bonds are the asset's. A bond order of 1.5 is refused ("kekulize first"). `from_rdkit_mol` kekulizes a copy only when the molecule has aromatic bonds. Consequence, stated in the README: two spellings of one polycyclic aromatic can get non-equivalent Kekulé forms and so different `graph_key(bonds="asset")`; the default `bonds="infer"` does not depend on the Kekulé form.

## Why
Default sanitization re-perceives aromaticity, and RDKit's re-kekulization is not documented to return the asset's form, which would break the round trip and make `diff_topology(bonds="asset")` report changed bonds for the same molecule (RT-09, RT-10).

## Alternatives rejected
Mapping 1.5 to aromatic without atom flags (cannot round-trip, RT-20); canonicalizing the Kekulé form (changes the caller's bonds).

Source: missions/release-0.6.0/SPEC.md, R9, R10, R20.
