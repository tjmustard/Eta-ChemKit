"""Conserved-core overlay and covalent bond inference for ``ChemicalAsset``."""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np

from eta_chemkit.core.asset import Bond, ChemicalAsset
from eta_chemkit.core.elements import covalent_radius
from eta_chemkit.core.errors import ChemKitError, ErrorCode
from eta_chemkit.core.frozen import FrozenModel
from eta_chemkit.geom._checks import as_asset, as_real_scalar, check_indices, numeric_guard
from eta_chemkit.geom.alignment import MIN_PAIRS, AlignmentResult, kabsch_align

__all__ = ["MappingResult", "infer_bonds", "map_conserved_core"]

_BOND_BLOCK_ROWS = 256  # rows of the pairwise matrix held at once; bounds memory to O(256 * n)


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


def infer_bonds(asset: ChemicalAsset, scale: float = 1.20) -> tuple[Bond, ...]:
    """Every pair ``i < j`` with ``d_ij <= scale * (r_i + r_j)``, as order-1.0 bonds.

    ``r`` is the Cordero 2008 covalent radius (``covalent_radius``), ``d_ij`` the distance in
    angstrom, and the comparison is inclusive. There is no lower distance cut-off, and
    ``asset.bonds`` is ignored. The result is sorted by ``(i, j)`` and identical on every call.
    An atom with no radius (Z 97-118) raises ``MISSING_ELEMENT_DATA`` naming every such atom,
    before any distance is computed.
    """
    asset = as_asset(asset, name="asset")
    scale = as_real_scalar(scale, name="scale", positive=True)
    by_z: dict[int, float | None] = {}
    for z in asset.atomic_numbers:
        if z not in by_z:
            try:
                by_z[z] = covalent_radius(z)
            except ChemKitError as exc:
                if exc.payload.error_code != ErrorCode.MISSING_ELEMENT_DATA:
                    raise  # e.g. INVALID_ELEMENT_DATA from a damaged data file
                by_z[z] = None
    missing = [i for i, z in enumerate(asset.atomic_numbers) if by_z[z] is None]
    if missing:
        raise ChemKitError(
            error_code=ErrorCode.MISSING_ELEMENT_DATA,
            message=f"no covalent radius is held for the element of atoms {missing}",
            offending_atom_indices=tuple(missing),
        )
    radii = np.array([by_z[z] for z in asset.atomic_numbers], dtype=np.float64)
    xyz = asset.coords_array()
    n = len(radii)
    bonds: list[Bond] = []
    with numeric_guard():
        for start in range(0, n, _BOND_BLOCK_ROWS):
            stop = min(start + _BOND_BLOCK_ROWS, n)
            # Per-axis differences keep the working set at (block, n); no (block, n, 3) array.
            sq = np.zeros((stop - start, n))
            for axis in range(3):
                diff = xyz[start:stop, axis, None] - xyz[None, :, axis]
                sq += diff * diff
            limit = scale * (radii[start:stop, None] + radii[None, :])
            hit = sq <= limit * limit
            rows, cols = np.nonzero(hit)
            keep = cols > rows + start
            bonds.extend(
                Bond(i=int(r) + start, j=int(c), order=1.0)
                for r, c in zip(rows[keep], cols[keep], strict=True)
            )
    return tuple(bonds)
