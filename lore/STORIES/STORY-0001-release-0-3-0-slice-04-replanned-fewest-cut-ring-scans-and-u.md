Planned: release-0.3.0 slice 04 (ring scans) was to build the scan builders on the cut rule of the original plan.

What forced the replan (replans: 1):
- Audit 03 found that the ring-cut loop is greedy. On fused rings it opened extra bonds: a dihedral whose pivot lies in decalin ring B cut the fusion bond and also opened ring A, two cuts where one would do.
- Audit 02 found that a large-n ring placed with jitter gave a near-collinear bend.

What changed (commit e85dc6a, "Replan release-0.3.0 slice 04"):
- R19: a fewest-cut selector. Each scan opens the fewest ring bonds that separate its two sides.
- R20: the large-n ring is placed without jitter.

Consequence carried into v0.3.0: the fewest-cut search is much slower on one very large ring block (about 10 s on a 5000-atom ring, against about 0.05 s before R19). It is recorded as a known limitation in CHANGELOG.md, and a faster cut search is a candidate for a later release.
