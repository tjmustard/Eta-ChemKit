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
    "MESO_MIRROR",
    "alkane",
    "assembled",
    "b2h6",
    "b2h6_explicit_bonds",
    "benzene",
    "bicyclopentyl",
    "bicyclopentyl_reordered",
    "bonded_asset",
    "c60",
    "ch3",
    "chfclbr",
    "clash_pairs",
    "collapsed",
    "congested_carbons",
    "cope_after",
    "cope_before",
    "cr_benzene_tricarbonyl",
    "decalin",
    "diels_alder_ts",
    "ethane",
    "ethane_geometry",
    "ethane_methyl_exchange",
    "ethane_methyl_rotation",
    "fe_on_methane",
    "ferrocene",
    "flattened_chfclbr",
    "glycine",
    "h2",
    "h2o",
    "h_h_clash",
    "h_transfer_ts",
    "meso_dichlorodifluoroethane",
    "metal_with_sites",
    "methane",
    "methanol",
    "methanol_stretched",
    "mirrored",
    "neopentane",
    "nh4_plus",
    "nitro_asset",
    "o2_triplet",
    "pentavalent_carbon",
    "propane",
    "relabel",
    "relabel_order",
    "reordered",
    "sn2_ts",
    "swap_atoms",
    "to_asset",
    "water",
    "water_box",
    "with_state",
]

OH = 0.96  # angstrom
HOH = math.radians(104.5)
CH = 1.09
OO = 1.21


def _mapping(
    symbols: list[str],
    zs: list[int],
    coords: list[tuple[float, float, float]],
    **kw: Any,
):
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
    return _mapping(
        ["C", "H", "H", "H"], [6, 1, 1, 1], coords, multiplicity=multiplicity
    )


def o2_triplet(multiplicity: int = 3) -> dict[str, Any]:
    """Dioxygen along z, 1.21 angstrom."""
    return _mapping(
        ["O", "O"], [8, 8], [(0.0, 0.0, 0.0), (0.0, 0.0, OO)], multiplicity=multiplicity
    )


def h_h_clash(separation: float = 0.35) -> dict[str, Any]:
    """Two H atoms ``separation`` apart (0.35 angstrom by default)."""
    return _mapping(["H", "H"], [1, 1], [(0.0, 0.0, 0.0), (separation, 0.0, 0.0)])


def clash_pairs(
    n_pairs: int, separation: float = 0.35, spacing: float = 5.0
) -> dict[str, Any]:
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


# ---- slice 02: organometallic and transition-state constructions ---------------------------
# Project construction values (mission R16): round lengths and idealised angles, chosen here.


def _ring(
    n: int, radius: float, z: float, phase: float = 0.0
) -> list[tuple[float, float, float]]:
    return [
        (
            radius * math.cos(phase + 2.0 * math.pi * k / n),
            radius * math.sin(phase + 2.0 * math.pi * k / n),
            z,
        )
        for k in range(n)
    ]


def _radial_hydrogens(ring: list[tuple[float, float, float]], length: float = CH):
    """One H per ring atom, pushed straight out from the ring axis (z) by ``length``."""
    out = []
    for x, y, z in ring:
        r = math.hypot(x, y)
        out.append((x + length * x / r, y + length * y / r, z))
    return out


def ferrocene() -> dict[str, Any]:
    """Eclipsed ferrocene: Fe at the origin (index 0), two planar C5H5 rings at z = +-1.66."""
    r = 1.42 / (2.0 * math.sin(math.pi / 5.0))  # C-C 1.42 angstrom
    top, bottom = _ring(5, r, 1.66), _ring(5, r, -1.66)
    coords = [
        (0.0, 0.0, 0.0),
        *top,
        *_radial_hydrogens(top),
        *bottom,
        *_radial_hydrogens(bottom),
    ]
    symbols = ["Fe"] + ["C"] * 5 + ["H"] * 5 + ["C"] * 5 + ["H"] * 5
    zs = [26] + [6] * 5 + [1] * 5 + [6] * 5 + [1] * 5
    return _mapping(symbols, zs, coords)


def cr_benzene_tricarbonyl() -> dict[str, Any]:
    """(eta6-C6H6)Cr(CO)3: Cr at the origin (index 0), benzene at z = +1.70, three staggered CO."""
    ring = _ring(6, 1.40, 1.70)
    coords = [(0.0, 0.0, 0.0), *ring, *_radial_hydrogens(ring)]
    symbols = ["Cr"] + ["C"] * 6 + ["H"] * 6
    zs = [24] + [6] * 6 + [1] * 6
    polar = math.radians(
        54.7356
    )  # three CO mutually at 90 degrees, pointing away from the ring
    for k in range(3):
        a = math.radians(
            30.0 + 120.0 * k
        )  # between the ring carbons (phase 0, 60, ...)
        ux, uy, uz = (
            math.sin(polar) * math.cos(a),
            math.sin(polar) * math.sin(a),
            -math.cos(polar),
        )
        coords.append((1.85 * ux, 1.85 * uy, 1.85 * uz))
        coords.append((3.00 * ux, 3.00 * uy, 3.00 * uz))
        symbols += ["C", "O"]
        zs += [6, 8]
    return _mapping(symbols, zs, coords)


def metal_with_sites(n_sites: int) -> dict[str, Any]:
    """Fe at the origin (index 0) with ``n_sites`` single H atoms 2.0 angstrom away (Fibonacci set).

    The H atoms are far apart, so each is its own site. Odd electron counts get multiplicity 2.
    """
    golden = math.pi * (3.0 - math.sqrt(5.0))
    coords = [(0.0, 0.0, 0.0)]
    for k in range(n_sites):
        z = 1.0 - 2.0 * (k + 0.5) / n_sites
        rho = math.sqrt(1.0 - z * z)
        coords.append(
            (
                2.0 * rho * math.cos(golden * k),
                2.0 * rho * math.sin(golden * k),
                2.0 * z,
            )
        )
    mult = 2 if (26 + n_sites) % 2 else 1
    return _mapping(
        ["Fe"] + ["H"] * n_sites, [26] + [1] * n_sites, coords, multiplicity=mult
    )


def sn2_ts() -> dict[str, Any]:
    """[Cl-CH3-Cl]-: C at the origin (0), H 1-3 in the xy plane, Cl 4 and 5 at +-2.30 on z."""
    coords = [(0.0, 0.0, 0.0)]
    for k in range(3):
        a = 2.0 * math.pi * k / 3.0
        coords.append((1.08 * math.cos(a), 1.08 * math.sin(a), 0.0))
    coords += [(0.0, 0.0, 2.30), (0.0, 0.0, -2.30)]
    return _mapping(
        ["C", "H", "H", "H", "Cl", "Cl"], [6, 1, 1, 1, 17, 17], coords, charge=-1
    )  # active_bonds (0, 4) and (0, 5)


def _rotate(v: tuple[float, float], degrees: float) -> tuple[float, float]:
    t = math.radians(degrees)
    return (
        v[0] * math.cos(t) - v[1] * math.sin(t),
        v[0] * math.sin(t) + v[1] * math.cos(t),
    )


def diels_alder_ts() -> dict[str, Any]:
    """Butadiene over ethene, 2.3 angstrom apart: the forming bonds are (0, 4) and (3, 5).

    Butadiene C0-C1-C2-C3 (s-cis, planar at z = 0), ethene C4 and C5 above C0 and C3 at z = 2.20,
    then H 6-15 placed 1.09 angstrom out along the local trigonal directions.
    """
    c = [(-1.40, 0.00), (-0.67, 1.16), (0.67, 1.16), (1.40, 0.00)]
    coords = [(x, y, 0.0) for x, y in c] + [(-0.67, 0.0, 2.20), (0.67, 0.0, 2.20)]
    hyd: list[tuple[float, float, float]] = []
    for end, nbr in (
        (0, 1),
        (3, 2),
    ):  # terminal CH2: two H at +-120 degrees from the C-C bond
        ux, uy = c[nbr][0] - c[end][0], c[nbr][1] - c[end][1]
        norm = math.hypot(ux, uy)
        for ang in (120.0, -120.0):
            hx, hy = _rotate((ux / norm, uy / norm), ang)
            hyd.append((c[end][0] + CH * hx, c[end][1] + CH * hy, 0.0))
    for mid, a, b in (
        (1, 0, 2),
        (2, 1, 3),
    ):  # internal CH: opposite the neighbours' bisector
        sx = (c[a][0] - c[mid][0]) + (c[b][0] - c[mid][0])
        sy = (c[a][1] - c[mid][1]) + (c[b][1] - c[mid][1])
        norm = math.hypot(sx, sy)
        hyd.append((c[mid][0] - CH * sx / norm, c[mid][1] - CH * sy / norm, 0.0))
    for x in (-0.67, 0.67):
        for y in (-0.944, 0.944):
            hyd.append((x + math.copysign(0.545, x), y, 2.20))
    return _mapping(["C"] * 6 + ["H"] * 10, [6] * 6 + [1] * 10, [*coords, *hyd])


def h_transfer_ts() -> dict[str, Any]:
    """[H2O-H-OH2]+ (Zundel-like): O 0, central H 1, O 2 on the x axis, O...H 1.25 angstrom."""
    coords = [(-1.25, 0.0, 0.0), (0.0, 0.0, 0.0), (1.25, 0.0, 0.0)]
    for sign in (-1.0, 1.0):
        ox = 1.25 * sign
        for oz in (-1.0, 1.0):
            v = (0.35 * sign, 0.50, 0.79 * oz)
            norm = math.sqrt(sum(c * c for c in v))
            coords.append((ox + OH * v[0] / norm, OH * v[1] / norm, OH * v[2] / norm))
    return _mapping(
        ["O", "H", "O", "H", "H", "H", "H"], [8, 1, 8, 1, 1, 1, 1], coords, charge=1
    )  # active_bonds (0, 1) and (1, 2)


# ---- slice 03: valence constructions ---------------------------------------------------------
# Project construction values (mission R16): round lengths and idealised angles, chosen here.


def b2h6() -> dict[str, Any]:
    """Diborane: B 0 and 1 on the x axis (B-B 1.76), two bridging H (2, 3) on z, four terminal H.

    The bridging H sit 1.32 angstrom from both B; each terminal H is 1.19 angstrom from its B,
    H-B-H at 120 degrees, in the xy plane.
    """
    bx = 0.88
    bz = math.sqrt(1.32**2 - bx**2)
    coords = [(-bx, 0.0, 0.0), (bx, 0.0, 0.0), (0.0, 0.0, bz), (0.0, 0.0, -bz)]
    for sign in (-1.0, 1.0):
        for ysign in (-1.0, 1.0):
            coords.append(
                (sign * (bx + 1.19 * 0.5), ysign * 1.19 * math.sqrt(3.0) / 2.0, 0.0)
            )
    return _mapping(["B", "B"] + ["H"] * 6, [5, 5] + [1] * 6, coords)


def glycine(zwitterion: bool = False) -> dict[str, Any]:
    """Glycine (N 0, CA 1, C 2, O 3, OH 4 or O- 4), hydrogens after, built from idealised geometry.

    Heavy-atom backbone in the xy plane; every H is placed 1.0 to 1.09 angstrom from its heavy atom
    along a direction that keeps it clear of the others. The zwitterion is N+H3 and COO-.
    """
    n, ca, c = (0.0, 0.0, 0.0), (1.47, 0.0, 0.0), (2.0, 1.40, 0.0)
    o, oh = (1.30, 2.40, 0.0), (3.30, 1.50, 0.0)
    heavy = [n, ca, c, o, oh]

    def out(origin, v, length):
        norm = math.sqrt(sum(a * a for a in v))
        return tuple(origin[k] + length * v[k] / norm for k in range(3))

    h = [
        out(ca, (0.3, -0.6, 0.8), 1.09),
        out(ca, (0.3, -0.6, -0.8), 1.09),
        out(n, (-0.5, -0.5, 0.7), 1.01),
        out(n, (-0.5, -0.5, -0.7), 1.01),
    ]
    if zwitterion:
        h.append(out(n, (-1.0, 0.4, 0.0), 1.01))
    else:
        h.append(out(oh, (0.8, 0.3, 0.0), 0.96))
    symbols = ["N", "C", "C", "O", "O"] + ["H"] * len(h)
    zs = [7, 6, 6, 8, 8] + [1] * len(h)
    return _mapping(symbols, zs, [*heavy, *h])


def b2h6_explicit_bonds() -> dict[str, Any]:
    """Diborane with caller-given bonds: B-B, the four B-H(bridge) and the four terminal B-H."""
    m = b2h6()
    pairs = [(0, 1), (0, 2), (1, 2), (0, 3), (1, 3), (0, 4), (0, 5), (1, 6), (1, 7)]
    return {**m, "bonds": [{"i": i, "j": j, "order": 1.0} for i, j in pairs]}


def nh4_plus() -> dict[str, Any]:
    """Ammonium: N at the origin, four H at 1.02 angstrom on the tetrahedron, charge +1."""
    coords = [(0.0, 0.0, 0.0)]
    for v in ((1, 1, 1), (1, -1, -1), (-1, 1, -1), (-1, -1, 1)):
        coords.append(tuple(1.02 * c / math.sqrt(3.0) for c in v))
    return _mapping(["N", "H", "H", "H", "H"], [7, 1, 1, 1, 1], coords, charge=1)


def pentavalent_carbon() -> dict[str, Any]:
    """C with five H, trigonal bipyramid (index 0 is C, 1-3 equatorial, 4-5 axial), all 1.09."""
    coords = [(0.0, 0.0, 0.0)]
    for k in range(3):
        a = 2.0 * math.pi * k / 3.0
        coords.append((CH * math.cos(a), CH * math.sin(a), 0.0))
    coords += [(0.0, 0.0, CH), (0.0, 0.0, -CH)]
    return _mapping(["C"] + ["H"] * 5, [6] + [1] * 5, coords, multiplicity=2)


def congested_carbons() -> dict[str, Any]:
    """C1 (index 0) with three H, C2 at 1.54 and C3 at 1.77 angstrom on the other side; C2 and C3
    carry three H each. C1 has five neighbours."""
    coords = [(0.0, 0.0, 0.0), (1.54, 0.0, 0.0), (-1.77, 0.0, 0.0)]
    symbols, zs = ["C"] * 3, [6] * 3
    for k in range(3):
        a = 2.0 * math.pi * k / 3.0
        coords.append(
            (0.0, 1.0 * math.cos(a), 1.0 * math.sin(a))
        )  # H on C1, ring around x
        coords.append((1.54 + 0.36, 1.03 * math.cos(a), 1.03 * math.sin(a)))  # H on C2
        coords.append((-1.77 - 0.36, 1.03 * math.cos(a), 1.03 * math.sin(a)))  # H on C3
    n_h = 9
    return _mapping(symbols + ["H"] * n_h, zs + [1] * n_h, coords, multiplicity=2)


def fe_on_methane(distance: float = 2.20) -> dict[str, Any]:
    """CH4 with an Fe ``distance`` from C, on the axis through the face opposite H 1."""
    coords = [(0.0, 0.0, 0.0)]
    for v in ((1, 1, 1), (1, -1, -1), (-1, 1, -1), (-1, -1, 1)):
        coords.append(tuple(CH * c / math.sqrt(3.0) for c in v))
    u = distance / math.sqrt(3.0)
    coords.append((-u, -u, -u))
    return _mapping(["C", "H", "H", "H", "H", "Fe"], [6, 1, 1, 1, 1, 26], coords)


def nitro_asset() -> dict[str, Any]:
    """CH3-N(=O)=O drawn with double bonds and caller-given bonds: N has a bond-order sum of 5."""
    coords = [(0.0, 0.0, 0.0), (1.49, 0.0, 0.0), (2.10, 1.06, 0.0), (2.10, -1.06, 0.0)]
    for k in range(3):
        a = 2.0 * math.pi * k / 3.0
        coords.append((-0.36, 1.03 * math.cos(a), 1.03 * math.sin(a)))
    bonds = [
        (0, 1, 1.0),
        (1, 2, 2.0),
        (1, 3, 2.0),
        (0, 4, 1.0),
        (0, 5, 1.0),
        (0, 6, 1.0),
    ]
    return _mapping(
        ["C", "N", "O", "O", "H", "H", "H"],
        [6, 7, 8, 8, 1, 1, 1],
        coords,
        bonds=[{"i": i, "j": j, "order": o} for i, j, o in bonds],
    )


# ---- slice 05: graph-engine constructions and the relabelling formula -------------------------


def relabel_order(n: int, k: int) -> list[int]:
    """Relabelling ``k`` of ``n`` atoms (mission slice 05 item 6, no RNG).

    Returns the old indices in their new order: position ``p`` of the result is the old index of
    the atom that becomes atom ``p``. Indices are sorted by ``frac((i + 1) * 0.6180339887498949 *
    (k + 1))``, ties broken by index.
    """
    step = 0.6180339887498949 * (k + 1)

    def key(i: int) -> tuple[float, int]:
        t = (i + 1) * step
        return (t - math.floor(t), i)

    return sorted(range(n), key=key)


def relabel(asset: ChemicalAsset, k: int) -> ChemicalAsset:
    """``asset`` with its atoms reordered by relabelling ``k`` (bonds remapped, state kept)."""
    order = relabel_order(len(asset.symbols), k)
    new_of = {old: new for new, old in enumerate(order)}
    bonds = []
    for b in asset.bonds:
        i, j = sorted((new_of[b.i], new_of[b.j]))
        bonds.append({"i": i, "j": j, "order": b.order})
    return ChemicalAsset.model_validate(
        {
            "symbols": [asset.symbols[o] for o in order],
            "atomic_numbers": [asset.atomic_numbers[o] for o in order],
            "coords": [asset.coords[o] for o in order],
            "charge": asset.charge,
            "multiplicity": asset.multiplicity,
            "bonds": bonds,
        }
    )


def bonded_asset(
    symbols: list[str],
    zs: list[int],
    bonds: list[tuple[int, int, float]],
    *,
    charge: int = 0,
    multiplicity: int = 1,
) -> ChemicalAsset:
    """A graph-level asset: caller-given bonds, atoms 2 angstrom apart on a line (no geometry).

    Only ``bonds="asset"`` is meaningful for it; the coordinates exist to satisfy the asset.
    """
    return ChemicalAsset.model_validate(
        {
            "symbols": symbols,
            "atomic_numbers": zs,
            "coords": [(2.0 * i, 0.0, 0.0) for i in range(len(symbols))],
            "charge": charge,
            "multiplicity": multiplicity,
            "bonds": [
                {"i": min(i, j), "j": max(i, j), "order": o} for i, j, o in bonds
            ],
        }
    )


def _hydrocarbon(carbon_edges: list[tuple[int, int]], n_carbon: int) -> ChemicalAsset:
    """Carbons ``0..n_carbon-1`` joined by ``carbon_edges`` (single bonds), filled with H to valence 4.

    The hydrogens follow the carbons, in carbon order.
    """
    degree = [0] * n_carbon
    for i, j in carbon_edges:
        degree[i] += 1
        degree[j] += 1
    bonds: list[tuple[int, int, float]] = [(i, j, 1.0) for i, j in carbon_edges]
    nxt = n_carbon
    for c in range(n_carbon):
        for _ in range(4 - degree[c]):
            bonds.append((c, nxt, 1.0))
            nxt += 1
    symbols = ["C"] * n_carbon + ["H"] * (nxt - n_carbon)
    zs = [6] * n_carbon + [1] * (nxt - n_carbon)
    return bonded_asset(symbols, zs, bonds)


def ethane() -> ChemicalAsset:
    return _hydrocarbon([(0, 1)], 2)


def neopentane() -> ChemicalAsset:
    """Carbon 0 is the quaternary centre, carbons 1-4 the methyls."""
    return _hydrocarbon([(0, 1), (0, 2), (0, 3), (0, 4)], 5)


def alkane(n_carbon: int) -> ChemicalAsset:
    """The n-alkane ``C(n)H(2n+2)``: 20 carbons give C20, 333 give the 1,001-atom gate molecule."""
    return _hydrocarbon([(i, i + 1) for i in range(n_carbon - 1)], n_carbon)


def decalin() -> ChemicalAsset:
    """Two fused six-rings sharing the bond 0-5: C10H18."""
    ring_a = [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 0)]
    ring_b = [(5, 6), (6, 7), (7, 8), (8, 9), (9, 0)]
    return _hydrocarbon(ring_a + ring_b, 10)


def bicyclopentyl() -> ChemicalAsset:
    """Two five-rings joined by the bond 0-5: C10H18. With decalin it is a 1-WL-equivalent pair."""
    ring_a = [(0, 1), (1, 2), (2, 3), (3, 4), (4, 0)]
    ring_b = [(5, 6), (6, 7), (7, 8), (8, 9), (9, 5)]
    return _hydrocarbon(ring_a + ring_b + [(0, 5)], 10)


def c60() -> ChemicalAsset:
    """The truncated icosahedron (C60) with 1.40 angstrom edges and caller-given single bonds.

    The 60 vertices are the even permutations of ``(0, +-1, +-3 phi)``, ``(+-1, +-(2 + phi),
    +-2 phi)`` and ``(+-phi, +-2, +-(2 phi + 1))`` (edge length 2), scaled by 0.7.
    """
    phi = (1.0 + math.sqrt(5.0)) / 2.0
    base = [
        (0.0, 1.0, 3.0 * phi),
        (1.0, 2.0 + phi, 2.0 * phi),
        (phi, 2.0, 2.0 * phi + 1.0),
    ]
    points: list[tuple[float, float, float]] = []
    for a, b, c in base:
        for sa in (1, -1) if a else (1,):
            for sb in (1, -1) if b else (1,):
                for sc in (1, -1) if c else (1,):
                    x, y, z = sa * a, sb * b, sc * c
                    points += [(x, y, z), (y, z, x), (z, x, y)]
    coords = [(0.7 * x, 0.7 * y, 0.7 * z) for x, y, z in points]
    edges = []
    for i in range(60):
        for j in range(i + 1, 60):
            if abs(math.dist(coords[i], coords[j]) - 1.40) < 1e-6:
                edges.append((i, j, 1.0))
    return ChemicalAsset.model_validate(
        {
            "symbols": ["C"] * 60,
            "atomic_numbers": [6] * 60,
            "coords": coords,
            "bonds": [{"i": i, "j": j, "order": o} for i, j, o in edges],
        }
    )


def benzene() -> ChemicalAsset:
    """Benzene with caller-given orders: ring bonds 1.5 (atoms 0-5), C-H bonds 1.0 (atoms 6-11)."""
    bonds = [(i, (i + 1) % 6, 1.5) for i in range(6)] + [
        (i, 6 + i, 1.0) for i in range(6)
    ]
    return bonded_asset(["C"] * 6 + ["H"] * 6, [6] * 6 + [1] * 6, bonds)


def methane() -> ChemicalAsset:
    return _hydrocarbon([], 1)


def propane() -> ChemicalAsset:
    return _hydrocarbon([(0, 1), (1, 2)], 3)


def h2() -> ChemicalAsset:
    return bonded_asset(["H", "H"], [1, 1], [(0, 1, 1.0)])


def water() -> ChemicalAsset:
    """One H2O as a graph: O 0, H 1 and 2."""
    return bonded_asset(["O", "H", "H"], [8, 1, 1], [(0, 1, 1.0), (0, 2, 1.0)])


def assembled(fragments: list[ChemicalAsset]) -> ChemicalAsset:
    """The disjoint union of graph-level assets, atoms and bonds laid one fragment after another."""
    symbols: list[str] = []
    zs: list[int] = []
    bonds: list[tuple[int, int, float]] = []
    for frag in fragments:
        base = len(symbols)
        symbols += list(frag.symbols)
        zs += list(frag.atomic_numbers)
        bonds += [(base + b.i, base + b.j, b.order) for b in frag.bonds]
    return bonded_asset(symbols, zs, bonds)


def water_box(k: int) -> ChemicalAsset:
    """``k`` identical water fragments (3k atoms)."""
    return assembled([water()] * k)


# ---- slice 06: constructions for the topology diff ---------------------------------------------


def swap_atoms(asset: ChemicalAsset, a: int, b: int) -> ChemicalAsset:
    """``asset`` with the coordinates of atoms ``a`` and ``b`` exchanged (symbols and bonds stay).

    Two hydrogens that trade carbons this way keep their indices, so the inferred bonds change.
    """
    coords = [tuple(c) for c in asset.coords]
    coords[a], coords[b] = coords[b], coords[a]
    return ChemicalAsset.model_validate(
        {
            "symbols": list(asset.symbols),
            "atomic_numbers": list(asset.atomic_numbers),
            "coords": coords,
            "charge": asset.charge,
            "multiplicity": asset.multiplicity,
            "bonds": [{"i": b_.i, "j": b_.j, "order": b_.order} for b_ in asset.bonds],
        }
    )


def with_state(asset: ChemicalAsset, charge: int, multiplicity: int) -> ChemicalAsset:
    """``asset`` with another charge and multiplicity."""
    return ChemicalAsset.model_validate(
        {
            "symbols": list(asset.symbols),
            "atomic_numbers": list(asset.atomic_numbers),
            "coords": [tuple(c) for c in asset.coords],
            "charge": charge,
            "multiplicity": multiplicity,
            "bonds": [{"i": b_.i, "j": b_.j, "order": b_.order} for b_ in asset.bonds],
        }
    )


def ethane_geometry(rotate_second_methyl: float = 0.0) -> ChemicalAsset:
    """Staggered ethane with geometry only: C 0, C 1 (1.53 angstrom apart on x), H 2-4 on C 0, H 5-7 on C 1.

    ``rotate_second_methyl`` turns the second methyl about the C-C axis, in degrees, rigidly.
    """
    cc, ch = 1.53, 1.09
    axial, radial = ch / 3.0, ch * math.sqrt(8.0) / 3.0

    def h(base: float, sign: float, azimuth: float) -> tuple[float, float, float]:
        a = math.radians(azimuth)
        return (base + sign * axial, radial * math.cos(a), radial * math.sin(a))

    coords = [(0.0, 0.0, 0.0), (cc, 0.0, 0.0)]
    coords += [h(0.0, -1.0, az) for az in (0.0, 120.0, 240.0)]
    coords += [h(cc, 1.0, az + rotate_second_methyl) for az in (60.0, 180.0, 300.0)]
    return ChemicalAsset.model_validate(
        _mapping(["C", "C"] + ["H"] * 6, [6, 6] + [1] * 6, coords)
    )


def ethane_methyl_rotation() -> ChemicalAsset:
    """Ethane with its second methyl turned 120 degrees: the same graph (R6)."""
    return ethane_geometry(120.0)


def ethane_methyl_exchange() -> ChemicalAsset:
    """Ethane where an H of C 0 (atom 2) and an H of C 1 (atom 5) trade carbons (R6)."""
    return swap_atoms(ethane_geometry(), 2, 5)


def methanol(stretch: float = 0.0) -> ChemicalAsset:
    """Methanol: C 0, O 1, H 2-4 on C, H 5 on O; ``stretch`` lengthens C-O (1.43) and takes O and its H along."""
    ch, co, oh = 1.09, 1.43 + stretch, 0.96
    axial, radial = ch / 3.0, ch * math.sqrt(8.0) / 3.0
    coords = [(0.0, 0.0, 0.0), (co, 0.0, 0.0)]
    for az in (0.0, 120.0, 240.0):
        a = math.radians(az)
        coords.append((-axial, radial * math.cos(a), radial * math.sin(a)))
    coords.append((co + oh / 3.0, oh * math.sqrt(8.0) / 3.0, 0.0))
    return ChemicalAsset.model_validate(
        _mapping(["C", "O", "H", "H", "H", "H"], [6, 8, 1, 1, 1, 1], coords)
    )


def methanol_stretched() -> ChemicalAsset:
    """Methanol with the C-O distance stretched to 3.0 angstrom: the same atoms, two fragments."""
    return methanol(3.0 - 1.43)


_COPE_ORDERS = {
    (0, 4): 1.0, (0, 1): 1.0, (1, 2): 1.0, (2, 3): 2.0, (3, 4): 1.0,
    (4, 5): 1.0, (5, 6): 2.0, (6, 7): 1.0, (0, 7): 1.0, (1, 7): 1.0,
}  # fmt: skip


def _cope_graph(orders: dict[tuple[int, int], float]) -> ChemicalAsset:
    """Eight carbons (atoms 0-7) joined by ``orders``, one H on each (atoms 8-15)."""
    bonds = [(i, j, o) for (i, j), o in sorted(orders.items())]
    bonds += [(c, 8 + c, 1.0) for c in range(8)]
    return bonded_asset(["C"] * 8 + ["H"] * 8, [6] * 8 + [1] * 8, bonds)


def cope_before() -> ChemicalAsset:
    """A semibullvalene-like C8H8 graph (tricyclo[3.3.0.0(2,8)]octa-3,6-diene), caller-given orders.

    Atom ``k - 1`` is the carbon the name calls ``k``: cyclopropane 0, 1, 7; double bonds 2=3 and 5=6.
    """
    return _cope_graph(_COPE_ORDERS)


def cope_after() -> ChemicalAsset:
    """The degenerate Cope product of ``cope_before``: bond 1-7 broken, 3-5 formed, double bonds moved.

    Its graph is isomorphic to ``cope_before``'s through a heavy-atom automorphism, at equal
    element order.
    """
    orders = dict(_COPE_ORDERS)
    del orders[(1, 7)]
    orders[(3, 5)] = 1.0
    orders[(1, 2)] = 2.0
    orders[(2, 3)] = 1.0
    orders[(5, 6)] = 1.0
    orders[(6, 7)] = 2.0
    return _cope_graph(orders)


def bicyclopentyl_reordered(k: int = 1) -> ChemicalAsset:
    """Bicyclopentyl with its atoms reordered by relabelling ``k`` (its element sequence differs from decalin's)."""
    return relabel(bicyclopentyl(), k)


# ---- slice 07: idealised tetrahedra for the stereo check ---------------------------------------

_TET = [(1.0, 1.0, 1.0), (1.0, -1.0, -1.0), (-1.0, 1.0, -1.0), (-1.0, -1.0, 1.0)]


def _scaled(
    direction: tuple[float, float, float], length: float
) -> tuple[float, float, float]:
    norm = math.sqrt(sum(x * x for x in direction))
    return tuple(length * x / norm for x in direction)  # type: ignore[return-value]


def chfclbr() -> ChemicalAsset:
    """(R)-or-(S)-CHFClBr, idealised: C 0, H 1, F 2, Cl 3, Br 4 on the four tetrahedral directions."""
    lengths = [CH, 1.35, 1.77, 1.94]
    coords = [(0.0, 0.0, 0.0)] + [_scaled(d, r) for d, r in zip(_TET, lengths)]
    return ChemicalAsset.model_validate(
        _mapping(["C", "H", "F", "Cl", "Br"], [6, 1, 9, 17, 35], coords)
    )


def mirrored(asset: ChemicalAsset) -> ChemicalAsset:
    """``asset`` reflected through the plane x = 0 (same atoms and indices, opposite handedness)."""
    return ChemicalAsset.model_validate(
        {
            "symbols": list(asset.symbols),
            "atomic_numbers": list(asset.atomic_numbers),
            "coords": [(-x, y, z) for x, y, z in asset.coords],
            "charge": asset.charge,
            "multiplicity": asset.multiplicity,
            "bonds": [{"i": b.i, "j": b.j, "order": b.order} for b in asset.bonds],
        }
    )


def reordered(asset: ChemicalAsset, order: list[int]) -> ChemicalAsset:
    """``asset`` with atom ``p`` of the result taken from old atom ``order[p]`` (geometry only)."""
    return ChemicalAsset.model_validate(
        _mapping(
            [asset.symbols[o] for o in order],
            [asset.atomic_numbers[o] for o in order],
            [tuple(asset.coords[o]) for o in order],
            charge=asset.charge,
            multiplicity=asset.multiplicity,
        )
    )


def meso_dichlorodifluoroethane() -> ChemicalAsset:
    """Meso FClHC-CHClF, anti, with an inversion centre at the origin.

    Atoms: C 0-1, H 2-3, F 4-5, Cl 6-7; atom ``2k+1`` is the inversion image of atom ``2k``. The
    swap of each pair is the mirror automorphism of the graph (``MESO_MIRROR``).
    """
    cc = 1.54
    axial, radial = -1.0 / 3.0, math.sqrt(8.0) / 3.0
    coords = [(-cc / 2.0, 0.0, 0.0), (cc / 2.0, 0.0, 0.0)]
    halves = []
    for length, azimuth in ((CH, 0.0), (1.35, 120.0), (1.77, 240.0)):
        a = math.radians(azimuth)
        halves.append(
            (
                -cc / 2.0 + length * axial,
                length * radial * math.cos(a),
                length * radial * math.sin(a),
            )
        )
    for h in halves:
        coords += [h, (-h[0], -h[1], -h[2])]
    return ChemicalAsset.model_validate(
        _mapping(
            ["C", "C", "H", "H", "F", "F", "Cl", "Cl"],
            [6, 6, 1, 1, 9, 9, 17, 17],
            coords,
        )
    )


MESO_MIRROR = [1, 0, 3, 2, 5, 4, 7, 6]


def flattened_chfclbr() -> ChemicalAsset:
    """CHFClBr with its four substituents nearly in one plane, so that ``|V|`` is well below 0.2."""
    lengths = [CH, 1.35, 1.77, 1.94]
    directions = [
        (1.0, 0.0, 0.05),
        (0.0, 1.0, -0.05),
        (-1.0, 0.0, 0.05),
        (0.0, -1.0, -0.05),
    ]
    coords = [(0.0, 0.0, 0.0)] + [_scaled(d, r) for d, r in zip(directions, lengths)]
    return ChemicalAsset.model_validate(
        _mapping(["C", "H", "F", "Cl", "Br"], [6, 1, 9, 17, 35], coords)
    )
