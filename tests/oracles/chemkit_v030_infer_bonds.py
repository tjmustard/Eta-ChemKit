"""Frozen oracle: Eta-ChemKit v0.3.0's ``infer_bonds`` pair loop, made standalone.

Source: this project, ``src/eta_chemkit/geom/mapping.py`` at commit 4274c03 (v0.3.0), MIT. The loop
after the radius lookup is copied unchanged (same per-axis sum order, same ``scale * (r_i + r_j)``
limit, same inclusive comparison, same block size); the validation and the radius lookup are replaced
by a radius callable so the oracle needs nothing from the current ``infer_bonds``.
"""

from __future__ import annotations

from collections.abc import Callable

import numpy as np

from eta_chemkit.core.asset import Bond, ChemicalAsset
from eta_chemkit.core.elements import covalent_radius

_BOND_BLOCK_ROWS = 256  # as in v0.3.0


def v030_infer_bonds(
    asset: ChemicalAsset,
    scale: float = 1.20,
    radius: Callable[[int], float] = covalent_radius,
) -> tuple[Bond, ...]:
    """v0.3.0's ``infer_bonds(asset, scale)``; ``radius`` maps Z to a radius in angstrom."""
    by_z = {z: radius(z) for z in set(asset.atomic_numbers)}
    radii = np.array([by_z[z] for z in asset.atomic_numbers], dtype=np.float64)
    xyz = asset.coords_array()
    n = len(radii)
    bonds: list[Bond] = []
    with np.errstate(
        all="ignore"
    ):  # v0.3.0 used numeric_guard(); the oracle gets finite input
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
