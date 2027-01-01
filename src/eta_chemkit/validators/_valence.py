"""ChemKit's own table, textbook valences, no dataset copied.

``VALENCE`` maps an atomic number to ``(neutral maximum, charged maximum)``: the largest sum of
bond orders an atom of that element may carry before ``preflight`` reports ``VALENCE_EXCEEDED``
(mission release-0.4.0, R5). It holds twelve elements. An element outside the table is not
checked, by design: it is out of scope, not missing data.
"""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType

__all__ = ["PROVENANCE", "VALENCE", "valence_severity"]

PROVENANCE = "ChemKit's own table, textbook valences, no dataset copied"

VALENCE: Mapping[int, tuple[int, int]] = MappingProxyType(
    {
        1: (1, 1),  # H
        5: (3, 4),  # B
        6: (4, 4),  # C
        7: (3, 4),  # N
        8: (2, 3),  # O
        9: (1, 1),  # F
        14: (4, 4),  # Si
        15: (5, 6),  # P
        16: (6, 6),  # S
        17: (1, 4),  # Cl
        35: (1, 5),  # Br
        53: (1, 7),  # I
    }
)

# Under inferred bonds an ERROR is never given for these elements: a bridging H or an inferred
# contact proves no fault, and boron's multicentre bonds (B2H6) exceed any two-centre count.
# Lead clarification of R5, missions/release-0.4.0/NOTES.md (01-01 04:28Z).
_INFER_WARN = frozenset({1, 5})

_TOL = 1e-9  # summed float orders are compared with this slack


def valence_severity(
    z: int, count: float, *, infer: bool, ts_guess: bool
) -> str | None:
    """``"WARNING"``, ``"ERROR"`` or ``None`` for an atom of element ``z`` with bond-order sum ``count``.

    Above the neutral maximum and up to the charged one is a WARNING. Above the charged maximum is
    an ERROR, except that H and B under inferred bonds and every finding under ``ts_guess`` are
    WARNINGs.
    """
    limits = VALENCE.get(z)
    if limits is None:
        return None
    neutral, charged = limits
    if count <= neutral + _TOL:
        return None
    if count <= charged + _TOL or ts_guess or (infer and z in _INFER_WARN):
        return "WARNING"
    return "ERROR"
