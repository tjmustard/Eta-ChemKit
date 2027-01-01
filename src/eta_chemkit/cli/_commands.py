"""One function per ``eta-chem`` command. Each takes the parsed arguments and returns a
``CommandResult``; none prints, and a fault is a raised ``ChemKitError``.

Slice 06 implements ``validate``, ``diff`` and ``zmat convert``; the rest are registered and not yet
implemented: slices 07 (``align``, ``scan dihedral``) and 08 (``run``) fill them in. A stub ends as
exit 70 in ``main``; only tests reach one.
"""

from __future__ import annotations

from typing import Any

from eta_chemkit.cli import _io
from eta_chemkit.cli._io import CommandResult


def validate(args: Any) -> CommandResult:
    """US6: ``preflight`` on one structure; exit 0 when it passed, 1 when not."""
    path = _io.check_input(args.input)
    from eta_chemkit.core import read_xyz
    from eta_chemkit.validators import preflight

    report = preflight(
        read_xyz(path), args.profile, active_bonds=tuple(args.active_bond or ())
    )
    return CommandResult(model=report, exit_code=0 if report.passed else 1)


def diff(args: Any) -> CommandResult:
    """US7: ``diff_topology`` on two structures; exit 1 iff the chemistry changed."""
    before = _io.check_input(args.before)
    after = _io.check_input(args.after)
    from eta_chemkit.core import read_xyz
    from eta_chemkit.validators import diff_topology

    result = diff_topology(read_xyz(before), read_xyz(after))
    return CommandResult(model=result, exit_code=1 if result.tier == "CHEMICALLY_CHANGED" else 0)


def align(args: Any) -> CommandResult:
    raise NotImplementedError("eta-chem align is implemented in slice 07")


def scan_dihedral(args: Any) -> CommandResult:
    raise NotImplementedError("eta-chem scan dihedral is implemented in slice 07")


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
        raise _io.chemkit_error("IO_ERROR", f"cannot read input: {exc.strerror or 'error'}") from None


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


def run(args: Any) -> CommandResult:
    raise NotImplementedError("eta-chem run is implemented in slice 08")
