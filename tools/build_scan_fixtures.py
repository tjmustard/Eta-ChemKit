"""Write the v0.3.0 scan fixtures as candidates for the person to promote (Q-1 "B").

Run from the project root::

    uv run python -I tools/build_scan_fixtures.py --out <dir> [--tsopt-repo <path>] [--tsopt-commit <sha>]

Builder part (always): ``<out>/builders/<name>.xyz`` for every name in
``tests/_geometry_builders.FIXTURES``, and ``<out>/MANIFEST.json``.

Eta-TSOpt part (only with ``--tsopt-repo`` or ``ETA_TSOPT_REPO``): the four allow-listed
structures of ``ALLOW_LIST``, read only through ``git show``, ``git rev-parse`` and ``git log``
at one pinned commit. Eta-TSOpt is the same author's MIT project (Eta-TSOpt, commit ``56a8b81``).
A candidate is dropped, with its reason recorded, when its path is off limits, its ``SOURCES.yml``
entry is not ``own``, anything mentions Transition1x, or it does not parse. Each kept structure is
written to ``<out>/tsopt/<name>.xyz`` with a ``<name>.provenance.json`` sidecar.

Exit status: 0 on success (the Eta-TSOpt part may be skipped), 2 on a usage or repository fault.
The tool only writes under ``--out``; the person promotes files to ``tests/fixtures/``.
"""

from __future__ import annotations

import argparse
import fnmatch
import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path

TSOPT_COMMIT = "56a8b81"
TSOPT_URL = "https://github.com/tjmustard/Eta-TSOpt"

# name -> (path in Eta-TSOpt, first frame only). Nothing else is ever read.
ALLOW_LIST: dict[str, tuple[str, bool]] = {
    "diels_alder_c6_ts": (
        "research/cores/v0.6.0/diels_alder_c6_4plus2_v1/ts.xyz",
        False,
    ),
    "pd_oa_arcl_scan_f0": (
        "research/cores/v0.7.0/measure-2r/pd_oa_arcl/scan.xyz",
        True,
    ),
    "sn2_cl_ch3cl_ts": ("research/priors/own/sn2_cl_ch3cl/ts.xyz", False),
    "pyscf_sn2_ts": ("tests/fixtures/pyscf_sn2/ts.xyz", False),
}

# fnmatch patterns (``*`` crosses ``/``, the cautious reading): any match drops the candidate.
OFF_LIMITS = (
    "*heldout*",
    "benchmarks/**",
    "*restricted/*",
    "src/eta_tsopt/library/data/**",
    "tests/data/eta_contract*",
)

_ROOT = Path(__file__).resolve().parent.parent
_TRANSITION1X = re.compile(r"transition1x", re.IGNORECASE)


class ToolError(Exception):
    """A usage or repository fault: reported on stderr, exit status 2."""


def is_off_limits(path: str) -> str | None:
    """The first off-limits pattern ``path`` matches, else ``None``."""
    for pattern in OFF_LIMITS:
        if fnmatch.fnmatchcase(path, pattern):
            return pattern
    return None


def _glob_regex(glob: str) -> re.Pattern[str]:
    out: list[str] = []
    i = 0
    while i < len(glob):
        if glob.startswith("**", i):
            out.append(".*")
            i += 2
        elif glob[i] == "*":
            out.append("[^/]*")
            i += 1
        elif glob[i] == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(glob[i]))
            i += 1
    return re.compile("".join(out) + r"\Z")


def parse_sources(text: str) -> list[dict[str, str]]:
    """Minimal reader of a ``hacf.sources/v1`` file: one dict per entry.

    Each dict holds the entry's top-level ``glob`` or ``path``, its ``verdict`` and its whole
    ``text`` (every line, continuation lines included). Only the top-level keys of an entry
    (two-space indentation after ``- ``) are read; nested keys are part of ``text`` only.
    """
    entries: list[list[str]] = []
    in_entries = False
    for line in text.splitlines():
        if line.startswith("entries:"):
            in_entries = True
        elif in_entries and line.startswith("- "):
            entries.append([line])
        elif (
            in_entries
            and entries
            and line.strip()
            and not line.lstrip().startswith("#")
        ):
            entries[-1].append(line)
    result: list[dict[str, str]] = []
    for lines in entries:
        entry = {"text": "\n".join(lines)}
        for index, line in enumerate(lines):
            if index == 0 or line.startswith("  ") and not line.startswith("   "):
                body = line[2:]
            else:
                continue
            key, sep, value = body.partition(":")
            if sep and key in {"glob", "path", "verdict"}:
                entry[key] = value.strip().strip("'\"")
        result.append(entry)
    return result


def sources_verdict(entries: list[dict[str, str]], path: str) -> tuple[str, str]:
    """``(verdict, entry text)`` for ``path``: ``own`` only when entries cover it and all say so."""
    covering = [
        e
        for e in entries
        if e.get("path") == path or ("glob" in e and _glob_regex(e["glob"]).match(path))
    ]
    if not covering:
        return "none", ""
    verdicts = {e.get("verdict", "unknown") for e in covering}
    verdict = "own" if verdicts == {"own"} else min(verdicts - {"own"})
    return verdict, "\n".join(e["text"] for e in covering)


def first_frame(text: str) -> tuple[list[str], list[tuple[float, float, float]], str]:
    """``(symbols, coords, comment)`` of the first XYZ frame; extra columns are ignored."""
    lines = text.splitlines()
    if len(lines) < 2:
        raise ValueError("fewer than two lines")
    try:
        n = int(lines[0].strip())
    except ValueError as exc:
        raise ValueError("first line is not an atom count") from exc
    if n < 1 or len(lines) < 2 + n:
        raise ValueError("fewer atom rows than the count line says")
    symbols: list[str] = []
    coords: list[tuple[float, float, float]] = []
    for row in lines[2 : 2 + n]:
        parts = row.split()
        if len(parts) < 4:
            raise ValueError(f"atom row has fewer than 4 columns: {row[:40]!r}")
        symbols.append(parts[0])
        coords.append((float(parts[1]), float(parts[2]), float(parts[3])))
    return symbols, coords, lines[1]


def _load_builders():
    spec_path = _ROOT / "tests" / "_geometry_builders.py"
    spec = importlib.util.spec_from_file_location("_geometry_builders", spec_path)
    if spec is None or spec.loader is None:
        raise ToolError("cannot load tests/_geometry_builders.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["_geometry_builders"] = module  # dataclasses look the module up by name
    spec.loader.exec_module(module)
    return module


def _git(repo: str, *args: str) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0")
    return subprocess.run(
        ["git", "-C", repo, *args],
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )


def _check_repo(repo: str, commit: str) -> str:
    """The full commit id, or a ``ToolError`` naming the fault."""
    if not Path(repo).is_dir():
        raise ToolError("--tsopt-repo is not a directory")
    if _git(repo, "rev-parse", "--git-dir").returncode != 0:
        raise ToolError("--tsopt-repo is not a git repository")
    found = _git(repo, "rev-parse", "--verify", "--quiet", f"{commit}^{{commit}}")
    if found.returncode != 0:
        raise ToolError(f"--tsopt-repo has no commit {commit}")
    return found.stdout.strip()


def _tsopt_candidate(
    repo: str, commit: str, sources: list[dict[str, str]], path: str
) -> tuple[object | None, dict[str, object] | None, str | None]:
    """``(asset, sidecar, None)`` when kept, ``(None, None, reason)`` when dropped."""
    from eta_chemkit.core.asset import ChemicalAsset

    pattern = is_off_limits(path)
    if pattern is not None:
        return None, None, f"off-limits path (matches {pattern})"
    verdict, entry_text = sources_verdict(sources, path)
    if verdict != "own":
        return None, None, f"SOURCES.yml verdict is {verdict}, not own"
    if _TRANSITION1X.search(entry_text):
        return None, None, "SOURCES.yml entry mentions Transition1x"
    message = _git(repo, "log", "--format=%B", "-1", commit, "--", path)
    if message.returncode == 0 and _TRANSITION1X.search(message.stdout):
        return None, None, "commit message mentions Transition1x"
    shown = _git(repo, "show", f"{commit}:{path}")
    if shown.returncode != 0:
        return None, None, "path not present at the commit"
    blob = _git(repo, "rev-parse", f"{commit}:{path}").stdout.strip()
    try:
        symbols, coords, comment = first_frame(shown.stdout)
        charge = re.search(r"\bcharge=(-?\d+)", comment)
        mult = re.search(r"\bmultiplicity=(\d+)", comment)
        asset = ChemicalAsset.from_symbols(
            symbols,
            coords,
            charge=int(charge.group(1)) if charge else 0,
            multiplicity=int(mult.group(1)) if mult else 1,
        )
    except Exception as exc:  # noqa: BLE001 - any parse or validation fault drops the candidate
        return None, None, f"does not parse ({type(exc).__name__})"
    sidecar: dict[str, object] = {
        "repository": TSOPT_URL,
        "path": path,
        "commit": commit,
        "blob": blob,
        "tsopt_sources_verdict": verdict,
        "licence": "MIT",
        "frame": 0,
        # No sibling record is read (the allow-list is the only read), so no bond is named.
        "protected_bonds": None,
    }
    return asset, sidecar, None


def _write_json(path: Path, data: object) -> None:
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="build_scan_fixtures.py", description=__doc__)
    parser.add_argument("--out", required=True, help="output directory (created)")
    parser.add_argument("--tsopt-repo", default=os.environ.get("ETA_TSOPT_REPO"))
    parser.add_argument("--tsopt-commit", default=TSOPT_COMMIT)
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else 2

    from eta_chemkit.core.io_xyz import write_xyz

    try:
        repo = args.tsopt_repo or None
        commit = _check_repo(repo, args.tsopt_commit) if repo else args.tsopt_commit
        builders = _load_builders()
        out = Path(args.out)
        (out / "builders").mkdir(parents=True, exist_ok=True)
        names = sorted(builders.FIXTURES)
        for name in names:
            write_xyz(builders.FIXTURES[name]().asset, out / "builders" / f"{name}.xyz")
        print(f"builders: wrote {len(names)} files")

        kept: list[str] = []
        dropped: dict[str, str] = {}
        if repo is None:
            print("tsopt: skipped (no --tsopt-repo or ETA_TSOPT_REPO)")
        else:
            shown = _git(repo, "show", f"{commit}:SOURCES.yml")
            sources = parse_sources(shown.stdout) if shown.returncode == 0 else []
            (out / "tsopt").mkdir(parents=True, exist_ok=True)
            for name in sorted(ALLOW_LIST):
                path, _first_only = ALLOW_LIST[
                    name
                ]  # every read takes the first frame only
                asset, sidecar, reason = _tsopt_candidate(repo, commit, sources, path)
                if reason is not None:
                    dropped[name] = reason
                    print(f"tsopt: dropped {name}: {reason}")
                    continue
                write_xyz(asset, out / "tsopt" / f"{name}.xyz")  # type: ignore[arg-type]
                _write_json(out / "tsopt" / f"{name}.provenance.json", sidecar)
                kept.append(name)
                print(f"tsopt: kept {name}")
            print(f"tsopt: {len(kept)} kept, {len(dropped)} dropped")
        _write_json(
            out / "MANIFEST.json",
            {"builders": names, "tsopt": kept, "dropped": dropped},
        )
    except ToolError as exc:
        print(f"build_scan_fixtures: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
