<!-- BEGIN HACF MANAGED BLOCK: hacf -->
# Claude Code Integration Guide

> **HACF as a Toolchain:** This project uses the Hypergraph Agentic Coding Framework
> (HACF) as its development toolchain. The skills in `.agents/skills/`, the scripts
> in `.agents/scripts/`, and the schemas in `.agents/schemas/` are development tools —
> they are **not** subjects of this project's plans, PRDs, or architecture docs.
> When you create SuperPRDs, MiniPRDs, or architecture nodes, you are documenting
> **this project**, not the HACF framework itself.

> **For Human Developers:** See HACF's README (<https://github.com/tjmustard/Hypergraph-Agentic-Coding-Framework#readme>) for the complete usage guide, available slash
> commands, and setup instructions.

---

## For Claude Code: System Mandates

Read `AGENTS.md` for the full framework system mandates that apply to all IDEs. Its first line is
the trailhead: start at `lore/MAP.md`, then `SPEC.md`, then the active mission under `missions/`.
AGENTS.md also lists the lore nodes that bind you and the stated limits of the agent firewall.

**Claude Code-specific overrides and additions:**

### v0.6.0 Notes
- Run every framework script with `python3`, never a bare `python`.
- Lore approvals (`/hyper-lore-approve`, `/hyper-audit` Phase 3.5) need the **default or
  acceptEdits** permission mode; in bypassPermissions, dontAsk or plan the gate hook denies them
  (switch with Shift+Tab and retry).

### Tool Names
When skills say "read/write/run/edit a file," use these Claude Code tools:

| Action | Tool |
|---|---|
| Read a file | **Read** tool |
| Write a file | **Write** tool |
| Edit a file | **Edit** tool |
| Run a shell command | **Bash** tool |
| Ask the user a question | **AskUserQuestion** tool |
| Search file patterns | **Glob** tool |
| Search file contents | **Grep** tool |

### Skill Invocation
Skills are available as slash commands in `.claude/commands/`. Each command is a thin bridge
that reads its corresponding `.agents/skills/hyper-<name>/SKILL.md`. When the user invokes a command,
the skill file provides the full instructions.

### Task Tracking
For any task involving 3 or more steps, use the built-in task tools **before** starting work:
- **TaskCreate** — create tasks with clear subjects
- **TaskUpdate** — mark `in_progress` when starting, `completed` when done
- **TaskList** — check overall progress

### Context Window Management
When a skill instructs you to "open a new context window": **complete the current agent turn**,
then inform the user to start a new conversation thread for the next phase. This prevents
cross-contamination between adversarial agents (the Red Team must not see the Architect's
conversation history).

### Safe Sandboxing & Automation
When instructed to write experimental code, test tools, or execute destructive scripts, you must **always checkout a branch prefixed with `research/` or `swimlane/`**.

These prefixes act as an automatic local sandbox. They are intercepted by a repository `pre-push` hook, physically preventing you from accidentally pushing unstable code or broken logic to the remote server. Never execute large automated changes directly on `main` or a feature branch.

---

## Schema Definitions

See `AGENTS.md` → "Schema Definitions" for SuperPRD, MiniPRD, and architecture.yml schemas.
These are the templates to use when creating specifications for **this project**.
<!-- END HACF MANAGED BLOCK: hacf -->

# Eta-ChemKit: project rules

These rules are the project's own and sit outside HACF's managed block. Each one holds until TJ says otherwise.

- **Inputs are untouchable.** `docs/handoff/` holds TJ's handoff suite (Master Handoff, Living Master Plan, v0.1.0 to v1.0.0, and the zip). Read it; never edit, rename or delete it. A change to an input is TJ's, through the lead. The Living Master Plan the handoff asks the team to maintain is kept as a working copy at `docs/Living_Master_Plan.md`, started from the handoff's version; the handoff copy stays as delivered.
- **Clean room (hard).** Never inspect, read, list, search, copy or derive anything from an `Eta_Scripts` folder (partial Oregon State University ownership; the Master Handoff, section 2, rule 1). That includes a search rooted at `~` or `~/Documents` that could reach it, and asking another seat or tool to look. If a task seems to need it, stop and ask TJ through the lead.
- **OIN-SMILES is on hold.** The handoff's extraction order lists it third, and v0.6.0 plans an optional `[oin]` adapter. No seat reads OIN-SMILES or any `oin-*` path without a separate go from TJ, relayed by the operator. Until then, build nothing that needs to see its code.
- **Eta-RxnCat and Eta-TSOpt are read-only sources.** Both are TJ's own public MIT projects; you may read them and copy their code with attribution: name the source repository, path and commit in the commit message and, for a copied module, in its header. Use read-only commands only there (`git -C <repo> show|log|ls-files`, plain reads): never write, branch, commit, run tests, sync environments or run a heavy job in them, and never route work to their seats.
- **Licence before code, for every dependency** (TJ's hard rule: "Don't look at any code unless the license is confirmed safe first"):
  - read only a licence until it is confirmed safe;
  - the package and its required dependency tree are MIT, Apache-2.0 or BSD-2/3-Clause only (Master Handoff, section 2, rule 2): no ASE, and nothing GPL, AGPL or LGPL;
  - TJ's named exceptions (27 Dec 2026): PSF-2.0 for typing-extensions only, once the licence check confirms it (ChemKit Q5 "A"); numpy's declared licence expression as published, BSD-3-Clause core with bundled runtime libraries under their own licences, including GPL-3.0 WITH GCC-exception-3.1 ("A"); pathspec (MPL-2.0) as a build-time-only exception for hatchling, pinned and listed separately in the licence gate, which fails if pathspec ever reaches the wheel or the runtime environment (Q7 "A"). Nothing else widens without TJ's word;
  - record each check (package, version, licence, how it was read) in the slice proof.
- **External engines are runners only.** PySCF, xTB, MACE and UMA are invoked only as externally installed executables or Python environments. Never bundle, copy or read their source, model code or weights. A missing or failed engine returns a structured error, never a silent fallback to another backend.
- **Denied:** the `treg` tool and skill.
- **Remote.** `origin` is a PUBLIC GitHub repository (https://github.com/tjmustard/Eta-ChemKit, created by TJ). It is TJ's worked example for a public HACF write-up, so the history will be read by others. Nothing is pushed until TJ's go or a release rule he sets. The kit's pre-push hook and the data guard (`SOURCES.yml`) stay on, and the pre-push privacy gate applies on every push.
- **Licence of this repository.** The code is MIT (`LICENSE`, written in the first mission). The licence of any data this project ships is TJ's decision: ask before adding data files under another licence.
- **Compute.** CPU jobs only, and only through the host's heavy-job queue (lease). Any GPU use needs TJ's word.
- **Portability.** Linux and macOS (Master Handoff, section 2, rule 4). Put no home paths, hostnames or machine-specific setup in tracked files.
- **Priority.** Just above OTSLib on the host (TJ, ChemKit Q4 "B"); the full order is kept off this public repo. Its stop line is 80% weekly.
- **Commit footer:** the two lines HACF's commit-msg hook checks, as every HACF project uses:
  - `Agentic-Assistant: OpenRig (Claude Code harness) · model <model-id>`
  - `Agentic-Framework: HACF v<version> (OpenRig)`
