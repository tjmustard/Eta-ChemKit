"""Conserved-core overlay: align one asset onto another through chosen atom pairs."""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np

from eta_chemkit.core.asset import ChemicalAsset
from eta_chemkit.core.errors import ChemKitError, ErrorCode
from eta_chemkit.core.frozen import FrozenModel
from eta_chemkit.geom._checks import as_asset, check_indices, numeric_guard
from eta_chemkit.geom.alignment import MIN_PAIRS, AlignmentResult, kabsch_align

__all__ = ["MappingResult", "map_conserved_core"]


class MappingResult(FrozenModel):
    """A source asset aligned onto a target through a conserved core.

    ``deviations`` holds, per core pair in pair order, the Euclidean distance in angstrom between
    the aligned source atom and its target atom. ``core_rmsd`` equals ``alignment.rmsd`` and
    ``max(deviations)`` equals ``alignment.max_deviation``.
    """

    aligned: ChemicalAsset
    core_pairs: tuple[tuple[int, int], ...]
    deviations: tuple[float, ...]
    core_rmsd: float
    alignment: AlignmentResult


def map_conserved_core(
    source: ChemicalAsset,
    target: ChemicalAsset,
    core_indices_source: Sequence[int],
    core_indices_target: Sequence[int],
) -> MappingResult:
    """Align all of ``source`` onto ``target`` by the paired core atoms.

    ``core_indices_source[k]`` pairs with ``core_indices_target[k]``; paired atoms must have the
    same atomic number (``CORE_MISMATCH``, offending indices are the source atoms). Neither input
    is modified.
    """
    source = as_asset(source, name="source")
    target = as_asset(target, name="target")
    src = check_indices(
        core_indices_source, source.n_atoms, name="core_indices_source", allow_none=False
    )
    tgt = check_indices(
        core_indices_target, target.n_atoms, name="core_indices_target", allow_none=False
    )
    assert src is not None and tgt is not None
    if len(src) != len(tgt):
        raise ChemKitError(
            error_code=ErrorCode.LENGTH_MISMATCH,
            message=f"core lists differ in length: {len(src)} vs {len(tgt)}",
        )
    if len(src) < MIN_PAIRS:
        raise ChemKitError(
            error_code=ErrorCode.DEGENERATE_GEOMETRY,
            message=f"a core needs at least {MIN_PAIRS} pairs, got {len(src)}",
            measured_value=float(len(src)),
        )
    bad = [
        i
        for i, j in zip(src, tgt, strict=True)
        if source.atomic_numbers[i] != target.atomic_numbers[j]
    ]
    if bad:
        raise ChemKitError(
            error_code=ErrorCode.CORE_MISMATCH,
            message="paired core atoms have different atomic numbers",
            offending_atom_indices=tuple(bad),
        )
    aligned, alignment = kabsch_align(source, target, src, tgt)
    with numeric_guard():
        diff = aligned.coords_array()[list(src)] - target.coords_array()[list(tgt)]
        dev = np.linalg.norm(diff, axis=1)
    return MappingResult(
        aligned=aligned,
        core_pairs=tuple(zip(src, tgt, strict=True)),
        deviations=tuple(float(x) for x in dev),
        core_rmsd=alignment.rmsd,
        alignment=alignment,
    )
