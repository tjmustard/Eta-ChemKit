"""Eta-RxnCat's ``perceive_bonds``, copied verbatim as a test oracle for ``rdkit_connectivity``.

Source: https://github.com/tjmustard/Eta-RxnCat, ``src/eta_rxncat/mapping/report.py``
(``perceive_bonds``, unchanged: body, docstring and lazy ``rdkit`` imports), commit bec7fa5.
Licence: MIT, (c) Thomas J. L. Mustard (TJ's own project).

``MolecularState`` below is a stand-in for ``eta_rxncat.core.MolecularState``: ``perceive_bonds``
reads only ``symbols`` and ``coordinates``, and ``as_state`` builds one from a ``ChemicalAsset`` with
the coordinates as Python floats, as Eta-RxnCat passes them. ``rdkit`` is imported inside the
function, never at module level, so the default suite (no RDKit) imports this module freely.

Written from ``git show`` while building release 0.3.1 slice 04; nothing is read from the repository
at test time.
"""

from __future__ import annotations

from dataclasses import dataclass

from eta_chemkit.core.asset import ChemicalAsset


@dataclass(frozen=True)
class MolecularState:
    """The two attributes ``perceive_bonds`` reads: element symbols and (x, y, z) rows."""

    symbols: tuple[str, ...]
    coordinates: tuple[tuple[float, float, float], ...]


def as_state(asset: ChemicalAsset) -> MolecularState:
    """A ``ChemicalAsset`` as the oracle's input: its symbols and its coordinates as Python floats."""
    xyz = asset.coords_array()
    return MolecularState(
        symbols=tuple(asset.symbols),
        coordinates=tuple((float(x), float(y), float(z)) for x, y, z in xyz),
    )


def perceive_bonds(state: MolecularState) -> list[tuple[int, int]]:
    """Perceive the bonds of a structure from its coordinates alone.

    Builds an RDKit molecule with one atom per symbol and a conformer from the coordinates, then
    runs ``rdDetermineBonds.DetermineConnectivity`` with its defaults (``useVdw=False``): two atoms
    are bonded when closer than the sum of their covalent radii + 0.45 A, and a hydrogen takes one
    bond (its nearest). The default ``covFactor`` of 1.3 is inert on this path.

    Args:
        state: The structure.

    Returns:
        The bonds as sorted ``(i, j)`` pairs with ``i < j``.
    """
    from rdkit import Chem
    from rdkit.Chem import rdDetermineBonds
    from rdkit.Geometry import Point3D

    mol = Chem.RWMol()
    for symbol in state.symbols:
        mol.AddAtom(Chem.Atom(symbol))
    conformer = Chem.Conformer(len(state.symbols))
    for index, (x, y, z) in enumerate(state.coordinates):
        conformer.SetAtomPosition(index, Point3D(x, y, z))
    mol.AddConformer(conformer, assignId=True)
    rdDetermineBonds.DetermineConnectivity(mol)
    bonds = []
    for bond in mol.GetBonds():
        i, j = bond.GetBeginAtomIdx(), bond.GetEndAtomIdx()
        bonds.append((min(i, j), max(i, j)))
    return sorted(bonds)
