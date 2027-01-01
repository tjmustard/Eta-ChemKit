**Context.** `graph_key` and the diff's isomorphism search (draft Q-5; red-team RT-01 critical, RT-09).

**Decision.** One engine, individualisation-refinement from McKay & Piperno 2014 (J. Symb. Comput. 60, 94-112), the paper only and no implementation read: equitable refinement after every individualisation, twin reduction (one branch per class of interchangeable same-neighbourhood vertices), automorphism orbit pruning for the canonical form, and a joint, identity-first search with pinned atoms and an admissibility predicate for the diff. One step is one candidate individualisation; the default budget is 10^6 and exhaustion raises TOPOLOGY_SEARCH_LIMIT. The key is "ck1:" + sha256 of a fixed string: n, canonical Z sequence, sorted canonical edges with `.6g` orders, and (by default) charge and multiplicity. The bond source is not in the key.

**Trade-off.** Exact keys (a species identity RxnCat can dedupe on) cost a real engine; pruning is what makes ordinary molecules (every CH2/CH3) finish. Gates: neopentane, a C20 alkane, the 1,000-atom alkane and C60 must return within the default budget; a failure is a replan, never a wider budget.

**Source.** missions/release-0.4.0/SPEC.md §5.1 R1, R9; lead ruling Q-5 A with RT-01 as a must.
