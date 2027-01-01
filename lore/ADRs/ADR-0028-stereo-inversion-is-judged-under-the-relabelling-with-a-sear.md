**Context.** Stereochemical inversion in the topology diff (draft Q-3; red-team RT-03). Droppable slice.

**Decision.** Judged centres are `stereocentres()` of before's graph. Chirality is compared under the relabelling pi: V = det of the unit vectors from the centre to its first three neighbours (before's index order; after uses their pi images); a centre is judged only when |V| >= 0.2 on both sides, otherwise it is listed in `stereo_unjudged`. An inverting identity does not end the search: a non-inverting automorphism is sought first (the meso/C2 case), and only if none exists is the result CHEMICALLY_CHANGED with STEREO_INVERTED.

**Trade-off.** Tetrahedral only (no E/Z, CIP, axial or planar chirality); 1-WL can miss real centres, as `stereocentres()` documents.

**Source.** missions/release-0.4.0/SPEC.md §5.1 R3; lead ruling Q-3 A.
