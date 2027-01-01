Planned: release-0.7.0 ran the ruff slices (01 ruff-pin, 02 restyle, 03 ruff-gate) before the CLI and the skill.

What forced the replan (replans: 2, first of two):
- Slice 01 stopped twice on the licence check. No ruff release with an SBOM (0.15.13 to 0.17.8) carries exactly TJ's 23 non-safe crates: each adds unicode-ident (Unicode-3.0) and a unicode_names2 crate (Unicode-DFS-2016). The lead's question Q-R was answered A (25 crates, pin 0.17.8) under TJ's tool-use rule, with one proof line.

What changed (commit 89cbd8f, "plan: replan release-0.7.0, ruff slices after the skill (R22)"):
- R22: the ruff slices move after 09-skill and before 10-release, so the ruff restyle covers the CLI code too. The chain after both replans is 04, 05, 06, 07, 08, 11, 09, 01, 02, 03, 10.
- Ruff stays a development-only tool: never in the wheel, an extra, the runtime environment or an import.

Resolver-derived from the lead's replan rulings in missions/release-0.7.0/NOTES.md, not asked by TJ. Proposed for TJ's approval.
