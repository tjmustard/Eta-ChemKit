"""Standard-library I/O glue for ``eta-chem``: path checks, exclusive writes and output emission.

Nothing here imports numpy, pydantic or another ``eta_chemkit`` subpackage at module level. A fault
is a ``ChemKitError`` (``IO_ERROR``); the class is imported inside the function that raises it, so
the cost is paid only on a fault (mission release-0.7.0: R1 (a)-(b), R3, R16).
"""

from __future__ import annotations

import fnmatch
import os
import secrets
import stat
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

MAX_INPUT_BYTES = 64 * 1024 * 1024  # R3 (3): the input size ceiling, checked by stat


@dataclass(frozen=True)
class CommandResult:
    """What a command hands to ``main``: the model, the exit code (0 or 1), the text, the writes.

    ``writes`` are ``(label, callable)`` pairs, run by ``main`` only after the result exists (R1 (d));
    a callable raises ``ChemKitError`` or ``OSError`` when its write fails.
    """

    model: Any = None
    exit_code: int = 0
    text: str | None = None
    writes: tuple[tuple[str, Callable[[], None]], ...] = ()


def chemkit_error(code: str, message: str, suggested_fix: str | None = None) -> Exception:
    """Build a ``ChemKitError`` (core is imported here, only when a fault is being reported)."""
    from eta_chemkit.core import ChemKitError

    return ChemKitError(error_code=code, message=message, suggested_fix=suggested_fix)


def as_chemkit_error(exc: BaseException) -> Any | None:
    """``exc`` when it is a ``ChemKitError``, else ``None``; never imports core to find out."""
    core = sys.modules.get("eta_chemkit.core")
    if core is not None and isinstance(exc, core.ChemKitError):
        return exc
    return None


def clean(text: str) -> str:
    """Escape C0, DEL and C1 control characters as ``\\xNN`` so no terminal escape reaches a user."""
    return "".join(
        f"\\x{ord(ch):02x}" if ord(ch) < 0x20 or 0x7F <= ord(ch) <= 0x9F else ch for ch in text
    )


def _io_error(message: str) -> Exception:
    return chemkit_error("IO_ERROR", message)


def _reason(exc: OSError) -> str:
    return exc.strerror or type(exc).__name__


def shown(arg: str) -> str:
    """A path as given on the command line, safe to print: invalid UTF-8 bytes are escaped (R3 (2))."""
    return os.fsencode(arg).decode("utf-8", "backslashreplace")


def _checked(arg: str) -> str:
    """The path as shown, after proving its bytes are valid UTF-8 (R3 (2))."""
    try:
        os.fsencode(arg).decode("utf-8")
    except UnicodeError:
        raise _io_error(f"path is not valid UTF-8: {shown(arg)}") from None
    return arg


def check_input(arg: str) -> Path:
    """R3 (2)-(3): a readable regular file of at most 64 MiB, shown as given (R16)."""
    name = shown(_checked(arg))
    try:
        info = os.stat(arg)
    except FileNotFoundError:
        raise _io_error(f"input file not found: {name}") from None
    except OSError as exc:
        raise _io_error(f"cannot read input {name}: {_reason(exc)}") from None
    if not stat.S_ISREG(info.st_mode):
        raise _io_error(f"input is not a regular file: {name}")
    if info.st_size > MAX_INPUT_BYTES:
        raise _io_error(f"input is larger than {MAX_INPUT_BYTES // (1024 * 1024)} MiB: {name}")
    return Path(arg)


def _check_parent(arg: str) -> None:
    name = shown(arg)
    parent = os.path.dirname(arg) or "."
    if not os.path.isdir(parent):
        raise _io_error(f"the directory for {name} does not exist or is not a directory")
    if not os.access(parent, os.W_OK | os.X_OK):
        raise _io_error(f"the directory for {name} is not writable")


def _lstat(arg: str) -> os.stat_result | None:
    try:
        return os.lstat(arg)
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise _io_error(f"cannot inspect {shown(arg)}: {_reason(exc)}") from None


def check_outputs(
    *,
    out: str | None = None,
    out_dir: str | None = None,
    record: str | None = None,
    force: bool = False,
    frames: int | None = None,
) -> None:
    """R1 (a): refuse every unusable output target before anything is computed or written.

    ``frames`` is the scan's frame count (mission R8), which names ``frame_0000.xyz`` onward. The
    CLI never deletes a file, so a stale frame is refused rather than removed.
    """
    if out is not None:
        name = shown(_checked(out))
        _check_parent(out)
        info = _lstat(out)  # lstat: a dangling symlink counts as present
        if info is not None:
            if not force:
                raise _io_error(f"{name} exists; pass --force to replace it")
            if stat.S_ISDIR(info.st_mode):
                raise _io_error(f"{name} is a directory")
    if out_dir is not None:
        out_dir = out_dir.rstrip("/") or out_dir  # `D/` and `D//` name `D`; a lone `/` stays
        name = shown(_checked(out_dir))
        if _lstat(out_dir) is None:
            _check_parent(out_dir)
        else:
            if not os.path.isdir(out_dir):
                raise _io_error(f"{name} exists and is not a directory")
            if not os.access(out_dir, os.W_OK | os.X_OK):
                raise _io_error(f"{name} is not writable")
            own = {f"frame_{k:04d}.xyz" for k in range(frames or 0)} if force else set()
            try:
                present = os.listdir(out_dir)
            except OSError as exc:
                raise _io_error(f"cannot list {name}: {_reason(exc)}") from None
            stale = sorted(
                n for n in present if fnmatch.fnmatchcase(n, "frame_*.xyz") and n not in own
            )
            if stale:
                raise _io_error(
                    f"{name} already holds {stale[0]}"
                    + (f" and {len(stale) - 1} more frame file(s)" if len(stale) > 1 else "")
                    + "; the CLI never deletes files"
                )
    if record is not None:
        name = shown(_checked(record))
        if _lstat(record) is None:
            _check_parent(record)
        else:
            try:
                info = os.stat(record)
            except OSError as exc:
                raise _io_error(f"cannot use {name}: {_reason(exc)}") from None
            if not stat.S_ISREG(info.st_mode):
                raise _io_error(f"{name} exists and is not a regular file")
            if not os.access(record, os.W_OK):
                raise _io_error(f"{name} is not writable")


def write_new(path: str, text: str) -> None:
    """R1 (b): create ``path`` with ``text`` only if nothing is there; never replace anything.

    The text goes to a temp file created ``O_CREAT|O_EXCL`` beside the target, which is then
    hard-linked to the target (``link`` fails if the name exists, even as a dangling symlink) and
    unlinked in a ``finally``. A filesystem without hard links is an ``IO_ERROR``: there is no
    fallback to replacing.
    """
    name = shown(_checked(path))
    data = text.encode("utf-8")
    directory = os.path.dirname(path) or "."
    temp = os.path.join(directory, f".{os.path.basename(path)}.{secrets.token_hex(8)}.tmp")
    try:
        fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o666)
    except OSError as exc:
        raise _io_error(f"cannot write {name}: {_reason(exc)}") from None
    try:
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(data)
                handle.flush()
                os.fsync(handle.fileno())
            os.link(temp, path)
        except FileExistsError:
            raise _io_error(f"{name} exists") from None
        except OSError as exc:
            raise _io_error(f"cannot write {name}: {_reason(exc)}") from None
    finally:
        try:
            os.unlink(temp)
        except OSError:
            pass


def setup_streams() -> None:
    """Stderr never raises on a character its encoding lacks, and argparse's own output (help,
    usage) goes out as UTF-8 whatever the locale, like every other byte on stdout (R3 (6))."""
    try:
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    except (AttributeError, ValueError, OSError):
        pass
    try:
        sys.stderr.reconfigure(errors="backslashreplace")  # type: ignore[union-attr]
    except (AttributeError, ValueError, OSError):
        pass


def silence_stdout() -> None:
    """After a ``BrokenPipeError``: point stdout at ``os.devnull`` (the Python documentation's recipe)."""
    try:
        devnull = os.open(os.devnull, os.O_WRONLY)
        os.dup2(devnull, sys.stdout.fileno())
        os.close(devnull)
    except (OSError, ValueError):
        pass


def emit(model_or_text: Any) -> bool:
    """Write a string, or a model as one JSON line, to stdout as UTF-8 bytes (R3 (6)).

    Returns ``False`` when the reader closed the pipe (R3 (7)); the caller exits 141.
    """
    text = (
        model_or_text
        if isinstance(model_or_text, str)
        else model_or_text.model_dump_json() + "\n"
    )
    try:
        stream = sys.stdout.buffer
        stream.write(text.encode("utf-8"))
        stream.flush()
    except BrokenPipeError:
        silence_stdout()
        return False
    return True
