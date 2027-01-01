"""Strict XYZ reading and deterministic XYZ writing for ``ChemicalAsset``.

The format is fixed exactly by the mission (section 5.5):

* count line: the atom count, an integer ``>= 1``;
* comment line: ``charge=<int> multiplicity=<int>``, then `` title=<text>`` when the asset's
  provenance has a ``title``;
* one row per atom: ``f"{symbol:<2} {x} {y} {z}"``.

**What XYZ drops.** Bonds, ``atom_map_ids`` and every provenance entry other than ``title``
are not representable and are not written. ``ChemicalAsset``'s JSON form
(``model_dump_json`` / ``model_validate_json``) is the lossless one.

Reading is strict: every fault is a ``ChemKitError`` whose message starts with
``line <N>: `` (1-based), and an atom-row fault also sets ``offending_atom_indices`` to the
0-based atom index within its frame. No bare ``ValueError`` or ``OSError`` escapes.
"""

from __future__ import annotations

import math
import os
import re
import secrets
from collections.abc import Sequence
from typing import Any

from eta_chemkit.core.asset import ChemicalAsset
from eta_chemkit.core.elements import normalise_symbol, symbol_to_z
from eta_chemkit.core.errors import ChemKitError, ErrorCode

__all__ = ["read_xyz", "read_xyz_trajectory", "write_xyz"]

_LINE_SPLIT = re.compile(r"\r\n|\r|\n")
_COUNT = re.compile(r"[0-9]+")
_INTEGER = re.compile(r"[+-]?[0-9]+")
# R17: the only accepted number grammar. ``1_0`` and ``1.0D+00`` do not match.
_NUMBER = re.compile(r"[+-]?(?:[0-9]+\.?[0-9]*|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")
_NON_FINITE = frozenset({"nan", "inf", "infinity"})
_COMMENT_TOKEN = re.compile(r"(?:^|\s)(charge|multiplicity)=(\S*)")
# The writer's comment form; the integers are re-checked for canonical spelling below.
_WRITER_COMMENT = re.compile(
    r"charge=(-?[0-9]+) multiplicity=(-?[0-9]+)(?: title=(.*))?", re.DOTALL
)
_TITLE_MARK = " title="


def _clip(text: str, width: int = 40) -> str:
    return repr(text if len(text) <= width else text[:width] + "...")


def _fail(
    code: ErrorCode,
    line: int,
    message: str,
    *,
    atom: int | None = None,
    expected: str | None = None,
) -> ChemKitError:
    return ChemKitError(
        error_code=code,
        message=f"line {line}: {message}",
        offending_atom_indices=() if atom is None else (atom,),
        expected_range=expected,
    )


def _parse_error(line: int, message: str, **kw: Any) -> ChemKitError:
    return _fail(ErrorCode.XYZ_PARSE_ERROR, line, message, **kw)


def _io_error(message: str) -> ChemKitError:
    return ChemKitError(error_code=ErrorCode.IO_ERROR, message=message)


# ---- input resolution (R9) --------------------------------------------------------------


def _line_of_offset(data: bytes, offset: int) -> int:
    return len(_LINE_SPLIT.findall(data[:offset].decode("utf-8", errors="replace"))) + 1


def _resolve(source: Any) -> str:
    """The XYZ text for ``source``: a ``str`` holding ``\\n`` or ``\\r`` is text, else a path."""
    if isinstance(source, str) and ("\n" in source or "\r" in source):
        return source
    if not isinstance(source, str | os.PathLike):
        raise _io_error(f"expected XYZ text or a path, got {type(source).__name__}")
    try:
        with open(source, "rb") as handle:
            data = handle.read()
    except (
        OSError,
        ValueError,
        TypeError,
    ) as exc:  # ValueError: an embedded NUL in the path
        raise _io_error(f"cannot read {_clip(str(source), 80)}: {exc}") from exc
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise _parse_error(
            _line_of_offset(data, exc.start),
            f"invalid UTF-8 at byte offset {exc.start}",
            expected="UTF-8 text",
        ) from exc


def _split_lines(text: str) -> list[str]:
    """Lines with trailing whitespace removed, a first-line BOM dropped, trailing blanks cut."""
    text = text.removeprefix("\ufeff")
    lines = [line.rstrip() for line in _LINE_SPLIT.split(text)]
    while lines and not lines[-1]:
        lines.pop()
    return lines


# ---- parsing ----------------------------------------------------------------------------


def _parse_int_token(text: str, line: int, what: str) -> int:
    if not _INTEGER.fullmatch(text):
        raise _parse_error(line, f"{what} must be an integer, got {_clip(text)}")
    try:
        return int(text)
    except ValueError as exc:  # beyond Python's integer-string conversion limit
        raise _parse_error(line, f"{what} is too large: {_clip(text)}") from exc


def _parse_comment(comment: str, line: int) -> tuple[int, int, dict[str, str]]:
    """``(charge, multiplicity, provenance)`` from a comment line (R5, R6)."""
    cut = 0 if comment.startswith("title=") else comment.find(_TITLE_MARK)
    before = comment if cut < 0 else comment[:cut]
    found: dict[str, int] = {}
    for match in _COMMENT_TOKEN.finditer(before):
        key, raw = match.group(1), match.group(2)
        if key in found:
            raise _parse_error(line, f"duplicate {key}= in the comment")
        found[key] = _parse_int_token(raw, line, f"{key}=")
    provenance: dict[str, str] = {}
    writer = _WRITER_COMMENT.fullmatch(comment)
    if (
        writer is not None
        and str(int(writer.group(1))) == writer.group(1)
        and str(int(writer.group(2))) == writer.group(2)
    ):
        if writer.group(3) is not None:
            provenance["title"] = writer.group(3)
    else:
        provenance["xyz_comment"] = comment
    if "charge" not in found:
        provenance["xyz_charge_source"] = "default"
    if "multiplicity" not in found:
        provenance["xyz_multiplicity_source"] = "default"
    return found.get("charge", 0), found.get("multiplicity", 1), provenance


def _parse_number(text: str, line: int, atom: int) -> float:
    # at most one sign: `--inf` is not a number word, so it is a parse error (R17)
    unsigned = text[1:] if text[:1] in "+-" and text else text
    if unsigned.lower() in _NON_FINITE:
        raise _fail(
            ErrorCode.NON_FINITE_COORDINATE,
            line,
            f"non-finite coordinate {_clip(text)}",
            atom=atom,
        )
    if not _NUMBER.fullmatch(text):
        raise _parse_error(line, f"not a number: {_clip(text)}", atom=atom)
    value = float(text)
    if not math.isfinite(value):  # a numeral that overflows a double
        raise _fail(
            ErrorCode.NON_FINITE_COORDINATE,
            line,
            f"coordinate overflows a double: {_clip(text)}",
            atom=atom,
        )
    return value


def _parse_atom(
    row: str, line: int, atom: int
) -> tuple[str, tuple[float, float, float]]:
    fields = row.split()
    if len(fields) != 4:
        raise _parse_error(
            line,
            f"an atom row needs exactly 4 fields (symbol x y z), got {len(fields)}",
            atom=atom,
            expected="symbol x y z",
        )
    try:
        symbol = normalise_symbol(fields[0])
    except (
        ChemKitError,
        ValueError,
    ) as exc:  # ValueError: a digit run past the int limit
        raise _parse_error(
            line, f"unknown element {_clip(fields[0])}", atom=atom
        ) from exc
    x, y, z = (_parse_number(f, line, atom) for f in fields[1:])
    return symbol, (x, y, z)


def _parse_frame(lines: Sequence[str], start: int) -> tuple[ChemicalAsset, int]:
    """Parse the frame whose count line is ``lines[start]``; return it and the next index."""
    count_text = lines[start].strip()
    if not _COUNT.fullmatch(count_text):
        raise _parse_error(
            start + 1,
            f"expected an atom count, got {_clip(count_text)} "
            "(more atom rows than the count says, or a malformed count)",
            expected="an integer >= 1",
        )
    try:
        count = int(count_text)
    except ValueError:  # beyond Python's integer-string conversion limit
        count = len(lines) + 1
    if count == 0:
        raise _parse_error(
            start + 1, "the atom count must be at least 1", expected=">= 1"
        )
    # R12: check the count against the lines that remain before building anything.
    available = len(lines) - start - 2  # lines after the comment line
    if start + 1 >= len(lines):
        raise _parse_error(start + 2, "missing comment line after the atom count")
    if count > available:
        raise _parse_error(
            start + 1,
            f"the atom count is {_clip(count_text)} but only {available} atom row(s) remain",
        )
    charge, multiplicity, provenance = _parse_comment(lines[start + 1], start + 2)
    symbols: list[str] = []
    coords: list[tuple[float, float, float]] = []
    for k in range(count):
        symbol, xyz = _parse_atom(lines[start + 2 + k], start + 3 + k, k)
        symbols.append(symbol)
        coords.append(xyz)
    try:
        asset = ChemicalAsset(
            symbols=symbols,
            atomic_numbers=[symbol_to_z(s) for s in symbols],
            coords=coords,
            charge=charge,
            multiplicity=multiplicity,
            provenance=provenance,
        )
    except (
        ChemKitError
    ) as exc:  # a physically invalid charge or multiplicity, line 2 of the frame
        payload = exc.payload.model_copy(
            update={"message": f"line {start + 2}: {exc.payload.message}"}
        )
        raise ChemKitError(payload) from exc
    return asset, start + 2 + count


def _next_nonblank(lines: Sequence[str], index: int) -> int:
    while index < len(lines) and not lines[index].strip():
        index += 1
    return index


def _frames(source: Any, *, single: bool) -> list[ChemicalAsset]:
    lines = _split_lines(_resolve(source))
    frames: list[ChemicalAsset] = []
    index = _next_nonblank(lines, 0)
    while index < len(lines):
        frame, index = _parse_frame(lines, index)
        frames.append(frame)
        index = _next_nonblank(lines, index)
        if single and index < len(lines):
            raise _parse_error(
                index + 1,
                "more than one frame, or more atom rows than the count says; "
                "use read_xyz_trajectory for several frames",
            )
    if not frames:
        raise _parse_error(1, "no XYZ frame found (empty input)")
    return frames


def read_xyz(path_or_str: str | os.PathLike[str]) -> ChemicalAsset:
    """Read one XYZ frame from text (a ``str`` holding ``\\n`` or ``\\r``) or from a path.

    Symbols may be in any case or an integer ``Z``; ``\\n``, ``\\r\\n`` and ``\\r`` endings,
    trailing whitespace, trailing blank lines and a first-line BOM are accepted. A comment
    without ``charge=`` or ``multiplicity=`` gives 0 and 1 and sets
    ``provenance["xyz_charge_source"]`` / ``["xyz_multiplicity_source"]`` to ``"default"``.
    A comment in the writer's exact form restores ``provenance["title"]`` and keeps nothing
    else; any other comment is kept in ``provenance["xyz_comment"]``. Two or more frames raise
    ``XYZ_PARSE_ERROR``. XYZ carries no bonds or ``atom_map_ids``; JSON is the lossless form.
    """
    return _frames(path_or_str, single=True)[0]


def read_xyz_trajectory(path_or_str: str | os.PathLike[str]) -> list[ChemicalAsset]:
    """Read every frame of a multi-frame XYZ text or file; frames may differ in atom count.

    Blank lines where a count line is expected are skipped. Same grammar and faults as
    ``read_xyz``; the whole trajectory is held in memory.
    """
    return _frames(path_or_str, single=False)


# ---- writing ----------------------------------------------------------------------------


def _write_error(message: str) -> ChemKitError:
    return ChemKitError(error_code=ErrorCode.XYZ_WRITE_ERROR, message=message)


def _format(value: float, decimals: int) -> str:
    text = f"{value:.{decimals}f}"
    # R4: drop a minus sign left on a value that formatted to zero (-0.0, -1e-12, -4e-11).
    if text.startswith("-") and not text.strip("-0."):
        return text[1:]
    return text


def write_xyz(
    asset: ChemicalAsset,
    path: str | os.PathLike[str] | None = None,
    *,
    decimals: int = 10,
) -> str:
    """Write ``asset`` as XYZ text, deterministically; with ``path`` also write the file.

    Output depends only on the asset and ``decimals``: ``\\n`` endings, a trailing newline,
    no locale or platform input, and no negative zero. It always reads back with the same
    symbols, charge, multiplicity and ``title``, and coordinates within ``0.5 * 10**-decimals``.
    Byte-identical write -> read -> write holds while ``|coordinate|`` stays below about
    ``2**18`` angstrom at the default ``decimals`` (beyond it a double is coarser than the grid).
    XYZ drops bonds, ``atom_map_ids`` and every provenance entry other than ``title``; use
    ``asset.model_dump_json()`` for a lossless copy. A ``title`` with a non-printable character
    or leading or trailing whitespace, a non-``int`` ``decimals`` outside ``0..17``, or a
    non-asset raises ``XYZ_WRITE_ERROR``. The file is written as UTF-8 through a temporary file
    in the same directory and ``os.replace``; the text is returned either way.
    """
    if not isinstance(asset, ChemicalAsset):
        raise _write_error(f"expected a ChemicalAsset, got {type(asset).__name__}")
    if (
        isinstance(decimals, bool)
        or not isinstance(decimals, int)
        or not 0 <= decimals <= 17
    ):
        raise _write_error(f"decimals must be an int in 0..17, got {decimals!r}")
    comment = f"charge={asset.charge} multiplicity={asset.multiplicity}"
    if "title" in asset.provenance:
        title = asset.provenance["title"]
        if not title.isprintable() or title != title.strip():
            raise _write_error(
                f"title cannot be written to XYZ (non-printable character or surrounding "
                f"whitespace): {_clip(title)}"
            )
        comment += f"{_TITLE_MARK}{title}"
    rows = [
        f"{symbol:<2} " + " ".join(_format(v, decimals) for v in xyz)
        for symbol, xyz in zip(asset.symbols, asset.coords, strict=True)
    ]
    text = "\n".join([str(asset.n_atoms), comment, *rows]) + "\n"
    if path is not None:
        _write_atomic(path, text)
    return text


def _write_atomic(path: str | os.PathLike[str], text: str) -> None:
    temp: str | None = None
    try:
        target = os.path.abspath(os.fspath(path))
        folder, name = os.path.split(target)
        temp = os.path.join(folder, f".{name}.{secrets.token_hex(8)}.tmp")
        # 0o666 lets the process umask decide the mode, as open() would.
        fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o666)
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
        os.replace(temp, target)
        temp = None
    except (
        OSError,
        ValueError,
        TypeError,
    ) as exc:  # ValueError: an embedded NUL in the path
        raise _io_error(f"cannot write {_clip(str(path), 80)}: {exc}") from exc
    finally:
        if temp is not None:
            try:
                os.unlink(temp)
            except (OSError, ValueError):
                pass
