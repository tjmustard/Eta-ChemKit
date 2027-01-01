Planned: release-0.7.0 built the eta-chem CLI on argparse, with the shell in slice 05 and the commands in slices 06 to 08.

What forced the replan (replans: 2, second of two):
- Slice 05 stopped on a licence question: a CLI framework's tree needed shellingham (ISC), which is outside the project's MIT, Apache and BSD rule. TJ answered Q-1 A: use Typer, and allow shellingham for that one package, only through the optional [cli] extra.

What changed (commit 4eb011b, "plan: replan release-0.7.0, add slice 11 typer-swap (R23, TJ Q-1 A)"):
- R23: a new slice 11-typer-swap runs after 08-cli-run and before 09-skill. It swaps the whole CLI to Typer at once, keeps every audited behaviour (exit codes, the broken-pipe and signal rules, the import budget) and keeps tests/test_cli.py passing except for the usage-text format. If Typer cannot keep a pinned behaviour, the slice stops and reports; argparse stays.
- shellingham is the one ISC package in the gate, for [cli] only.

Resolver-derived from the lead's replan rulings in missions/release-0.7.0/NOTES.md, not asked by TJ. Proposed for TJ's approval.
