---
id: OPR.0.3.1.1
slice: 01-rdkit-check-env
mission: release-0.3.1
status: active
stage: wip
verified: "2027-01-01 against scaffold (hyper_scope slice create)"
created: "2027-01-01"
intent: "Pin and build the separate RDKit check environment outside the repository, record the licence of every package and bundled native library in it under the lead's stop rule, and confirm from RDKit source the behaviour facts rdkit_connectivity must emulate; nothing under src/ changes."
depends_on: []
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: eta_chemkit
parent: null
hacf_touches: [tools/rdkit_check/requirements.txt, "missions/release-0.3.1/slices/01-rdkit-check-env/proof/*"]
hacf_oracle: [[uv, pip, install, "--dry-run", "--require-hashes", "-r", tools/rdkit_check/requirements.txt, "--python-platform", x86_64-manylinux_2_28, "--python-version", "3.12"]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: RDKit check environment, licence record and source facts

## Intent

Pin and build the separate RDKit check environment outside the repository through the host lane. Record the licence of every package and bundled native library in it, under the lead's stop rule. Confirm from RDKit source, at tag `Release_2026_09_2`, the behaviour facts that `rdkit_connectivity` must emulate. Nothing under `src/` changes (mission R1, R8).

## Covers

none: a spike that gates slices 04-05; it delivers no user story on its own.

## 1. The Confidence Mandate

**Score: 9/10.** The steps are reads and one environment build, and each has a fixed stop rule. The point short of 10: the licence set of about 100 bundled native libraries is unknown until it is read. The stop rule decides what happens, so no decision is left open here.

## Mini-requirements

1. **Requirements file.** `tools/rdkit_check/requirements.txt` holds exact pins for `rdkit==2026.9.2`, `pillow==13.0.0` and `numpy==<the version uv.lock holds>`, produced with hashes by `uv pip compile --generate-hashes` (through the lane), for CPython 3.12 on Linux x86-64. A header comment says what the file is for, that the environment is never the project env, and that the licence gate must never run inside it (mission R1). It holds no home path.
2. **Environment.** Build a venv in the scratch area, outside every repository, and install the file with `--require-hashes` through the host heavy-job lane (`hacf-host.py job run`). Record the job names and exit codes. Never install into the project `.venv`.
3. **Licence record** (`proof/licence-record.md` in this slice), licences only, code never:
   - every installed distribution: name, version, `License-Expression` / `License` / license classifiers, and how read (dist-info METADATA, plain read);
   - every file in `rdkit.libs/` and `pillow.libs/`: the upstream project it comes from (from its file name and the wheel's build metadata, or RDKit's `External/` directory names at the tag), its licence, and where that licence was read (the upstream project's licence file, or the licence file in RDKit's source tree at the tag; a web-fetch helper may read licence files only);
   - for a dual licence, the option taken.

   **Stop rule (lead):** a copyleft-only licence (GPL, LGPL, AGPL, MPL, EUPL with no permissive option) or one that cannot be identified stops here. Write the record, mark the slice `blocked` with those entries as the reason, and hand back to the lead with a lettered TJ question. A permissive licence not on the project list is recorded as allowed under TJ's Q-1 answer (mission §2).
4. **RDKit facts** (`proof/rdkit-facts.md`), read at `Release_2026_09_2` from `Code/GraphMol/DetermineBonds/DetermineBonds.{h,cpp}`, `Code/GraphMol/FileParsers/ProximityBonds.{h,cpp}` and `Code/GraphMol/atomic_data.cpp` (the licence is confirmed BSD-3-Clause; re-read `license.txt` first and record it). Each fact is stated in the builder's own words with a file and line locator, quoting at most one short line. Nothing is copied into a tracked source file:
   - (a) confirm or correct every bullet of the mission's §1 "RDKit behaviour facts";
   - (b) the spatial-hash key function (cell coordinates to bucket), the order of the 27 probed keys, the bucket insertion order, and how a second visit to the same atom through a colliding key is handled (duplicate bond or skip);
   - (c) `IsBonded`'s exact arithmetic: operand types, widening points, the order of the per-axis and total checks, and how the limit `(r_i + r_j + 0.45)^2` is formed;
   - (d) the H pass: the distance computation and its precision in step B, the adjacency iteration used by steps A and B, and whether removing a bond reorders the remaining adjacency entries of either atom;
   - (e) what `perceive_bonds` at eta-rxncat `bec7fa5` does around `DetermineConnectivity` (mol construction, conformer, anything after the call), read by `git -C $ETA_RXNCAT_REPO show bec7fa5:src/eta_rxncat/mapping/report.py`.

   A fact that contradicts the mission's §1 or R8 is a stop: report it to the lead before slice 04 is started.
5. **Smoke run.** In the check environment, through the lane, run a one-line script that builds water from an XYZ block, calls `rdDetermineBonds.DetermineConnectivity` and prints the bond list and `rdkit.__version__`. This shows the environment works. It is not a test of ChemKit.

## 3. Implementation Plan (Task List)

- [x] Write `tools/rdkit_check/requirements.txt` via `uv pip compile --generate-hashes` through the lane.
- [x] Build the scratch venv with `--require-hashes` through the lane; record jobs.
- [x] Write the licence record; apply the stop rule.
- [x] Read the RDKit sources (licence first) and eta-rxncat's `perceive_bonds`; write the facts record.
- [x] Smoke run; write the proof; hand back.

## 4. The Negative Space (Constraints)

- **DO NOT** change `pyproject.toml`, `uv.lock`, the project `.venv`, or anything under `src/` or `tests/`.
- **DO NOT** run the licence gate or the project's test suite inside the check environment.
- **DO NOT** read the code of any bundled native library or of Pillow; licences only.
- **DO NOT** copy RDKit code into a tracked file, or put a home path or hostname in one.
- **DO NOT** run anything in eta-rxncat or eta-tsopt; `git -C <repo> show|log|ls-files` only.
- **DO NOT** run anything outside the host heavy-job lane.

## Proof contract

- [ ] `tools/rdkit_check/requirements.txt` exists with exact, hashed pins and no home path; the install with `--require-hashes` exited 0 through the lane (job names recorded).
- [ ] The licence record lists every installed distribution and every file in `rdkit.libs/` and `pillow.libs/` with its licence and how it was read, and states the stop-rule outcome (no copyleft-only or unknown entry, or the blocked entries).
- [ ] The facts record confirms or corrects each §1 fact and answers 4(b)-(e) with locators.
- [ ] The smoke run printed water's two O-H bonds and `2026.9.2`.

## Source material

- `missions/release-0.3.1/SPEC.md` §1 (RDKit behaviour facts), §2 (TJ's Q-1 answer, lead ruling), §5.1 R1, R2, R8, §5.5.
- The `licence-first` project rule in `CLAUDE.md`.

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- None. It can run in parallel with slice 02 as far as the plan goes; the build loop still runs one slice at a time.
