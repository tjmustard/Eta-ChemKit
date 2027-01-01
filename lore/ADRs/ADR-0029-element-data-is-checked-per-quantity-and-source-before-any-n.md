**Context.** A vdW quantity is coming to `element_data.csv`, whose parser applied the covalent range and completeness rule to every row (red-team RT-02; the 0.3.1 `_parse_table` default-count nit).

**Decision.** Each row's value range, unit and gap-free completeness range are looked up by (quantity, source); a row with no rule is INVALID_ELEMENT_DATA; the exactly-one-default check applies to every quantity. Covalent rules and values are unchanged. This lands before any vdW row, in a slice that waits on nobody.

**Trade-off.** A small rule table in place of module constants, so a new quantity can never break the covalent radii that `infer_bonds` needs on every call.

**Source.** missions/release-0.4.0/SPEC.md §5.1 R2; lead ruling RT-02.
