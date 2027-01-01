"""One function per ``eta-chem`` command. Each takes the parsed arguments and returns a
``CommandResult``; none prints, and a fault is a raised ``ChemKitError``.

Slice 06 implements ``validate``, ``diff`` and ``zmat convert``, slice 07 ``align`` and
``scan dihedral`` and slice 08 ``run``.

Output rules (mission release-0.7.0, R1): a command checks its input and every output target first
(``_io.check_input``, ``_io.check_outputs``), computes, and only then returns its writes for
``main`` to run; it never writes before the result exists and never replaces a file without
``--force``. The one thing ``run`` prints is a single stderr note (no output structure), which is
not a write.
"""

from __future__ import annotations

import math
import os
import sys
from pathlib import Path
from typing import Any

from eta_chemkit.cli import _io
from eta_chemkit.cli._io import CommandResult


def validate(args: Any) -> CommandResult:
    """US6: ``preflight`` on one structure; exit 0 when it passed, 1 when not."""
    path = _io.check_input(args.input)
    from eta_chemkit.core import read_xyz
    from eta_chemkit.validators import preflight

    report = preflight(read_xyz(path), args.profile, active_bonds=tuple(args.active_bond or ()))
    return CommandResult(model=report, exit_code=0 if report.passed else 1)


def diff(args: Any) -> CommandResult:
    """US7: ``diff_topology`` on two structures; exit 1 iff the chemistry changed."""
    before = _io.check_input(args.before)
    after = _io.check_input(args.after)
    from eta_chemkit.core import read_xyz
    from eta_chemkit.validators import diff_topology

    result = diff_topology(read_xyz(before), read_xyz(after))
    return CommandResult(model=result, exit_code=1 if result.tier == "CHEMICALLY_CHANGED" else 0)


MAX_SCAN_FRAMES = 1000  # R8: the most frames one scan may hold
_SAME = 1e-9  # R8: two targets closer than this (degrees) are the same


def _scan_refusal(message: str) -> Exception:
    return _io.chemkit_error("INVALID_SCAN_DEFINITION", message)


def _wrapped(degrees: float) -> float:
    """``degrees`` normalised into (-180, 180]."""
    value = (degrees + 180.0) % 360.0 - 180.0
    return value + 360.0 if value <= -180.0 else value


def scan_targets(start: float, end: float, step: float) -> list[float]:
    """R8: the scan's target dihedrals from ``--start``, ``--end`` and ``--step`` (pure stdlib).

    ``n = floor((end - start) / step + 1e-9) + 1`` targets ``start + k * step``. A closing endpoint
    equal to the first target modulo 360 is dropped (``-180 180 15`` gives 24, not 25); any other
    repeat, a non-finite value, a zero step, a step against the direction or more than 1,000 frames
    is ``INVALID_SCAN_DEFINITION``.
    """
    if not all(math.isfinite(v) for v in (start, end, step)):
        raise _scan_refusal("--start, --end and --step must be finite numbers")
    if step == 0.0:
        raise _scan_refusal("--step must not be zero")
    span = end - start
    if not math.isfinite(span):
        raise _scan_refusal("--start and --end are too far apart")
    if span != 0.0 and (span > 0.0) != (step > 0.0):
        raise _scan_refusal("--step points away from --end")
    ratio = span / step
    if not math.isfinite(ratio) or ratio > MAX_SCAN_FRAMES + 1:
        raise _scan_refusal(f"the scan needs more than {MAX_SCAN_FRAMES} frames")
    count = math.floor(ratio + _SAME) + 1
    targets = [start + k * step for k in range(count)]
    if count > 1 and abs(_wrapped(targets[-1]) - _wrapped(targets[0])) <= _SAME:
        targets.pop()
    if len(targets) > MAX_SCAN_FRAMES:
        raise _scan_refusal(f"the scan needs more than {MAX_SCAN_FRAMES} frames")
    ordered = sorted(_wrapped(t) for t in targets)
    gaps = [b - a for a, b in zip(ordered, ordered[1:])]
    if len(ordered) > 1:
        gaps.append(ordered[0] + 360.0 - ordered[-1])  # the wrap from the top back to the bottom
    if any(gap <= _SAME for gap in gaps):
        raise _scan_refusal("two targets are the same dihedral (the scan wraps past 360 degrees)")
    return targets


def _check_readback(path: str, text: str) -> None:
    """R1 (b): the file holds exactly ``text``, and parses to what ``text`` parses to."""
    from eta_chemkit.core import read_xyz

    written = Path(path).read_bytes()
    if written != text.encode("utf-8") or read_xyz(Path(path)) != read_xyz(text):
        raise _io.chemkit_error("IO_ERROR", f"{_io.shown(path)} does not read back as written")


def _xyz_writer(path: str, asset: Any, force: bool) -> Any:
    """A pending write of one XYZ file: exclusive without ``--force``, atomic replace with it."""

    def write() -> None:
        from eta_chemkit.core import write_xyz

        text = write_xyz(asset)
        if force:
            write_xyz(asset, path)  # temp file and os.replace: a symlink is replaced, not followed
        else:
            _io.write_new(path, text)
        _check_readback(path, text)

    return write


class _Directory:
    """``--out-dir`` that did not exist at the check: made once, and a frame is written into it only
    if this command made it (a directory that appeared since the check is refused, R1 (d))."""

    def __init__(self, path: str) -> None:
        self.path = path
        self.made = False

    def make(self) -> None:
        os.mkdir(self.path)  # exist_ok is False
        self.made = True

    def guard(self, write: Any) -> Any:
        def guarded() -> None:
            if not self.made:
                raise _io.chemkit_error("IO_ERROR", "the directory was not created by this command")
            write()

        return guarded


def align(args: Any) -> CommandResult:
    """US9: Kabsch-align ``MOBILE`` onto ``REFERENCE``; ``--out`` writes the moved structure."""
    mobile = _io.check_input(args.mobile)
    reference = _io.check_input(args.reference)
    _io.check_outputs(out=args.out, force=args.force)
    from eta_chemkit.cli.models import AlignOutput
    from eta_chemkit.core import read_xyz
    from eta_chemkit.geom import kabsch_align

    aligned, result = kabsch_align(read_xyz(mobile), read_xyz(reference))
    writes = ()
    if args.out is not None:
        writes = ((_io.shown(args.out), _xyz_writer(args.out, aligned, args.force)),)
    return CommandResult(model=AlignOutput(aligned=aligned, result=result), writes=writes)


def scan_dihedral(args: Any) -> CommandResult:
    """US10, R7, R8: one frame per target; ``--out-dir`` writes ``frame_0000.xyz`` onward."""
    path = _io.check_input(args.input)
    targets = scan_targets(args.start, args.end, args.step)
    out_dir = args.out_dir
    if out_dir is not None:
        out_dir = out_dir.rstrip("/") or out_dir
    _io.check_outputs(out_dir=out_dir, force=args.force, frames=len(targets))
    fresh = _Directory(out_dir) if out_dir is not None and not os.path.lexists(out_dir) else None
    from eta_chemkit.cli.models import ScanOutput
    from eta_chemkit.core import read_xyz
    from eta_chemkit.geom import scan_dihedral as scan

    frames = scan(read_xyz(path), tuple(args.atoms), targets, mode=args.mode)
    writes: list[tuple[str, Any]] = []
    if out_dir is not None:
        if fresh is not None:
            writes.append((_io.shown(out_dir), fresh.make))
        for k, frame in enumerate(frames):
            name = os.path.join(out_dir, f"frame_{k:04d}.xyz")
            write = _xyz_writer(name, frame.asset, args.force)
            writes.append((_io.shown(name), fresh.guard(write) if fresh else write))
    return CommandResult(model=ScanOutput(frames=tuple(frames)), writes=tuple(writes))


def _safe_location(loc: tuple[Any, ...]) -> str:
    """A pydantic error location with no input key in it: integers and the models' own field names
    stay, any other key becomes a fixed placeholder."""
    from eta_chemkit.cli.models import ZMatrixOutput
    from eta_chemkit.geom import ZMatrixRow

    known = set(ZMatrixOutput.model_fields) | set(ZMatrixRow.model_fields)
    parts = [
        str(part) if isinstance(part, int) or part in known else "<unknown field>" for part in loc
    ]
    return ".".join(parts) or "(document)"


def _read_zmatrix_output(path: Any) -> Any:
    """R3 (1): a ``ZMatrixOutput`` from a file, or ``INVALID_ZMATRIX`` that never quotes its bytes.

    A ``ChemKitError`` raised by the row model while parsing carries the input's keys, so it is
    replaced by a fixed message; its own code is dropped and the code is always INVALID_ZMATRIX.
    """
    from pydantic import ValidationError

    from eta_chemkit.cli.models import ZMatrixOutput
    from eta_chemkit.core import ChemKitError

    try:
        return ZMatrixOutput.model_validate_json(path.read_bytes().decode("utf-8"))
    except ValidationError as exc:
        first = exc.errors(include_url=False, include_context=False, include_input=False)[0]
        message = f"not a valid ZMatrixOutput: {_safe_location(first['loc'])}: {first['type']}"
        raise _io.chemkit_error("INVALID_ZMATRIX", message[:200]) from None
    except ChemKitError:
        raise _io.chemkit_error(
            "INVALID_ZMATRIX", "not a valid ZMatrixOutput: a row is not a valid Z-matrix row"
        ) from None
    except UnicodeDecodeError:
        raise _io.chemkit_error("INVALID_ZMATRIX", "not a valid ZMatrixOutput: not UTF-8") from None
    except OSError as exc:
        raise _io.chemkit_error(
            "IO_ERROR", f"cannot read input: {exc.strerror or 'error'}"
        ) from None


def zmat_convert(args: Any) -> CommandResult:
    """US8: XYZ to a ``ZMatrixOutput`` (default), or a ``ZMatrixOutput`` file back to XYZ."""
    path = _io.check_input(args.input)
    if args.to_xyz:
        from eta_chemkit.core import write_xyz
        from eta_chemkit.geom import zmatrix_to_xyz

        z = _read_zmatrix_output(path)
        asset = zmatrix_to_xyz(z.rows, z.charge, z.multiplicity)
        return CommandResult(model=asset, text=write_xyz(asset))
    from eta_chemkit.cli.models import ZMatrixOutput
    from eta_chemkit.core import read_xyz
    from eta_chemkit.geom import xyz_to_zmatrix

    asset = read_xyz(path)
    output = ZMatrixOutput(
        rows=tuple(xyz_to_zmatrix(asset)), charge=asset.charge, multiplicity=asset.multiplicity
    )
    return CommandResult(model=output)


DEFERRED_ENGINES = ("mace", "uma")  # R5: named in the parser, not yet runnable
DEFAULT_TASK = {"xtb": "opt", "pyscf": "energy"}


def _runner_options(args: Any) -> dict[str, Any]:
    """The keyword arguments of the runner: only the options given, so every default stays the
    runner's own (R17). ``--executable`` and ``--python`` pass through unchanged (ADR-0033)."""
    given = {
        "timeout_s": args.timeout,
        "threads": args.threads,
    }
    if args.engine == "xtb":
        given.update(executable=args.executable, gfn=args.gfn, opt_level=args.opt_level)
    else:
        given.update(python=args.python, method=args.method, basis=args.basis, xc=args.xc)
    options = {name: value for name, value in given.items() if value is not None}
    if args.no_preflight:
        options["preflight"] = None
    elif args.profile is not None:
        options["preflight"] = args.profile
    if args.active_bond:
        options["preflight_active_bonds"] = tuple(args.active_bond)
    return options


def _record_writer(record: Any, path: str) -> Any:
    def write() -> None:
        from eta_chemkit.logging.records import append_jsonl

        append_jsonl(record, path)

    return write


def run(args: Any) -> CommandResult:
    """US11: run ``xtb`` or ``pyscf`` on one structure; exit 0 iff the record is ``CONVERGED``.

    ``mace`` and ``uma`` are refused first (R5), before any read. The input and both output targets
    are checked before the runner is built (R1 (a)); ``--record`` and ``--out`` are written after the
    record exists (R1 (d)). There is never a fall back to another engine.
    """
    if args.engine in DEFERRED_ENGINES:
        raise _io.chemkit_error(
            "MISSING_OPTIONAL_BACKEND",
            f"the {args.engine} engine is not available from eta-chem run yet",
            "Use xtb or pyscf",
        )
    path = _io.check_input(args.input)
    _io.check_outputs(out=args.out, record=args.record, force=args.force)
    from eta_chemkit.core import read_xyz
    from eta_chemkit.runners import PyscfRunner, XtbRunner

    asset = read_xyz(path)
    runner_class = XtbRunner if args.engine == "xtb" else PyscfRunner
    runner = runner_class(**_runner_options(args))
    record = runner.run(asset, args.task or DEFAULT_TASK[args.engine])
    writes: list[tuple[str, Any]] = []
    if args.record is not None:
        writes.append((_io.shown(args.record), _record_writer(record, args.record)))
    if args.out is not None:
        if record.output_asset is None:
            print("no output structure in the record; nothing written to --out", file=sys.stderr)
        else:
            writes.append(
                (_io.shown(args.out), _xyz_writer(args.out, record.output_asset, args.force))
            )
    return CommandResult(
        model=record, exit_code=0 if record.status == "CONVERGED" else 1, writes=tuple(writes)
    )
