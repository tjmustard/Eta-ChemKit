**Context.** The handoff's strict covalent valence check under the organic profile (draft Q-2; red-team RT-05, RT-12).

**Decision.** ChemKit's own table, textbook valences, no dataset copied: (neutral, charged) maxima for H 1/1, B 3/4, C 4/4, N 3/4, O 2/3, F 1/1, Si 4/4, P 5/6, S 6/6, Cl 1/4, Br 1/5, I 1/7; other elements unchecked. Above neutral and within charged is a WARNING; above charged is an ERROR for heavy atoms. An H above its maximum under inferred bonds is always a WARNING (bridging H, inference artefacts). Metal contacts are not counted for non-metals under organometallic and ts_guess, and everything is a WARNING under ts_guess.

**Trade-off.** Two limits avoid false ERRORs on zwitterions and onium ions while still failing a pentavalent carbon; a nitro drawn N(=O)=O with supplied bonds is an ERROR by design.

**Source.** missions/release-0.4.0/SPEC.md §5.1 R5; lead ruling Q-2 A.
