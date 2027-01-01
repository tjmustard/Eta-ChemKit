"""Eta-TSOpt's covalent graph, copied verbatim as a test oracle for ``pyykko_scaled``.

Source: https://github.com/tjmustard/Eta-TSOpt, ``src/eta_tsopt/library/matcher.py`` (``_positions``,
``_check_symbols``, ``_graph`` and ``covalent_graph``, unchanged), commit 56a8b81. Licence: MIT,
(c) TJ Mustard. The constants it imports there are supplied here: ``COVALENT_FACTOR`` is 1.30
(``coords/constants.py``) and ``COVALENT_RADII_ANG`` is built from the attributed copy of the radii in
``tests/oracles/tsopt_radii.py``; ``ATOMIC_NUMBERS`` is ChemKit's symbol table.

Written from ``git show`` while building release 0.3.1 slice 03; nothing is read from the repository
at test time.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
from numpy.typing import NDArray

from eta_chemkit.core.elements import SYMBOLS
from oracles.tsopt_radii import tsopt_radii_angstrom

Edge = tuple[int, int]
"""A bond as ``(i, j)`` with ``i < j``."""

COVALENT_FACTOR = 1.30
COVALENT_RADII_ANG = dict(zip(SYMBOLS, tsopt_radii_angstrom(), strict=True))
ATOMIC_NUMBERS = {symbol: z for z, symbol in enumerate(SYMBOLS, start=1)}


def _positions(symbols: Sequence[str], x: object, name: str) -> NDArray[np.float64]:
    """Return ``x`` as an ``(N, 3)`` array after checking its shape and that it is finite."""
    n = len(symbols)
    arr = np.asarray(x, dtype=np.float64)
    if arr.shape == (3 * n,):
        arr = arr.reshape(n, 3)
    elif arr.shape != (n, 3):
        raise ValueError(
            f"{name} has shape {arr.shape}; expected ({3 * n},) or ({n}, 3)"
        )
    if not np.isfinite(arr).all():
        raise ValueError(f"{name} is not finite")
    return arr


def _check_symbols(symbols: Sequence[str]) -> None:
    for s in symbols:
        if s not in COVALENT_RADII_ANG or s not in ATOMIC_NUMBERS:
            raise ValueError(f"unknown element {s!r}")


def _graph(symbols: Sequence[str], pos: NDArray[np.float64]) -> frozenset[Edge]:
    n = len(symbols)
    radii = np.array([COVALENT_RADII_ANG[s] for s in symbols], dtype=np.float64)
    i_idx, j_idx = np.triu_indices(n, k=1)
    dist = np.linalg.norm(pos[i_idx] - pos[j_idx], axis=1)
    limit = COVALENT_FACTOR * (radii[i_idx] + radii[j_idx])
    hit = dist <= limit
    return frozenset(
        (int(i), int(j)) for i, j in zip(i_idx[hit], j_idx[hit], strict=True)
    )


def covalent_graph(symbols: Sequence[str], x: object) -> frozenset[Edge]:
    """Return the covalent graph of one geometry.

    A pair ``(i, j)`` with ``i < j`` is an edge iff its distance is at most ``COVALENT_FACTOR``
    times ``COVALENT_RADII_ANG[s_i] + COVALENT_RADII_ANG[s_j]``.

    Args:
        symbols: Element symbols, one per atom.
        x: Cartesian positions in Angstrom, shape ``(3N,)`` or ``(N, 3)``.

    Returns:
        The edges.

    Raises:
        ValueError: If an element is unknown, the shape is wrong or a coordinate is not finite.
    """
    _check_symbols(symbols)
    return _graph(symbols, _positions(symbols, x, "x"))
