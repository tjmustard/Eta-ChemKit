Context: TJ allowed ruff dev-only (ruling A) although its wheel bundles 23 crates outside the safe list; the draft's gate spec said 'mirrors build-time' and 'runtime environment' without defining either, and read the crates from one platform wheel (RT-12).

Decision (mission R12): a dev-only table entry names version, licence and the 23 bundled crates; the gate passes it only when locked at that version, reachable only from dependency-groups, absent from dependencies, extras, `uv export --frozen --no-dev --all-extras` (the runtime environment, defined) and any wheel, and when its installed SBOM equals the entry. Every Linux and macOS ruff wheel's SBOM is read at pin time; a difference stops for TJ.

Trade-off: a ruff upgrade needs the crate list re-read and the entry changed together, by design.
