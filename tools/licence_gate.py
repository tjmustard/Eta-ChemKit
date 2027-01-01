"""Exact licence gate over the locked and installed environment of Eta-ChemKit.

Adapted from Eta-RxnCat, ``tools/licence_gate.py`` at commit 5dd8b20 (MIT, Copyright (c) 2026
Thomas J. L. Mustard Ph.D.), https://github.com/tjmustard/Eta-RxnCat. The SPDX parser, the
verdict order and the report layout carry over; the lock reader, the lock-only table, the
per-package admissions and the build-time table are new here.

Run with the interpreter of the environment to audit, from the project root::

    uv run python -I tools/licence_gate.py [--wheel dist/<wheel>]

Each installed distribution (except the project itself and ``pip``) gets one verdict from the
first licence source present:

1. ``License-Expression``: parsed as SPDX. ``AND`` needs every term allowed, ``OR`` needs one,
   and ``WITH`` needs an allowed exception. A parse error fails.
2. ``License ::`` classifiers, each mapped exactly; several classifiers are alternatives.
3. The ``License`` field, matched exactly against the configured ``names``, the allowed ids, or a
   single-line SPDX expression of allowed ids.

Anything else (empty, ``UNKNOWN``, multi-line or full-text fields) is unrecognised and fails.
There is no substring matching. Further rules:

* A distribution named in ``deny`` (``ase``) fails under any licence.
* The allow-list is global; an ``[[admit]]`` entry widens it for one named package only.
* Every package in ``uv.lock`` must be installed or listed in the ``lock-only`` table, pinned to
  the locked version, with a licence expression that passes. A stale ``lock-only`` entry (not in
  the lock, or at another version) fails.
* The ``build-time`` table lists packages admitted for the build backend only. They must never
  appear in ``uv.lock``, the installed environment, the project's runtime requirements or a wheel
  given with ``--wheel``.

The configuration lives in ``pyproject.toml`` under ``[tool.eta-chemkit.licence-gate]``.
Exit status: 0 if everything passes, 1 otherwise, 2 on a usage or configuration error.
"""

import argparse
import importlib.metadata as md
import re
import sys
import tomllib
import zipfile
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from email.parser import Parser
from pathlib import Path
from typing import Any

PROJECT = "eta-chemkit"
ROOT = Path(__file__).resolve().parent.parent
SKIPPED = frozenset({PROJECT, "pip"})
_TOKEN = re.compile(r"\s*(\(|\)|[A-Za-z0-9.+:-]+)")
_REQ_NAME = re.compile(r"\s*([A-Za-z0-9][A-Za-z0-9._-]*)")


class SpdxError(ValueError):
    """An SPDX licence expression could not be parsed."""


class ConfigError(ValueError):
    """The ``[tool.eta-chemkit.licence-gate]`` table is missing or malformed."""


def normalise(name: str) -> str:
    """Return the PEP 503 normalised form of a distribution name."""
    return re.sub(r"[-_.]+", "-", name).lower()


def tokenize(expression: str) -> list[str]:
    """Split an SPDX expression into identifiers, operators and parentheses.

    Raises:
        SpdxError: If the expression contains a character outside the SPDX grammar.
    """
    tokens: list[str] = []
    pos = 0
    text = expression.rstrip()
    while pos < len(text):
        match = _TOKEN.match(text, pos)
        if match is None:
            raise SpdxError(
                f"unexpected character {text[pos]!r} at {pos} in {expression!r}"
            )
        tokens.append(match.group(1))
        pos = match.end()
    if not tokens:
        raise SpdxError("empty expression")
    return tokens


class _Parser:
    """Recursive-descent evaluator: ``or := and (OR and)*``, ``and := with (AND with)*``."""

    def __init__(
        self, tokens: list[str], allowed: frozenset[str], exceptions: frozenset[str]
    ):
        self.tokens = tokens
        self.pos = 0
        self.allowed = allowed
        self.exceptions = exceptions

    def peek(self) -> str | None:
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def take(self) -> str:
        token = self.peek()
        if token is None:
            raise SpdxError("unexpected end of expression")
        self.pos += 1
        return token

    def parse(self) -> bool:
        value = self.or_expr()
        if self.peek() is not None:
            raise SpdxError(f"unexpected token {self.peek()!r}")
        return value

    def or_expr(self) -> bool:
        value = self.and_expr()
        while self.peek() == "OR":
            self.take()
            right = self.and_expr()
            value = value or right
        return value

    def and_expr(self) -> bool:
        value = self.with_expr()
        while self.peek() == "AND":
            self.take()
            right = self.with_expr()
            value = value and right
        return value

    def with_expr(self) -> bool:
        token = self.take()
        if token == "(":
            value = self.or_expr()
            if self.take() != ")":
                raise SpdxError("missing ')'")
            return value
        if token in {"AND", "OR", "WITH", ")"}:
            raise SpdxError(f"expected a licence id, got {token!r}")
        value = token.removesuffix("+") in self.allowed
        if self.peek() == "WITH":
            self.take()
            exception = self.take()
            if exception in {"AND", "OR", "WITH", "(", ")"}:
                raise SpdxError(
                    f"expected an exception id after WITH, got {exception!r}"
                )
            value = value and exception in self.exceptions
        return value


def spdx_allowed(
    expression: str, allowed: frozenset[str], exceptions: frozenset[str]
) -> bool:
    """Return whether an SPDX expression is satisfied by the allowed ids and exceptions.

    Raises:
        SpdxError: If the expression does not parse.
    """
    return _Parser(tokenize(expression), allowed, exceptions).parse()


@dataclass(frozen=True)
class Admit:
    """Extra licence ids and exceptions admitted for one named package only."""

    package: str
    ids: frozenset[str]
    exceptions: frozenset[str]
    decision: str


@dataclass(frozen=True)
class LockOnly:
    """A locked package that is not installed here, with its licence read from index metadata."""

    package: str
    version: str
    licence: str
    read_from: str


@dataclass(frozen=True)
class BuildTime:
    """A package admitted for the build backend only; it must never reach the runtime."""

    package: str
    version: str
    licence: str
    pulled_in_by: str
    decision: str


@dataclass(frozen=True)
class Config:
    """The parsed ``[tool.eta-chemkit.licence-gate]`` table."""

    allowed: frozenset[str]
    exceptions: frozenset[str]
    deny: frozenset[str]
    classifiers: Mapping[str, str]
    names: Mapping[str, str]
    admits: tuple[Admit, ...]
    lock_only: tuple[LockOnly, ...]
    build_time: tuple[BuildTime, ...]


def _strings(
    table: Mapping[str, Any], key: str, default: list[str] | None = None
) -> list[str]:
    value = table.get(key, default)
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise ConfigError(f"'{key}' must be a list of strings")
    return list(value)


def _text(table: Mapping[str, Any], key: str) -> str:
    value = table.get(key)
    if not isinstance(value, str) or not value:
        raise ConfigError(f"'{key}' must be a non-empty string")
    return value


def _string_map(table: Mapping[str, Any], key: str) -> dict[str, str]:
    value = table.get(key, {})
    if not isinstance(value, dict) or not all(
        isinstance(k, str) and isinstance(v, str) for k, v in value.items()
    ):
        raise ConfigError(f"'{key}' must be a table of strings")
    return dict(value)


def _tables(table: Mapping[str, Any], key: str) -> list[dict[str, Any]]:
    value = table.get(key, [])
    if not isinstance(value, list) or not all(isinstance(e, dict) for e in value):
        raise ConfigError(f"'{key}' must be an array of tables")
    return value


def load_config(path: Path) -> Config:
    """Read the gate configuration from ``path`` (a ``pyproject.toml``).

    Raises:
        ConfigError: If the table is missing or malformed.
    """
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise ConfigError(f"cannot read {path}: {exc}") from exc
    table = data.get("tool", {}).get("eta-chemkit", {}).get("licence-gate")
    if not isinstance(table, dict):
        raise ConfigError(f"{path} has no [tool.eta-chemkit.licence-gate] table")
    return Config(
        allowed=frozenset(_strings(table, "allowed")),
        exceptions=frozenset(_strings(table, "allowed-exceptions", [])),
        deny=frozenset(normalise(n) for n in _strings(table, "deny", [])),
        classifiers=_string_map(table, "classifiers"),
        names={k.lower(): v for k, v in _string_map(table, "names").items()},
        admits=tuple(
            Admit(
                package=normalise(_text(e, "package")),
                ids=frozenset(_strings(e, "ids")),
                exceptions=frozenset(_strings(e, "exceptions", [])),
                decision=_text(e, "decision"),
            )
            for e in _tables(table, "admit")
        ),
        lock_only=tuple(
            LockOnly(
                package=normalise(_text(e, "package")),
                version=_text(e, "version"),
                licence=_text(e, "licence"),
                read_from=_text(e, "read-from"),
            )
            for e in _tables(table, "lock-only")
        ),
        build_time=tuple(
            BuildTime(
                package=normalise(_text(e, "package")),
                version=_text(e, "version"),
                licence=_text(e, "licence"),
                pulled_in_by=_text(e, "pulled-in-by"),
                decision=_text(e, "decision"),
            )
            for e in _tables(table, "build-time")
        ),
    )


@dataclass(frozen=True)
class Verdict:
    """The licence verdict of one distribution."""

    name: str
    version: str
    source: str
    licence: str
    allowed: bool


def _shown(text: str) -> str:
    """Return a one-line, bounded rendering of a licence string for the report."""
    flat = " ".join(text.split())
    return flat if len(flat) <= 60 else flat[:57] + "..."


def _scope(name: str, config: Config) -> tuple[frozenset[str], frozenset[str]]:
    """Return the allowed ids and exceptions that apply to the package ``name``."""
    allowed, exceptions = config.allowed, config.exceptions
    for admit in config.admits:
        if admit.package == normalise(name):
            allowed = allowed | admit.ids
            exceptions = exceptions | admit.exceptions
    return allowed, exceptions


def judge(name: str, version: str, metadata: Any, config: Config) -> Verdict:
    """Judge one distribution's metadata (an ``email.message.Message``-like object)."""
    if normalise(name) in config.deny:
        return Verdict(name, version, "deny", "denied package", False)
    allowed, exceptions = _scope(name, config)
    expression = (metadata.get("License-Expression") or "").strip()
    if expression:
        try:
            ok = spdx_allowed(expression, allowed, exceptions)
        except SpdxError as exc:
            return Verdict(
                name, version, "expression", f"{expression} (parse error: {exc})", False
            )
        return Verdict(name, version, "expression", expression, ok)
    classifiers = [
        c.split(" :: ")[-1]
        for c in (metadata.get_all("Classifier") or [])
        if c.startswith("License ::") and c.split(" :: ")[-1] != "OSI Approved"
    ]
    if classifiers:
        resolved = [config.classifiers.get(c, "") for c in classifiers]
        ok = any(r in allowed for r in resolved)
        return Verdict(name, version, "classifier", "; ".join(classifiers), ok)
    field = metadata.get("License") or ""
    stripped = field.strip()
    shown = _shown(field) if stripped else "UNKNOWN"
    if not stripped or "\n" in stripped:  # empty, or a full licence text: unrecognised
        return Verdict(name, version, "license-field", shown, False)
    mapped = config.names.get(stripped.lower())
    if mapped is not None:  # an exact known short name
        return Verdict(name, version, "license-field", shown, mapped in allowed)
    try:  # an allowed id, or a single-line SPDX expression of allowed ids
        ok = spdx_allowed(stripped, allowed, exceptions)
    except SpdxError:
        return Verdict(name, version, "license-field", shown, False)
    return Verdict(name, version, "license-field", shown, ok)


def _location(dist: md.Distribution) -> str:
    """Return the metadata folder of ``dist`` (``PathDistribution`` keeps it as ``_path``)."""
    return str(getattr(dist, "_path", "<unknown location>"))


def installed(
    path: Sequence[str] | None,
) -> tuple[list[tuple[str, str, Any]], list[str]]:
    """Return ``(name, version, metadata)`` of each distribution, and the structural ``FAIL`` lines.

    A metadata folder without a ``Name`` fails as ``unnamed distribution at <path>``. Two folders
    whose normalised names are equal fail as ``ambiguous: <name> (<versions>)`` and neither is
    judged, since which one Python imports depends on ``sys.path`` order. The same folder reached
    twice through a repeated path entry is one distribution.
    """
    dists: Iterable[md.Distribution] = (
        md.distributions(path=list(path)) if path is not None else md.distributions()
    )
    groups: dict[str, list[tuple[str, str, Any]]] = {}
    places: set[str] = set()
    fails: list[str] = []
    for dist in dists:
        place = _location(dist)
        resolved = (
            str(Path(place).resolve()) if place != "<unknown location>" else place
        )
        if resolved in places and resolved != "<unknown location>":
            continue
        places.add(resolved)
        name = dist.metadata.get("Name")
        if not name:
            fails.append(f"FAIL unnamed distribution at {place}")
            continue
        if normalise(name) in SKIPPED:
            continue
        groups.setdefault(normalise(name), []).append(
            (name, dist.version, dist.metadata)
        )
    found: list[tuple[str, str, Any]] = []
    for key in sorted(groups):
        entries = groups[key]
        if len(entries) > 1:
            versions = ", ".join(sorted(str(version) for _, version, _ in entries))
            fails.append(f"FAIL ambiguous: {key} ({versions})")
        else:
            found.append(entries[0])
    return found, fails


def locked(lock_path: Path) -> list[tuple[str, str]]:
    """Return ``(name, version)`` of every package in ``uv.lock`` except the project itself.

    Raises:
        ConfigError: If the lock cannot be read.
    """
    try:
        data = tomllib.loads(lock_path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise ConfigError(f"cannot read {lock_path}: {exc}") from exc
    packages = data.get("package", [])
    if not isinstance(packages, list):
        raise ConfigError(f"{lock_path}: 'package' must be an array of tables")
    result: list[tuple[str, str]] = []
    for entry in packages:
        name, version = entry.get("name"), entry.get("version")
        if not isinstance(name, str):
            raise ConfigError(f"{lock_path}: a package entry lacks a name")
        if normalise(name) == PROJECT:  # a dynamic-version project entry has no version
            continue
        if not isinstance(version, str):
            raise ConfigError(f"{lock_path}: package {name} lacks a version")
        result.append((name, version))
    return result


def _requirement_names(lines: Iterable[str]) -> set[str]:
    names: set[str] = set()
    for line in lines:
        match = _REQ_NAME.match(line)
        if match:
            names.add(normalise(match.group(1)))
    return names


def _runtime_requirement_names(pyproject: Path, wheel: Path | None) -> set[str]:
    """Return the normalised names the project requires at run time, from pyproject and a wheel."""
    data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    project = data.get("project", {})
    lines = list(project.get("dependencies", []))
    for extra in project.get("optional-dependencies", {}).values():
        lines.extend(extra)
    for group in data.get("dependency-groups", {}).values():
        lines.extend(item for item in group if isinstance(item, str))
    names = _requirement_names(lines)
    if wheel is not None:
        with zipfile.ZipFile(wheel) as archive:
            for member in archive.namelist():
                if member.endswith(".dist-info/METADATA"):
                    message = Parser().parsestr(archive.read(member).decode("utf-8"))
                    names |= _requirement_names(message.get_all("Requires-Dist") or [])
    return names


def run(
    config: Config,
    path: Sequence[str] | None,
    lock_path: Path,
    pyproject: Path,
    wheel: Path | None = None,
) -> tuple[list[str], list[str]]:
    """Evaluate the environment; return the table rows and the ``FAIL`` lines."""
    rows: list[str] = []
    found, fails = installed(path)
    present = {normalise(name): version for name, version, _ in found}
    for name, version, metadata in found:
        verdict = judge(name, version, metadata, config)
        status = "pass" if verdict.allowed else "FAIL"
        rows.append(
            f"{name:28} {version:14} installed {verdict.source:13} {verdict.licence:50} {status}"
        )
        if not verdict.allowed:
            fails.append(f"FAIL {name}:{version} [{verdict.source}] {verdict.licence}")

    lock = locked(lock_path)
    lock_names = {normalise(n): v for n, v in lock}
    lock_only = {e.package: e for e in config.lock_only}
    for name, version in lock:
        key = normalise(name)
        if key in config.deny:
            fails.append(f"FAIL {name}:{version} [deny] denied package in uv.lock")
            continue
        if key in present:
            if present[key] != version:
                fails.append(
                    f"FAIL {name}: installed {present[key]} but uv.lock has {version}"
                )
            continue
        entry = lock_only.get(key)
        if entry is None:
            fails.append(
                f"FAIL {name}:{version} [lock] in uv.lock, not installed, not in lock-only"
            )
            continue
        if entry.version != version:
            fails.append(
                f"FAIL {name}:{version} [lock-only] pinned to {entry.version}: stale"
            )
            continue
        allowed, exceptions = _scope(name, config)
        try:
            ok = spdx_allowed(entry.licence, allowed, exceptions)
        except SpdxError as exc:
            ok = False
            print(f"note: {name}: {exc}", file=sys.stderr)
        rows.append(
            f"{name:28} {version:14} lock-only {entry.read_from:13} {entry.licence:50} {'pass' if ok else 'FAIL'}"
        )
        if not ok:
            fails.append(f"FAIL {name}:{version} [lock-only] {entry.licence}")
    for key, entry in sorted(lock_only.items()):
        if key not in lock_names:
            fails.append(
                f"FAIL {entry.package}:{entry.version} [lock-only] stale: not in uv.lock"
            )

    runtime = _runtime_requirement_names(pyproject, wheel)
    for entry in config.build_time:
        where = []
        if entry.package in lock_names:
            where.append("uv.lock")
        if entry.package in present:
            where.append("installed environment")
        if entry.package in runtime:
            where.append("runtime requirements or wheel")
        if where:
            fails.append(
                f"FAIL {entry.package}:{entry.version} [build-time] {entry.licence} found in "
                + ", ".join(where)
            )
        else:
            rows.append(
                f"{entry.package:28} {entry.version:14} build-time {'absent':13} {entry.licence:50} pass"
            )
    return rows, fails


def main(argv: Sequence[str] | None = None) -> int:
    """Run the gate and return its exit status (0 pass, 1 fail, 2 usage or config error)."""
    parser = argparse.ArgumentParser(
        prog="licence_gate.py", description=__doc__.splitlines()[0]
    )
    parser.add_argument(
        "--wheel", type=Path, help="also check this wheel's runtime requirements"
    )
    parser.add_argument(
        "--config", type=Path, default=ROOT / "pyproject.toml", help=argparse.SUPPRESS
    )
    parser.add_argument(
        "--lock", type=Path, default=ROOT / "uv.lock", help=argparse.SUPPRESS
    )
    parser.add_argument(
        "--path", action="append", help="test hook: a directory of *.dist-info folders"
    )
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return exc.code if isinstance(exc.code, int) else 2
    try:
        config = load_config(args.config)
        rows, fails = run(config, args.path, args.lock, args.config, args.wheel)
    except (ConfigError, OSError, zipfile.BadZipFile, tomllib.TOMLDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(f"licence gate, python {sys.executable}")
    for row in rows:
        print(row)
    for line in fails:
        print(line)
    print(f"{len(rows)} packages, {len(fails)} failures")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
