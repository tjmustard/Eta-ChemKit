# README refresh for v0.2.0 (working note, not proof)

## CHANGELOG items not in the README

- Error codes added for v0.2.0: `INVALID_ATOM_INDEX`, `INVALID_GEOMETRY_INPUT`, `DEGENERATE_GEOMETRY`, `MISSING_ELEMENT_DATA`, `CORE_MISMATCH`, `INVALID_ELEMENT_DATA`. Not named in the README; a caller can see them only in the CHANGELOG.
- C-1 fix (`normalise_symbol` bounds a digit run before `int()`, so an oversized digit string raises `INVALID_ELEMENT`). A fix, not a usage change; not in the README.

## Roadmap changes not in the README

none (after this refresh: v0.2.0 is in Built in both README and `docs/ROADMAP.md`, and out of Planned in both).

## Citations to check (doc seat judgment)

- Cordero et al., *Dalton Trans.* 2008, 2832-2838, doi 10.1039/b801115j. Entered without a volume or issue number: neither the CHANGELOG nor `SOURCES.yml` gives one, and this note does not guess it. Check against the article header before the next release.

## Planned citations not carried to Built

none (the v0.2.0 Planned line carried no citation).
