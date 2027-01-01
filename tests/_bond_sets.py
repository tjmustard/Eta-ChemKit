"""Seeded and adversarial structure sets for the bond rules (release 0.3.1, mission R5).

Every value comes from the project's own golden-ratio formula: value ``m`` of a stream is
``frac((m + 1) * 0.6180339887498949)``, and no random number generator is used. Each generator is
pure and returns ``ChemicalAsset``s.

- (a) ``seeded_boxes``: 200 mixed-element boxes of 10-120 atoms.
- (b) ``h_clusters``: 200 hydrogen clusters (2-6 H within 0.5-1.3 angstrom of each other around one
  or two heavy atoms or metals), every fifth one an H2 leaving a metal hydride.
- (c) ``cordero_boundary_set`` / ``pyykko_boundary_set``: for every element pair present in the
  builders, a pair on the x axis at the exact double limit of the rule and one ulp either side.
- (d) ``cap_set``: the 5.45 angstrom cap, a Cs-Fr pair at 5.44, 5.45 and 5.47 and a pair with one
  axis just above 5.45.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from itertools import combinations_with_replacement

import numpy as np

from eta_chemkit.core.asset import ChemicalAsset
from eta_chemkit.core.elements import covalent_radius

PHI = 0.6180339887498949

ELEMENTS_A = ("H", "C", "N", "O", "F", "P", "S", "Cl", "Br", "Mn", "Fe", "Co", "Ni", "Pd", "Cs")
HEAVY = ("C", "N", "O", "Mn", "Fe", "Co", "Ni", "Pd")
METALS = ("Mn", "Fe", "Co", "Ni", "Pd")

# The box edge at which about 20% of random pairs are bonded, for a typical bond reach of 2.0 A:
# pair probability = (4/3) pi r^3 / V = 0.2.
BOX_EDGE = (4.0 * math.pi * 2.0**3 / (3.0 * 0.2)) ** (1.0 / 3.0)


class _Stream:
    """The golden-ratio stream: value ``m`` is ``frac((m + 1) * phi)``."""

    def __init__(self, offset: int) -> None:
        self.m = offset

    def next(self) -> float:
        t = (self.m + 1.0) * PHI
        self.m += 1
        return t - math.floor(t)


def _unit(s: _Stream) -> np.ndarray:
    z = 2.0 * s.next() - 1.0
    phi = 2.0 * math.pi * s.next()
    r = math.sqrt(1.0 - z * z)
    return np.array([r * math.cos(phi), r * math.sin(phi), z])


def _asset(symbols: list[str], coords) -> ChemicalAsset:
    return ChemicalAsset.from_symbols(symbols, [tuple(float(x) for x in c) for c in coords])


def seeded_boxes(count: int = 200) -> list[ChemicalAsset]:
    """Set (a): ``count`` boxes of 10-120 atoms drawn from ``ELEMENTS_A``."""
    out = []
    for k in range(count):
        s = _Stream(k * 1000)
        n = 10 + int(s.next() * 111)
        symbols = [ELEMENTS_A[int(s.next() * len(ELEMENTS_A))] for _ in range(n)]
        coords = [(BOX_EDGE * s.next(), BOX_EDGE * s.next(), BOX_EDGE * s.next()) for _ in range(n)]
        out.append(_asset(symbols, coords))
    return out


def h_clusters(count: int = 200) -> list[ChemicalAsset]:
    """Set (b): hydrogen clusters; every fifth is H2 leaving a metal hydride."""
    out = []
    for k in range(count):
        s = _Stream(k * 1000)
        if k % 5 == 0:
            metal = METALS[int(s.next() * len(METALS))]
            d1 = _unit(s)
            d2 = _unit(s)
            h1 = (1.4 + 0.4 * s.next()) * d1
            h2 = h1 + 0.74 * d2
            out.append(_asset([metal, "H", "H"], [(0.0, 0.0, 0.0), h1, h2]))
            continue
        n_h = 2 + int(s.next() * 5)
        n_heavy = 1 + int(s.next() * 2)
        symbols = [HEAVY[int(s.next() * len(HEAVY))] for _ in range(n_heavy)]
        coords = [np.zeros(3)]
        if n_heavy == 2:
            coords.append(np.array([1.5 + 1.5 * s.next(), 0.0, 0.0]))
        centre = (1.0 + 0.6 * s.next()) * _unit(s)
        normal = _unit(s)
        helper = np.array([1.0, 0.0, 0.0]) if abs(normal[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
        e1 = np.cross(normal, helper)
        e1 /= np.linalg.norm(e1)
        e2 = np.cross(normal, e1)
        rho = 0.5 + 0.15 * s.next()  # ring of n_h points: every pair is 0.5-1.3 A apart
        offset = 2.0 * math.pi * s.next()
        for j in range(n_h):
            angle = offset + 2.0 * math.pi * j / n_h
            coords.append(centre + rho * (math.cos(angle) * e1 + math.sin(angle) * e2))
        out.append(_asset(symbols + ["H"] * n_h, coords))
    return out


def builder_element_pairs() -> list[tuple[str, str]]:
    """Every unordered element pair (an element with itself included) present in the builders."""
    from _geometry_builders import FIXTURES

    symbols: set[str] = set()
    for build in FIXTURES.values():
        symbols.update(build().asset.symbols)
    return list(combinations_with_replacement(sorted(symbols), 2))


def boundary_length(bonded: Callable[[float], bool], start: float) -> float:
    """The largest ``L`` (found by stepping ulps from ``start``) for which ``bonded(L)`` holds.

    ``bonded`` must be monotone: true below a threshold and false above it. The result satisfies
    the precondition the tests assert: ``bonded(L)`` and not ``bonded(nextafter(L, inf))``.
    """
    length = start
    for _ in range(64):
        if bonded(length):
            break
        length = float(np.nextafter(length, -math.inf))
    else:
        raise AssertionError("no bonded length within 64 ulps below the start")
    for _ in range(64):
        above = float(np.nextafter(length, math.inf))
        if not bonded(above):
            return length
        length = above
    raise AssertionError("no unbonded length within 64 ulps above the start")


def _pair_asset(a: str, b: str, length: float) -> ChemicalAsset:
    return _asset([a, b], [(0.0, 0.0, 0.0), (length, 0.0, 0.0)])


def _boundary_set(
    factor: float, radius: Callable[[str], float], bonded_at: Callable[[float, float], bool]
) -> list[ChemicalAsset]:
    out = []
    for a, b in builder_element_pairs():
        limit = factor * (radius(a) + radius(b))

        def bonded(length: float, limit: float = limit) -> bool:
            return bonded_at(length, limit)

        at = boundary_length(bonded, limit)
        below = float(np.nextafter(at, -math.inf))
        above = float(np.nextafter(at, math.inf))
        out.extend(_pair_asset(a, b, length) for length in (below, at, above))
    return out


def cordero_boundary_set(scale: float = 1.20) -> list[ChemicalAsset]:
    """Set (c) for ``cordero_scaled``: the exact limit of ``sq <= limit * limit`` and one ulp either side."""
    return _boundary_set(
        scale, covalent_radius, lambda length, limit: length * length <= limit * limit
    )


def pyykko_boundary_set(factor: float = 1.30) -> list[ChemicalAsset]:
    """Set (c) for ``pyykko_scaled``: the exact limit of ``norm <= limit`` and one ulp either side."""
    return _boundary_set(
        factor,
        lambda symbol: covalent_radius(symbol, source="pyykko2009"),
        lambda length, limit: math.sqrt(length * length) <= limit,
    )


def cap_set() -> list[ChemicalAsset]:
    """Set (d): the 5.45 A cap (Cs 2.44 + Fr 2.60 + 0.45 = 5.49 A under Cordero)."""
    out = [_pair_asset("Cs", "Fr", d) for d in (5.44, 5.45, 5.47)]
    out.append(_asset(["Cs", "Fr"], [(0.0, 0.0, 0.0), (5.4501, 0.3, 0.0)]))  # one axis above 5.45
    return out
