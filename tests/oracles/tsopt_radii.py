"""Eta-TSOpt's covalent radii, copied verbatim as a test oracle for the ``pyykko2009`` column.

Source: https://github.com/tjmustard/Eta-TSOpt, ``src/eta_tsopt/coords/constants.py`` (``_RADII_PM``
and the ``pm / 100`` expression of ``COVALENT_RADII_ANG``; ``library/matcher.py`` reads the mapping
as ``COVALENT_RADII_ANG[symbol]``), commit 56a8b81. Licence: MIT, (c) TJ Mustard. The values are
Pyykko and Atsumi, Chem. Eur. J. 2009, 15, 186-197, as transcribed there.

Written from ``git show`` while building release 0.3.1 slice 02; nothing here is read from the
repository at test time.
"""

from typing import Final

# Picometres, index Z - 1.
_RADII_PM: Final = (
    32, 46,
    133, 102, 85, 75, 71, 63, 64, 67,
    155, 139, 126, 116, 111, 103, 99, 96,
    196, 171, 148, 136, 134, 122, 119, 116, 111, 110, 112, 118,
    124, 121, 121, 116, 114, 117,
    210, 185, 163, 154, 147, 138, 128, 125, 125, 120, 128, 136,
    142, 140, 140, 136, 133, 131,
    232, 196, 180, 163, 176, 174, 173, 172, 168, 169, 168, 167,
    166, 165, 164, 170, 162, 152, 146, 137, 131, 129, 122, 123,
    124, 133, 144, 144, 151, 145, 147, 142,
    223, 201, 186, 175, 169, 170, 171, 172, 166, 166, 168, 168,
    165, 167, 173, 176, 161, 157, 149, 143, 141, 134, 129, 128,
    121, 122, 136, 143, 162, 175, 165, 157,
)  # fmt: skip


def tsopt_radii_angstrom() -> tuple[float, ...]:
    """The radii in angstrom by Z - 1, computed exactly as Eta-TSOpt does (``pm / 100``)."""
    return tuple(pm / 100 for pm in _RADII_PM)
