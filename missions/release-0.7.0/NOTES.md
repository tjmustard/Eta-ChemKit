---
mission: OPR.0.7.0
name: release-0.7.0
created: "2027-01-01"
---

# Notes - release-0.7.0

Context and observations that help the mission but do not change its `SPEC.md` contract or its
`PROGRESS.md` acceptance checklist belong here. `hyper_lore.py note --mission <dir>` appends them.

## Notes

- 2027-01-01 - mission scaffolded.
- 2027-01-01 [lead] (agent:orch-lead, slice 01-ruff-pin) Lead ruling 01-01 10:24Z (builder STOP, row qitem-20270101102304-a77a5b49): ruff 0.17.8 bundles 25 non-safe crates, not TJ's 23; the two extra are unicode-ident ((MIT OR Apache-2.0) AND Unicode-3.0) and ruff_unicode_names2 ((MIT OR Apache-2.0) AND Unicode-DFS-2016). TJ's ruling covers the 23 only, so stay inside it: find the newest ruff release whose SBOM, in every wheel the lock lists, holds exactly TJ's 23 non-safe crates with the same licences. Pin that version. Read licence metadata and the SBOM only, never source. If no release matches, stop again; TJ has a letter (extend A to the 2 crates) in parallel. If TJ answers A before you pin, the current release may be used. anchors: none
- 2027-01-01 [lead] (agent:orch-lead, slice 10-release) TJ versioning rule (01-01 ~03:50 PST, advisor row qitem-20270101102330-55e8243d4cc644ab; TJ '1' = A, every project): going forward, a minor change (a fix or adjustment to something that exists) ships as a point release 0.x.y; only a bigger change moves 0.x. Nothing already released or planned is renumbered. TJ has not yet ruled what counts as minor; the working wording is 'adds something new a user would use' moves 0.x. Eta-ChemKit's milestones follow the handoff (v0.7.0, v0.9.0, v0.9.1, v0.9.2, v1.0.0) and keep their numbers. The deferred-scope runner patch after v0.7.0 (PySCF opt via geomeTRIC, MACE/UMA via ASE, the vdW clash check if TJ allows Alvarez) finishes scope already planned for v0.4.0/v0.5.0, so it ships as v0.7.1. Lead judgement, pending TJ's threshold; if the threshold says otherwise, the lead asks through the advisor. Slice 10 records the rule in the Living Master Plan and CHANGELOG conventions. anchors: none
- 2027-01-01 [lead] (agent:orch-lead, slice 10-release) TJ minor-change test (01-01 ~03:55 PST, advisor row qitem-20270101102510-49a2984ca2c1466c; '1' = A): a release gets a point number 0.x.y when it only fixes or adjusts something that already exists; it gets the next 0.x when it adds something new a user would use. An internal rewrite with no new user-facing thing is minor. This supersedes the lead's 10:24Z working wording. Consequence: the runner update after v0.7.0 adds new user capabilities (PySCF optimisation, MACE/UMA, the vdW clash check), so it is v0.8.0, not v0.7.1. The handoff has no v0.8.0 milestone, so the number is free; v0.9.0, v0.9.1, v0.9.2 and v1.0.0 keep their handoff numbers. Slice 10 records the rule and the test in the Living Master Plan and the CHANGELOG conventions. anchors: none
- 2027-01-01 [lead] (agent:orch-lead, slice 01-ruff-pin) Lead ruling 01-01 10:30Z (second builder STOP, row qitem-20270101102934-66fdd4ae): no ruff release has exactly TJ's 23 non-safe crates. Every release with an SBOM (0.15.13-0.17.8) carries unicode-ident (Unicode-3.0) and a unicode_names2 crate (Unicode-DFS-2016), and older wheels ship no SBOM, so they can't be verified. The ruff slices (01 ruff-pin, 02 restyle, 03 ruff-gate) wait on TJ's letter (extend A to 25, or no ruff). Replan: move 01-03 after 09-skill and before 10-release; 04-lazy-core starts from the plan. If TJ says B, 01-03 close as deferred and the release notes say ruff is not used. If A, they run with 0.17.8 (14-wheel record in row qitem-20270101102304-a77a5b49), and the restyle then covers the CLI code too. anchors: none
- 2027-01-01 [lead] (agent:orch-lead, slice 04-lazy-core) Lead ruling 01-01 10:37Z (builder STOP, row qitem-20270101103625-7dffac3d): approved, the builder's option 1. In tests/test_preflight_validator.py::test_core_geom_and_top_level_do_not_import_validators, skip the module-level 'if TYPE_CHECKING:' node only. It must match exactly a test of the name TYPE_CHECKING or typing.TYPE_CHECKING, with no else branch; an if-node with an else still gets walked. Keep the intent comment: run-time imports only; the guard never runs. That one edit and nothing else in the file. Show a mutation in the proof: an eager 'from eta_chemkit.validators import ...' outside the guard must still fail the test, and so must one inside an 'if TYPE_CHECKING: ... else:' branch. SPEC item 2 stands (every lazy name in the TYPE_CHECKING block). anchors: none
- 2027-01-01 [field-note] (agent:hyper-execute, slice OPR.0.7.0.4) In an isolated (-I) subprocess PYTHONPATH is ignored, so tests/test_adapters.py cannot run in the scratch RDKit env; run tests/rdkit_check there and check the adapter's lazy rdkit import by a direct script instead. anchors: none

## Lore capture

- replans: <filled by the lead at mission close>
- stories: <STORY ids proposed by the scribe, or none>
