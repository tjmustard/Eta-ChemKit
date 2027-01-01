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

ELEMENTS_A = (
    "H",
    "C",
    "N",
    "O",
    "F",
    "P",
    "S",
    "Cl",
    "Br",
    "Mn",
    "Fe",
    "Co",
    "Ni",
    "Pd",
    "Cs",
)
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
    return ChemicalAsset.from_symbols(
        symbols, [tuple(float(x) for x in c) for c in coords]
    )


def seeded_boxes(count: int = 200) -> list[ChemicalAsset]:
    """Set (a): ``count`` boxes of 10-120 atoms drawn from ``ELEMENTS_A``."""
    out = []
    for k in range(count):
        s = _Stream(k * 1000)
        n = 10 + int(s.next() * 111)
        symbols = [ELEMENTS_A[int(s.next() * len(ELEMENTS_A))] for _ in range(n)]
        coords = [
            (BOX_EDGE * s.next(), BOX_EDGE * s.next(), BOX_EDGE * s.next())
            for _ in range(n)
        ]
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
        helper = (
            np.array([1.0, 0.0, 0.0])
            if abs(normal[0]) < 0.9
            else np.array([0.0, 1.0, 0.0])
        )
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
    factor: float,
    radius: Callable[[str], float],
    bonded_at: Callable[[float, float], bool],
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
    out.append(
        _asset(["Cs", "Fr"], [(0.0, 0.0, 0.0), (5.4501, 0.3, 0.0)])
    )  # one axis above 5.45
    return out


# ---- rdkit_connectivity (OPR.0.3.1.4) -----------------------------------------------------------

RDKIT_EXTRA_PAIRS = (
    ("Mn", "Mn"), ("Fe", "Fe"), ("Co", "Co"), ("Fe", "H"), ("Co", "C"), ("Mn", "O"),
)  # fmt: skip
"""Element pairs with a low-spin metal, added to the builders' pairs for the RDKit boundary set."""

RDKIT_EXTENSION = 0.45  # RDKit's EXTDIST, a double: radius = (r_i + r_j) + 0.45


def rdkit_radius(symbol: str) -> float:
    """The radius ``rdkit_connectivity`` uses: the low-spin row where one exists, else the default."""
    from eta_chemkit.core.errors import ChemKitError, ErrorCode

    try:
        return covalent_radius(symbol, variant="l.s.")
    except ChemKitError as exc:
        if exc.payload.error_code != ErrorCode.MISSING_ELEMENT_DATA:
            raise
        return covalent_radius(symbol)


def _rdkit_bonded_at(length32: float, limit2: float) -> bool:
    """The pair test for two atoms on the x axis at ``0`` and ``length32`` (a float32 value)."""
    d2 = length32 * length32
    return 0.16 <= d2 <= 29.7025 and d2 <= limit2


def rdkit_boundary_set() -> list[ChemicalAsset]:
    """Set (c) for ``rdkit_connectivity``: the exact float32 limit of the pair test, one float32 either side.

    Coordinates are float32 values (so they are exactly what RDKit stores). For each pair, ``at`` is
    the largest float32 length with ``dist2 <= ((r_i + r_j) + 0.45)**2`` and ``below``/``above`` are
    its float32 neighbours; the test asserts that ``above`` is not bonded.
    """
    f32 = np.float32
    out = []
    for a, b in [*builder_element_pairs(), *RDKIT_EXTRA_PAIRS]:
        radius = (
            float(f32(rdkit_radius(a))) + float(f32(rdkit_radius(b)))
        ) + RDKIT_EXTENSION
        limit2 = radius * radius
        at = f32(math.sqrt(limit2))
        for _ in range(64):
            if _rdkit_bonded_at(float(at), limit2):
                break
            at = np.nextafter(at, f32(-math.inf))
        else:
            raise AssertionError(
                "no bonded float32 length within 64 steps below the start"
            )
        for _ in range(64):
            above = np.nextafter(at, f32(math.inf))
            if not _rdkit_bonded_at(float(above), limit2):
                break
            at = above
        else:
            raise AssertionError(
                "no unbonded float32 length within 64 steps above the start"
            )
        below = np.nextafter(at, f32(-math.inf))
        above = np.nextafter(at, f32(math.inf))
        out.extend(_pair_asset(a, b, float(length)) for length in (below, at, above))
    return out


_LATTICE_SPACINGS = (1.0, 1.125, 1.25, 1.375, 1.5)
_LATTICE_ORIGINS = (
    (0.0, 0.0, 0.0), (-1.0, -1.0, -1.0), (4.5, 4.5, 4.5), (-6.0, 5.0, -5.0), (10.5, -5.5, 0.25),
)  # fmt: skip
_LATTICE_SHAPES = ((2, 2, 2), (2, 2, 3), (3, 3, 2), (3, 3, 3), (4, 2, 2))
_LATTICE_HEAVY = ("C", "N", "O", "Fe", "Co")


def order_lattices(count: int = 60) -> list[ChemicalAsset]:
    """Set (e), added by slice 04: small H-rich lattices that make adjacency order and ties matter.

    Even ``k`` are exact lattices (spacing a multiple of 1/8, so many distances tie exactly), odd
    ``k`` are jittered by up to 0.02 A. The origin straddles the hash cell boundaries at 0 and 5.45,
    about 60% of the sites are H, and the atom order is a deterministic shuffle of the raster order.
    """
    out = []
    for k in range(count):
        s = _Stream(k * 1000 + 777)
        shape = _LATTICE_SHAPES[int(s.next() * len(_LATTICE_SHAPES))]
        spacing = _LATTICE_SPACINGS[int(s.next() * len(_LATTICE_SPACINGS))]
        origin = _LATTICE_ORIGINS[(k // 2) % len(_LATTICE_ORIGINS)]
        sites = [
            (ix, iy, iz)
            for ix in range(shape[0])
            for iy in range(shape[1])
            for iz in range(shape[2])
        ]
        symbols = [
            "H"
            if s.next() < 0.6
            else _LATTICE_HEAVY[int(s.next() * len(_LATTICE_HEAVY))]
            for _ in sites
        ]
        keys = [s.next() for _ in sites]
        order = sorted(range(len(sites)), key=lambda i: keys[i])
        coords = []
        for i in order:
            point = [origin[a] + spacing * sites[i][a] for a in range(3)]
            if k % 2:
                point = [p + 0.02 * (2.0 * s.next() - 1.0) for p in point]
            coords.append(point)
        out.append(_asset([symbols[i] for i in order], coords))
    return out


# Hand-derived cases for ``rdkit_connectivity`` (mission R8): name -> (symbols, coordinates,
# expected edges). Reach = (r_i + r_j) + 0.45 with Cordero radii (H 0.31, C 0.76, O 0.66, Fe l.s. 1.32,
# Cs 2.44, Fr 2.60): H-H 1.07, H-C 1.52, H-O 1.42, O-O 1.77, C-C 1.97, Fe-H 2.08, Fe-Fe 3.09.
# Bonds are added for atom i against earlier atoms j < i, probing the cell keys in order
# (dx -571, 0, 571 outermost; then dy -127, 0, 127; then dz -3, 0, 3), each chain newest first, and an
# atom's adjacency list is the order its bonds were added. Then, for each H with more than one bond in
# index order: step A removes the bond to the LAST H neighbour if it also has a non-H neighbour; if it
# still has more than one bond, step B keeps the NEAREST neighbour (the first in adjacency order on a
# tie) and removes the rest. All cells below are 0 (|x| < 5.45) unless said otherwise.
RDKIT_CASES: dict[
    str, tuple[list[str], list[tuple[float, float, float]], frozenset]
] = {
    # O0 H1 O2 on a line, H-O 1.25 and 1.0, O-O 2.25 > 1.77. Bonds (0,1) (1,2). H1 has two bonds, no
    # H neighbour (step A does nothing); step B keeps the nearer, O2 (1.0 < 1.25).
    "h_between_heavy_nearest_is_later": (
        ["O", "H", "O"],
        [(0.0, 0.0, 0.0), (1.25, 0.0, 0.0), (2.25, 0.0, 0.0)],
        frozenset({(1, 2)}),
    ),
    # H1 is 1.2 from O0 and from O2 (2.4 - 1.2 is exact), O-O 2.4 > 1.77. adj[1] = [0, 2]; an exact
    # tie keeps the first in adjacency order: O0.
    "h_between_heavy_exact_tie": (
        ["O", "H", "O"],
        [(0.0, 0.0, 0.0), (1.2, 0.0, 0.0), (2.4, 0.0, 0.0)],
        frozenset({(0, 1)}),
    ),
    # H2 is the last atom, 1.2 from both O, same cell. Its chain reads newest first [1, 0], so the
    # bonds are added (2,1) then (2,0): adj[2] = [1, 0]. The exact tie keeps the FIRST, O1.
    "h_last_tie_goes_to_the_newest_neighbour": (
        ["O", "O", "H"],
        [(0.0, 0.0, 0.0), (2.4, 0.0, 0.0), (1.2, 0.0, 0.0)],
        frozenset({(1, 2)}),
    ),
    # O0 x=5.0 (cell 0, key 0), O1 x=7.5 (cell 1, key 571), H2 x=6.25 (cell 1, key 571), 1.25 from each.
    # H2 probes key 571 - 571 = 0 first: finds O0, then key 571: finds O1. adj[2] = [0, 1]; tie keeps O0.
    "probe_order_low_cell_first": (
        ["O", "O", "H"],
        [(5.0, 0.0, 0.0), (7.5, 0.0, 0.0), (6.25, 0.0, 0.0)],
        frozenset({(0, 2)}),
    ),
    # The same with the two O swapped: O0 x=7.5 (key 571), O1 x=5.0 (key 0). The probe of key 0 comes
    # first and finds O1: adj[2] = [1, 0]; the tie keeps O1, the opposite of index order.
    "probe_order_high_index_in_low_cell": (
        ["O", "O", "H"],
        [(7.5, 0.0, 0.0), (5.0, 0.0, 0.0), (6.25, 0.0, 0.0)],
        frozenset({(1, 2)}),
    ),
    # H2 (d 0.74) bonds normally; both H have one bond, so no pass applies.
    "h2": (["H", "H"], [(0.0, 0.0, 0.0), (0.74, 0.0, 0.0)], frozenset({(0, 1)})),
    # C0 H1 H2 on a line: C-H1 1.2, H1-H2 1.0 <= 1.07, C-H2 2.2 > 1.52. Bonds (0,1) (1,2); adj[1] =
    # [0, 2]. Step A: last H neighbour 2, last non-H 0: remove (1,2). Degree 1: done. Step B alone
    # would have kept the nearer H2 and dropped the carbon.
    "h_with_one_h_and_one_heavy_step_a": (
        ["C", "H", "H"],
        [(0.0, 0.0, 0.0), (1.25, 0.0, 0.0), (2.25, 0.0, 0.0)],
        frozenset({(0, 1)}),
    ),
    # C0 H1 H2 H3: H1 bonds C0 (1.25), H2 (1.0) and H3 (1.0, along y); H2-H3 1.414 > 1.07, C-H3
    # sqrt(1.25**2 + 1) = 1.6008 > 1.52. adj[1] = [0, 2, 3]. Step A: last H neighbour 3: remove (1,3).
    # Step B on [0, 2]: d 1.25 and 1.0: keep H2, remove C0. Only (1,2) remains.
    "h_with_two_h_and_one_heavy_adjacency_decides": (
        ["C", "H", "H", "H"],
        [(0.0, 0.0, 0.0), (1.25, 0.0, 0.0), (2.25, 0.0, 0.0), (1.25, 1.0, 0.0)],
        frozenset({(1, 2)}),
    ),
    # The same centre H as the LAST atom (index 3), earlier atoms C0, H1 (2.25, 0), H2 (1.25, 1.0). One
    # cell, chain newest first [2, 1, 0]: bonds (3,2) (3,1) (3,0), so adj[3] = [2, 1, 0]. Step A: the
    # last H neighbour is 1, the last non-H 0: remove (3,1). Step B on [2, 0]: 1.0 < 1.25 keeps H2.
    # Index order would have removed H2 in step A and kept H1 instead.
    "h_last_with_two_h_and_one_heavy_lifo": (
        ["C", "H", "H", "H"],
        [(0.0, 0.0, 0.0), (2.25, 0.0, 0.0), (1.25, 1.0, 0.0), (1.25, 0.0, 0.0)],
        frozenset({(2, 3)}),
    ),
    # H0 H1 H2 H3 on a line, 1.0 apart: bonds (0,1) (1,2) (2,3). i=1: two bonds, no heavy neighbour so
    # no step A; step B: 1.0 and 1.0 tie, adj[1] = [0, 2]: keep H0, remove (1,2). i=2 now has one bond
    # (2,3) and is skipped: a removal is visible to later atoms.
    "h_chain_removal_is_visible_to_later_atoms": (
        ["H", "H", "H", "H"],
        [(0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (2.0, 0.0, 0.0), (3.0, 0.0, 0.0)],
        frozenset({(0, 1), (2, 3)}),
    ),
    # Fe0 H1 Fe2 on a line, H 1.5 from each Fe (reach 2.08 with l.s. 1.32) and Fe-Fe 3.0 <= 3.09, so
    # (0,1) (0,2) (1,2) are all bonds. Chain of Fe2: [1, 0]: adj[2] = [1, 0], adj[1] = [0, 2]. H1 has
    # two bonds, no H neighbour; step B: 1.5 and 1.5 tie, first in adj[1] is Fe0: remove (1,2). The
    # Fe-Fe bond stays (only H loses bonds).
    "bridging_hydride_low_spin_fe": (
        ["Fe", "H", "Fe"],
        [(0.0, 0.0, 0.0), (1.5, 0.0, 0.0), (3.0, 0.0, 0.0)],
        frozenset({(0, 1), (0, 2)}),
    ),
    # Fe-H at 2.2: above the low-spin reach 2.08 (the high-spin row would reach 2.28).
    "fe_h_beyond_the_low_spin_reach": (
        ["Fe", "H"],
        [(0.0, 0.0, 0.0), (2.2, 0.0, 0.0)],
        frozenset(),
    ),
    # Fe-Fe at 3.2: above the low-spin reach 3.09 (high-spin 3.49).
    "fe_fe_beyond_the_low_spin_reach": (
        ["Fe", "Fe"],
        [(0.0, 0.0, 0.0), (3.2, 0.0, 0.0)],
        frozenset(),
    ),
    # C-C at 0.39: dist2 = 0.1521 < 0.16 (the 0.40 A floor), no bond.
    "floor_below": (["C", "C"], [(0.0, 0.0, 0.0), (0.39, 0.0, 0.0)], frozenset()),
    # C-C at 0.40: float32(0.4) = 0.4000000059604645, dist2 = 0.16000000476837158 >= 0.16: bonded.
    "floor_at": (["C", "C"], [(0.0, 0.0, 0.0), (0.4, 0.0, 0.0)], frozenset({(0, 1)})),
    # Cs-Fr reach 2.44 + 2.60 + 0.45 = 5.49. At 5.44: dist2 29.5936 <= 29.7025: bonded.
    "cap_5_44": (
        ["Cs", "Fr"],
        [(0.0, 0.0, 0.0), (5.44, 0.0, 0.0)],
        frozenset({(0, 1)}),
    ),
    # At 5.45: float32(5.45) = 5.449999809265137 < 5.45, so dist2 = 29.70249791 <= 29.7025: bonded.
    "cap_5_45": (
        ["Cs", "Fr"],
        [(0.0, 0.0, 0.0), (5.45, 0.0, 0.0)],
        frozenset({(0, 1)}),
    ),
    # At 5.47: dist2 29.9209 > 29.7025: the cap rejects it although 5.47 < 5.49.
    "cap_5_47": (["Cs", "Fr"], [(0.0, 0.0, 0.0), (5.47, 0.0, 0.0)], frozenset()),
    # One axis just above 5.45 (5.4501): the cap rejects it on the x axis alone.
    "cap_one_axis": (["Cs", "Fr"], [(0.0, 0.0, 0.0), (5.4501, 0.3, 0.0)], frozenset()),
}


def rdkit_cases() -> dict[str, tuple[ChemicalAsset, frozenset]]:
    """The ``RDKIT_CASES`` as assets with their hand-derived edge sets."""
    return {
        name: (_asset(symbols, coords), expected)
        for name, (symbols, coords, expected) in RDKIT_CASES.items()
    }
