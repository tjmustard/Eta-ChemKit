"""One function per ``eta-chem`` command. Each takes the parsed arguments and returns a
``CommandResult``; none prints, and a fault is a raised ``ChemKitError``.

The commands are registered here and not yet implemented: slices 06 (``validate``, ``diff``,
``zmat convert``), 07 (``align``, ``scan dihedral``) and 08 (``run``) fill them in. A stub ends as
exit 70 in ``main``; only tests reach one.
"""

from __future__ import annotations

from typing import Any

from eta_chemkit.cli._io import CommandResult


def validate(args: Any) -> CommandResult:
    raise NotImplementedError("eta-chem validate is implemented in slice 06")


def diff(args: Any) -> CommandResult:
    raise NotImplementedError("eta-chem diff is implemented in slice 06")


def align(args: Any) -> CommandResult:
    raise NotImplementedError("eta-chem align is implemented in slice 07")


def scan_dihedral(args: Any) -> CommandResult:
    raise NotImplementedError("eta-chem scan dihedral is implemented in slice 07")


def zmat_convert(args: Any) -> CommandResult:
    raise NotImplementedError("eta-chem zmat convert is implemented in slice 06")


def run(args: Any) -> CommandResult:
    raise NotImplementedError("eta-chem run is implemented in slice 08")
