Wording correction for ADR-0021 (still PROPOSED; this node proposes the text, it approves nothing). ADR-0021's title and body say rdkit_connectivity diverges from RDKit "only at Z 97-118 and off Linux x86-64", and "there is no divergence list". Lead ruling 01-01 (release-0.3.1 NOTES, R18) keeps Cordero 2008 Table 2 for V (1.53 A; RDKit 2026.9.2 holds 1.52) and Ra (2.21 A; RDKit holds 2.20), so V and Ra are named divergences too: a pair with V or Ra within about 0.01 A of the limit can differ.

Proposed title: "rdkit_connectivity emulates RDKit's insertion order in pure numpy; named divergences: Z 97-118, V and Ra radii, and off Linux x86-64".
Proposed replacement for "there is no divergence list": "the divergence list is Z 97-118 (MISSING_ELEMENT_DATA, where RDKit uses 1.9 A), the V and Ra radii (ChemKit keeps Cordero 2008: 1.53 and 2.21 against RDKit's 1.52 and 2.20), and platforms other than Linux x86-64; any other difference from live RDKit is a defect".

The README "Bond rules" section and CHANGELOG [0.3.1] already state the three divergences. Source: mission release-0.3.1 R12, R13, R18 and the lead ruling; slice OPR.0.3.1.5.
