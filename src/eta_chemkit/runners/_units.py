"""Unit constants for the runners (release-0.5.0, R12).

Both values are CODATA 2022 (Mohr, Newell, Taylor, Tiesinga, "CODATA recommended values of the
fundamental physical constants: 2022", Rev. Mod. Phys. 97, 025002, 2025): the Hartree energy in eV
and the Bohr radius in angstrom. They live here once.
"""

from __future__ import annotations

__all__ = ["BOHR_ANGSTROM", "HARTREE_EV", "ev_per_angstrom_to_hartree_per_bohr"]

HARTREE_EV = 27.211386245981
BOHR_ANGSTROM = 0.529177210544


def ev_per_angstrom_to_hartree_per_bohr(value: float) -> float:
    """Convert a value in eV/angstrom to hartree/bohr (R12: ``g = -F`` is the caller's step)."""
    return value * BOHR_ANGSTROM / HARTREE_EV
