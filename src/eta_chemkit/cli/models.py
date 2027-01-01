"""The three ``--json`` output models of ``eta-chem`` (mission release-0.7.0, section 5.3, R13).

Each is a ``FrozenModel`` built only from existing API models; no field is added to any of them.
``ZMatrixOutput`` is what ``zmat convert`` writes and what ``--to-xyz`` reads back.
"""

from __future__ import annotations

from eta_chemkit.core.asset import ChemicalAsset
from eta_chemkit.core.frozen import FrozenModel
from eta_chemkit.geom.alignment import AlignmentResult
from eta_chemkit.geom.ring_scan import ScanFrame
from eta_chemkit.geom.zmatrix import ZMatrixRow

__all__ = ["AlignOutput", "ScanOutput", "ZMatrixOutput"]


class AlignOutput(FrozenModel):
    """``eta-chem align --json``: the moved structure and the alignment result."""

    aligned: ChemicalAsset
    result: AlignmentResult


class ScanOutput(FrozenModel):
    """``eta-chem scan dihedral --json``: every frame of the scan."""

    frames: tuple[ScanFrame, ...]


class ZMatrixOutput(FrozenModel):
    """``eta-chem zmat convert --json``: the Z-matrix rows with the charge and multiplicity."""

    rows: tuple[ZMatrixRow, ...]
    charge: int
    multiplicity: int
