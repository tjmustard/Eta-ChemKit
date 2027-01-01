"""The ``rdkit_connectivity`` engine: RDKit's connectivity perception, emulated in numpy and Python.

This is written from the recorded *behaviour* of RDKit ``Release_2026_09_2`` (BSD-3-Clause),
``rdDetermineBonds.DetermineConnectivity`` with its defaults, which calls ``ConnectTheDots`` with the
quick-remove flag. No RDKit code is copied; its constants (0.45, 0.16, 5.45, 29.7025, the hash
multipliers) are cited facts of its behaviour. The behaviour, in the order it happens:

1. Coordinates and radii are stored as float32 and widened to float64 in the pair test. The radius of
   an atom is the float32 of its Cordero 2008 covalent radius. RDKit's table differs from Cordero's
   Table 2 for two elements, V (RDKit 1.52, Cordero 1.53) and Ra (2.20, 2.21); ChemKit keeps the
   paper's values, so those two are the named divergences of this rule.
2. A spatial hash: each atom's cell is the C++ truncation toward zero of ``coordinate / 5.45`` on the
   float64 coordinate; its key is ``571 * cx + 127 * cy + 3 * cz``. Atoms are visited in index order;
   each probes the 27 keys ``key + dx + dy + dz`` (``dx`` over -571, 0, 571 outermost, then ``dy`` over
   -127, 0, 127, then ``dz`` over -3, 0, 3) against atoms already inserted (``j < i``), each bucket
   read newest first, and an entry counts only when its full key equals the probe key. Every pair that
   passes the test is bonded at once, which appends each atom to the other's adjacency list; an
   atom's adjacency order is therefore the order in which its bonds were added.
3. The pair test, in float64 on the widened values: the squared distance is summed per axis and must
   lie in ``[0.16, 29.7025]`` and be at most ``((r_i + r_j) + 0.45) ** 2``.
4. The hydrogen pass, in index order, over each H with more than one bond left: step A removes the bond
   to the *last* H neighbour when the atom also has a non-H neighbour; if more than one bond is then
   left, step B keeps the nearest neighbour (distance from the float64 positions, rounded to float32,
   strict ``<`` so the first in adjacency order wins a tie) and removes every other bond. A removal is
   visible to later atoms and keeps the remaining adjacency order.

The hash only orders the candidates; the pair test is vectorised over one atom's candidates at a time,
so memory stays bounded by the largest candidate list and there is no ``(n, n)`` array.
"""

from __future__ import annotations

import math

import numpy as np
from numpy.typing import NDArray

_CELL = 5.45  # cell size, also the per-pair cap (RDKit MAXDIST)
_MINDIST2 = 0.16  # the 0.40 A floor, squared
_MAXDIST2 = 29.7025  # the 5.45 A cap, squared
_EXTDIST = 0.45
_KX, _KY, _KZ = 571, 127, 3
_PROBES = tuple(
    dx + dy + dz
    for dx in (-_KX, 0, _KX)
    for dy in (-_KY, 0, _KY)
    for dz in (-_KZ, 0, _KZ)
)
# RDKit keeps the key in a 32-bit int; beyond this cell range the key would wrap (undefined in C++).
MAX_CELL = (2**31 - 1) // (_KX + _KY + _KZ)


def cells_in_range(xyz: NDArray[np.float64]) -> NDArray[np.bool_]:
    """True for each atom whose cell indices keep the hash key inside a 32-bit int."""
    return np.all(np.abs(xyz) < (MAX_CELL + 1) * _CELL, axis=1)


def connectivity_edges(
    xyz: NDArray[np.float64], radii: NDArray[np.float64], is_h: NDArray[np.bool_]
) -> list[tuple[int, int]]:
    """The sorted ``(i, j)`` edges (``i < j``) RDKit's ``DetermineConnectivity`` gives.

    ``xyz`` is ``(n, 3)`` float64 (finite, inside ``cells_in_range``), ``radii`` the float64 radius of
    each atom and ``is_h`` marks hydrogens.
    """
    n = len(xyz)
    cells = np.trunc(xyz / _CELL).astype(np.int64)  # C++ (int): truncation toward zero
    keys = (_KX * cells[:, 0] + _KY * cells[:, 1] + _KZ * cells[:, 2]).tolist()
    p32 = xyz.astype(np.float32).astype(np.float64)
    r32 = radii.astype(np.float32).astype(np.float64)
    table: dict[int, list[int]] = {}
    adj: list[list[int]] = [[] for _ in range(n)]
    for i in range(n):
        key = keys[i]
        cand: list[int] = []
        for probe in _PROBES:
            chain = table.get(key + probe)
            if chain:
                cand.extend(reversed(chain))  # newest first
        if cand:
            idx = np.array(cand, dtype=np.int64)
            diff = p32[i] - p32[idx]
            d2 = diff[:, 0] * diff[:, 0]
            d2 = d2 + diff[:, 1] * diff[:, 1]
            d2 = d2 + diff[:, 2] * diff[:, 2]
            reach = (r32[i] + r32[idx]) + _EXTDIST
            hit = (d2 >= _MINDIST2) & (d2 <= _MAXDIST2) & (d2 <= reach * reach)
            for j in idx[hit].tolist():
                adj[i].append(j)
                adj[j].append(i)
        table.setdefault(key, []).append(i)
    _hydrogen_pass(xyz, is_h.tolist(), adj)
    return sorted((i, j) for i in range(n) for j in adj[i] if i < j)


def _drop(adj: list[list[int]], i: int, j: int) -> None:
    adj[i].remove(j)  # the remaining order is kept
    adj[j].remove(i)


def _hydrogen_pass(
    xyz: NDArray[np.float64], is_h: list[bool], adj: list[list[int]]
) -> None:
    for i in range(len(adj)):
        if not is_h[i] or len(adj[i]) <= 1:
            continue
        last_h = last_heavy = None
        for nb in adj[i]:
            if is_h[nb]:
                last_h = nb
            else:
                last_heavy = nb
        if last_h is not None and last_heavy is not None:  # step A
            _drop(adj, i, last_h)
            if len(adj[i]) == 1:
                continue
        best = np.float32(10000.0)  # step B
        best_nb = -1
        px, py, pz = (float(v) for v in xyz[i])
        for nb in adj[i]:
            qx, qy, qz = (float(v) for v in xyz[nb])
            dx, dy, dz = px - qx, py - qy, pz - qz
            d = np.float32(math.sqrt(dx * dx + dy * dy + dz * dz))
            if d < best:
                best, best_nb = d, nb
        for nb in list(adj[i]):
            if nb != best_nb:
                _drop(adj, i, nb)
