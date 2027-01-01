"""The project's own Tier 1 constructions for the pre-flight validator (release-0.4.0, slice 01).

Every structure is built from parameters chosen here (mission R16): round bond lengths and
idealised angles, no experimental value, no citation, nothing copied from another project.
Each builder returns a mapping of ``ChemicalAsset`` fields, so a test can pass it to
``preflight`` raw or build an asset from it.
"""

from __future__ import annotations

import math
from typing import Any

from eta_chemkit.core.asset import ChemicalAsset

__all__ = [
    "ch3",
    "clash_pairs",
    "collapsed",
    "h2o",
    "h_h_clash",
    "o2_triplet",
    "to_asset",
]

OH = 0.96  # angstrom
HOH = math.radians(104.5)
CH = 1.09
OO = 1.21


def _mapping(symbols: list[str], zs: list[int], coords: list[tuple[float, float, float]], **kw: Any):
    return {"symbols": symbols, "atomic_numbers": zs, "coords": coords, **kw}


def to_asset(mapping: dict[str, Any]) -> ChemicalAsset:
    """The ``ChemicalAsset`` of a mapping made by one of the builders."""
    return ChemicalAsset.model_validate(mapping)


def h2o(multiplicity: int = 1) -> dict[str, Any]:
    """Water: O at the origin, two H at 0.96 angstrom and 104.5 degrees."""
    half = HOH / 2.0
    coords = [
        (0.0, 0.0, 0.0),
        (OH * math.sin(half), OH * math.cos(half), 0.0),
        (-OH * math.sin(half), OH * math.cos(half), 0.0),
    ]
    return _mapping(["O", "H", "H"], [8, 1, 1], coords, multiplicity=multiplicity)


def ch3(multiplicity: int = 2) -> dict[str, Any]:
    """Planar methyl radical: C at the origin, three H at 1.09 angstrom and 120 degrees."""
    coords = [(0.0, 0.0, 0.0)]
    for k in range(3):
        a = 2.0 * math.pi * k / 3.0
        coords.append((CH * math.cos(a), CH * math.sin(a), 0.0))
    return _mapping(["C", "H", "H", "H"], [6, 1, 1, 1], coords, multiplicity=multiplicity)


def o2_triplet(multiplicity: int = 3) -> dict[str, Any]:
    """Dioxygen along z, 1.21 angstrom."""
    return _mapping(["O", "O"], [8, 8], [(0.0, 0.0, 0.0), (0.0, 0.0, OO)], multiplicity=multiplicity)


def h_h_clash(separation: float = 0.35) -> dict[str, Any]:
    """Two H atoms ``separation`` apart (0.35 angstrom by default)."""
    return _mapping(["H", "H"], [1, 1], [(0.0, 0.0, 0.0), (separation, 0.0, 0.0)])


def clash_pairs(n_pairs: int, separation: float = 0.35, spacing: float = 5.0) -> dict[str, Any]:
    """``n_pairs`` isolated H-H pairs, each ``separation`` apart, ``spacing`` between pairs.

    Atoms ``2m`` and ``2m + 1`` form pair ``m``, so there are exactly ``n_pairs`` clashes.
    """
    coords: list[tuple[float, float, float]] = []
    for m in range(n_pairs):
        coords.append((spacing * m, 0.0, 0.0))
        coords.append((spacing * m, separation, 0.0))
    n = 2 * n_pairs
    return _mapping(["H"] * n, [1] * n, coords)


def collapsed(n_atoms: int = 10_000) -> dict[str, Any]:
    """``n_atoms`` H atoms at one point: every pair clashes (about 5e7 pairs at 10^4 atoms)."""
    return _mapping(["H"] * n_atoms, [1] * n_atoms, [(0.0, 0.0, 0.0)] * n_atoms)
